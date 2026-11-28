#!/usr/bin/env python3
"""Check routes, local assets, metadata, and package boundaries of a fresh public build."""

import argparse
import json
import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree

from pypdf import PdfReader

ORIGIN = "https://stevendijorio.com"
ARCHIVE = {"/brawl.stars.html", "/cystic_dilation_review/"}
CONTENT = json.loads((Path(__file__).resolve().parents[1] / "content.json").read_text())
RECRUITING_EMAIL = CONTENT["person"]["recruiting_email"]
MAILTO = f"mailto:{RECRUITING_EMAIL}"
KEY_PATTERN = re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|"
                         r"gh[pousr]_[A-Za-z0-9]{30,}|sk-(?:proj-)?[A-Za-z0-9]{40,}|AKIA[A-Z0-9]{16}")
EMAIL_PATTERN = re.compile(r"(?<![\w.])[\w.!#$%&'*+/=?^`{|}~-]+@[\w.-]+\.[A-Za-z]{2,}(?![\w.])")
PHONE_PATTERN = re.compile(
    r"(?<![\w.])(?:\+?1[ .\u00a0\u202f\u2010-\u2014-]?)?"
    r"(?:(?:\([2-9][0-9]{2}\)[ .\u00a0\u202f\u2010-\u2014-]?|[2-9][0-9]{2}[ .\u00a0\u202f\u2010-\u2014-])"
    r"[0-9]{3}[ .\u00a0\u202f\u2010-\u2014-][0-9]{4}"
    r"|[2-9][0-9]{2}[2-9][0-9]{6})(?!\w|\.\d)"
)
DOCUMENT_PAGES = {
    document["path"].lstrip("/"): document["pages"]
    for document in CONTENT["documents"].values()
}
QUANTIZATION_POSTER = "assets/pdfs/di-jorio-quantization-poster.pdf"
PUBLIC_PDFS = {*DOCUMENT_PAGES, QUANTIZATION_POSTER}
ALLOWED_SUFFIXES = {".html", ".xml", ".txt", ".css", ".js", ".woff2", ".pdf", ".avif", ".webp", ".png", ".jpg"}


