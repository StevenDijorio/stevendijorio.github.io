"""Export public replay data from an unpacked v1.1.0 continuation directory."""
import csv
import hashlib
import json
import sqlite3
import struct
import sys
from pathlib import Path


def records(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def export(root):
    evidence = root / "engineering/evidence"
    run = evidence / "loopback"
    report = json.loads((run / "Loopback verification.json").read_text())
    files = {"source": "synthetic-source.csv", "sqlite_snapshot": "loopback.sqlite",
             "chunk_detail": "chunk-reconciliation.csv"}
    for name, file in files.items():
        assert hashlib.sha256((run / file).read_bytes()).hexdigest() == report[name + "_sha256"]
    source = []
    offsets = {}
    for row in records(run / files["source"]):
        epoch, index = row["epoch"], int(row["index"])
        offsets.setdefault(epoch, len(source))
        assert index + offsets[epoch] == len(source)
        word = int.from_bytes(bytes.fromhex(row["frame_hex"])[-3:], "big", signed=True)
        source.append(round(word * 4840000 / (6 * 8388608)))
    db = sqlite3.connect((run / files["sqlite_snapshot"]).resolve().as_uri() + "?mode=ro", uri=True)
    receiver = [None] * len(source)
    events = []
    def add(when, kind, start):
        events.append([when, kind, start])
    for epoch, start, count, pcm, sha, witness in db.execute(
            "SELECT epoch,start,count,pcm,sha256,first_commit_us FROM receipts"):
        i = offsets[epoch] + start
        samples = list(struct.unpack(f"<{count}h", pcm))
        assert hashlib.sha256(pcm).hexdigest() == sha and samples == source[i:i+count]
        receiver[i:i+count] = samples
        add(witness, "saved", i)
    for epoch, start, arrived in db.execute("SELECT epoch,start,arrived_us FROM frames"):
        add(arrived, "arrived", offsets[str(epoch)] + start)
    for epoch, start, clock in db.execute("SELECT epoch,start,clock_us FROM attempts WHERE status='duplicate'"):
        add(clock, "duplicate", offsets[epoch] + start)
    for clock, reason, epoch, start in db.execute("SELECT at_us,reason,epoch,start FROM failures"):
        add(clock, "conflict" if reason == "conflict" else "damaged",
            None if epoch is None else offsets[str(epoch)] + start)
    for epoch, start, clock in db.execute("SELECT epoch,start,witness_us FROM ack_controls WHERE action='withheld_once'"):
        add(clock, "withheld", offsets[str(epoch)] + start)
    db.close()
    events.sort(key=lambda event: event[0])
    origin = events[0][0]
    for event in events:
        event[0] -= origin
    missing = [i for i, sample in enumerate(receiver) if sample is None]
    assert missing == list(range(3000,3125)) and len(source) == 3625
    assert sum(e[1] == "saved" for e in events) == report["chunks"]["exact_by_cutoff"] == 28
    assert report["repeat_receipt_byte_identical"] and sum(e[1] == "duplicate" for e in events) == 3
    age = evidence / "sample-age/illustration"
    ages = json.loads((age / "report.json").read_text())
    blocks = records(age / "blocks.csv")
    age_blocks = [[offsets[r["epoch"]] + int(r["start"]), int(r["timely"]), int(r["late"]), int(r["missing"])] for r in blocks]
    assert [r[0] for r in age_blocks] == list(range(0, len(source), 125))
    totals = {key: sum(int(row[key]) for row in blocks) for key in ages["positions"]}
    assert totals == ages["positions"] and sum(totals.values()) == len(source)
    assert ages["recovery"]["disposition"] == "unresolved"
    comparisons = json.loads((evidence / "qualification/manufactured-comparisons.json").read_text())
    build = json.loads((root/"verification/v1.1.0/build-comparison.json").read_text())
    for line in build["comparison"][2:]:
        file, digest = line.removeprefix("PASS rebuilt ").split(": ")
        assert hashlib.sha256((root/"engineering/firmware/release"/file).read_bytes()).hexdigest() == digest
    assert len(build["negative_controls"]) == 3 and all(c["size_preserved"] and c["exit_code"] for c in build["negative_controls"])
    restore = json.loads((root/"verification/v1.1.0/receiver-restore.json").read_text())
    assert restore["integrity"] == "ok" and restore["receipt_rows"] == 1 and restore["original_witness_preserved"]
    return dict(run="71001", rateHz=250, blockSize=125, pcmUnit="0.5 microvolt/count",
                source=source, receiver=receiver, epochOffsets=list(offsets.values()),
                eventColumns=["microseconds from first frame arrival", "event", "concatenated source index"],
                events=events, qualification=comparisons["cases"][:3], positions=totals, ageBlocks=age_blocks, ageColumns=["display start","timely","late","missing"],
                backlog=ages["recovery"]["disposition"], sourceHashes={file:report[name+"_sha256"] for name,file in files.items()})


if __name__ == "__main__":
    destination = Path(__file__).resolve().parents[1]/"assets/evilink/replay.txt"
    destination.write_text(json.dumps(export(Path(sys.argv[1])),separators=(",",":"))+"\n")