class Document(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.attributes = []
        self.ids = []
        self.navigation = []
        self.feed(text)

    def handle_starttag(self, tag, attributes):
        fields = dict(attributes)
        self.attributes.append((tag, fields))
        if "id" in fields:
            self.ids.append(fields["id"])
        for field in ("href", "src"):
            if field in fields:
                self.navigation.append(fields[field])
        if "srcset" in fields:
            self.navigation.extend(source.strip().split()[0] for source in fields["srcset"].split(","))


def route(path):
    name = "/" + path.as_posix()
    return name.removesuffix("index.html") if path.name == "index.html" else name


def pdf_roles(item):
    item = item.get_object()
    if isinstance(item, list):
        for child in item:
            yield from pdf_roles(child)
    elif isinstance(item, dict):
        if "/S" in item:
            yield item["/S"]
        if "/K" in item:
            yield from pdf_roles(item["/K"])


def private_contact(text):
    return set(EMAIL_PATTERN.findall(text)) - {RECRUITING_EMAIL} or PHONE_PATTERN.search(text)


def verify_pdf(file, expected_pages, errors):
    pdf = PdfReader(file)
    root = pdf.trailer["/Root"]
    text = "\n".join(page.extract_text() for page in pdf.pages)
    uris = set()
    for page in pdf.pages:
        for ref in page.get("/Annots", []):
            uri = ref.get_object().get("/A", {}).get("/URI")
            if uri:
                uris.add(uri)
    if private_contact(text + "\n" + "\n".join(uris) + str(pdf.metadata)) or KEY_PATTERN.search(text):
        errors.append(f"Unexpected direct contact or credential in {file.name}")
    if pdf.attachments or root.get("/OpenAction") or root.get("/AA"):
        errors.append(f"Unexpected attachments or automatic actions in {file.name}")
    if expected_pages is None:
        if len(pdf.pages) != 1 or "Quantization for Portable Biomedical Imaging" not in text:
            errors.append(f"{file.name} is missing the approved poster content")
        return
    tree = root.get("/StructTreeRoot")
    roles = set(pdf_roles(tree)) if tree else set()
    if len(pdf.pages) != expected_pages or not re.search(r"expected\s+May\s+2027", text, re.IGNORECASE):
        errors.append(f"{file.name} has incorrect pagination or missing selectable education text")
    if RECRUITING_EMAIL not in text or {uri for uri in uris if uri.startswith("mailto:")} != {MAILTO}:
        errors.append(f"{file.name} is missing its approved selectable address or email action")
    if (str(root.get("/Lang")).lower().split("-")[0] != "en" or not root.get("/MarkInfo", {}).get("/Marked")
            or not {"/Document", "/H1", "/Link"} <= roles or not pdf.metadata.title):
        errors.append(f"{file.name} is missing accessible document structure")


def verify(root):
    errors = []
    external = set()
    documents = {}
    local = 0
    files = sorted(path for path in root.rglob("*") if path.is_file())
    pdfs = []
    for file in files:
        relative = file.relative_to(root)
        if any(name.startswith((".", "_")) for name in relative.parts):
            errors.append(f"Unexpected hidden/source output {relative}")
        if file.suffix not in ALLOWED_SUFFIXES and relative.as_posix() != "CNAME":
            errors.append(f"Unexpected public file {relative}")
        if file.suffix == ".pdf":
            pdfs.append(relative.as_posix())
            if not file.read_bytes().startswith(b"%PDF-"):
                errors.append(f"Invalid PDF header {relative}")
            elif relative.as_posix() in PUBLIC_PDFS:
                verify_pdf(file, DOCUMENT_PAGES.get(relative.as_posix()), errors)
        if file.suffix in {".xml", ".txt", ".html", ".css", ".js"}:
            contents = file.read_text()
            if KEY_PATTERN.search(contents):
                errors.append(f"Credential-like token in {relative}")
            if file.suffix == ".html":
                if private_contact(contents):
                    errors.append(f"Unexpected direct contact in {relative}")
                documents[route(relative)] = Document(contents)

    if set(pdfs) != PUBLIC_PDFS:
        errors.append(f"Unexpected public PDFs {pdfs}")
    sitemap = ElementTree.parse(root / "sitemap.xml").getroot()
    indexable = {node.text for node in sitemap.findall(".//{*}loc")}
    if indexable != {ORIGIN + address for address in documents if address not in ARCHIVE}:
        errors.append("Sitemap and indexable HTML routes differ")
    if f"Sitemap: {ORIGIN}/sitemap.xml" not in (root / "robots.txt").read_text():
        errors.append("Missing sitemap directive in robots.txt")

    for address, doc in documents.items():
        if address == "/brawl.stars.html":
            if "/#contact" not in doc.navigation:
                errors.append(f"{address} is missing its portfolio contact link")
        elif doc.navigation.count(MAILTO) != 1:
            errors.append(f"{address} must expose one approved email action")
        if len(doc.ids) != len(set(doc.ids)):
            errors.append(f"{address} contains duplicate IDs")
        if address not in ARCHIVE:
            canonical = [attrs.get("href") for tag, attrs in doc.attributes if tag == "link" and attrs.get("rel") == "canonical"]
            if canonical != [ORIGIN + address]:
                errors.append(f"{address} has incorrect canonical URL")
            for tag, name in (("name", "description"), ("property", "og:title"), ("property", "og:url"), ("property", "og:image")):
                if not any(node == "meta" and attrs.get(tag) == name and attrs.get("content") for node, attrs in doc.attributes):
                    errors.append(f"{address} missing {name}")
            if sum(tag == "h1" for tag, _ in doc.attributes) != 1:
                errors.append(f"{address} must have one h1")
        for raw in doc.navigation:
            parsed = urlsplit(raw)
            if parsed.scheme in {"mailto", "tel", "sms"}:
                if raw != MAILTO:
                    errors.append(f"{address} contains an unapproved direct contact link")
                continue
            if parsed.scheme or parsed.netloc:
                external.add(raw)
                continue
            local += 1
            target = unquote(parsed.path) or address
            if not target.startswith("/"):
                target = address.rsplit("/", 1)[0] + "/" + target
            location = root / target.lstrip("/")
            if location.is_dir():
                location /= "index.html"
            if not location.is_file() or not location.resolve().is_relative_to(root):
                errors.append(f"{address} → {raw} missing or outside preview")
                continue
            canonical_target = route(location.relative_to(root))
            if parsed.fragment and canonical_target in documents and unquote(parsed.fragment) not in documents[canonical_target].ids:
                errors.append(f"{address} → {raw} references an absent anchor")
    return {"public_files": len(files), "html_routes": len(documents), "sitemap_routes": len(indexable),
            "local_references": local, "external_references": sorted(external), "public_pdfs": pdfs, "errors": errors}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build", type=Path)
    args = parser.parse_args()
    result = verify(args.build.resolve())
    print(json.dumps(result, indent=2))
    raise SystemExit(bool(result["errors"]))
