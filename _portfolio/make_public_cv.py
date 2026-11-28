#!/usr/bin/env python3
"""Create the public CV or engineering résumé from selected portfolio records."""

import argparse
import shutil
import subprocess
import tempfile
from pathlib import Path

from build import CONTENT, CV, ORIGIN, PERSON, RECRUITING_EMAIL, RESUME, ROOT, cv_records, e

STYLES = """
@page { size: letter; margin: 49pt 59pt 56pt; }
@page cv {
    @bottom-left {
        content: "Steven Di Jorio  |  Curriculum vitae";
        font: 8.5pt Helvetica, Arial, sans-serif; color: #344057;
    }
    @bottom-right {
        content: counter(page);
        font: 8.5pt Helvetica, Arial, sans-serif; color: #344057;
    }
}
@page resume { margin-top: 43pt; margin-bottom: 45pt; }
html { print-color-adjust: exact; }
body { margin: 0; color: #344057; font: 10.1pt/14.5pt Helvetica, Arial, sans-serif; }
main.cv { page: cv; }
main.resume { page: resume; }
.name { font: 31pt/35pt "Times New Roman", serif; color: #172136; margin: 0; }
.label { font-size: 10pt; font-weight: bold; line-height: 13pt; color: #263da7; margin: 0 0 4pt; }
.resume .label { margin-bottom: 0; }
.section { color: #263da7; font-size: 12pt; line-height: 15pt; margin: 15pt 0 5pt; break-after: avoid; }
.entry { color: #172136; font-size: 10.6pt; line-height: 14pt; margin: 6pt 0 1pt; break-after: avoid; }
.body { margin: 0 0 3pt; orphans: 2; widows: 2; }
a { color: #263da7; text-decoration: underline; }
.new-page { break-before: page; }
"""

TAGS = {"name": "h1", "section": "h2", "entry": "h3"}

story = []


def add(text, style="body"):
    tag = TAGS.get(style, "p")
    story.append(f'<{tag} class="{style}">{text}</{tag}>')


def section(title):
    add(e(title), "section")


def item(title, description):
    add(e(title), "entry")
    add(e(description))


def web(label, url):
    return f'<a href="{e(url)}">{e(label)}</a>'


def contact(*links):
    email = web(RECRUITING_EMAIL, f"mailto:{RECRUITING_EMAIL}")
    add(" | ".join((web("stevendijorio.com", ORIGIN), email, *links)))


def print_pdf(chrome, document, title, edition):
    output = ROOT / document["path"].lstrip("/")
    output.parent.mkdir(parents=True, exist_ok=True)
    body = "\n".join(story)
    html = f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>{e(title)}</title>
<style>{STYLES}</style></head><body><main class="{edition}">
{body}
</main></body></html>'''
    with tempfile.TemporaryDirectory(prefix="portfolio-pdf-") as temp:
        directory = Path(temp)
        source = directory / "document.html"
        candidate = directory / "document.pdf"
        source.write_text(html, encoding="utf-8")
        run = subprocess.run(
            [chrome, "--headless", "--disable-gpu", "--no-first-run",
             "--disable-background-networking", "--export-tagged-pdf", "--no-pdf-header-footer",
             f"--user-data-dir={directory / 'chrome'}", f"--print-to-pdf={candidate}", source.as_uri()],
            capture_output=True, text=True, timeout=45,
        )
        if run.returncode or not candidate.is_file():
            raise RuntimeError(f"Chrome failed to create the tagged PDF: {run.stderr}")
        shutil.copyfile(candidate, output)
    print(output.relative_to(ROOT))


def make_cv(chrome):
    story.clear()
    add(e(PERSON["name"]), "name")
    add("CURRICULUM VITAE", "label")
    contact(f'Updated {e(CV["updated"])}')
    section("Education")
    item(PERSON["institution"], f'{PERSON["degree"]} · {PERSON["minor"]}. {PERSON["graduation"]}.')
    section("Research experience")
    for role in CV["research"]:
        label = " | ".join(role[field] for field in ("title", "organization", "date") if field in role)
        item(label, role["description"])
    section("Selected scholarly work")
    for record in cv_records("publications", "publication_ids"):
        byline = ", ".join(f"<b>{e(name)}</b>" if name == record["person-author"] else e(name) for name in record["authors"])
        add(e(record["title"]), "entry")
        add(f'{byline}. {e(record["venue"])}. {e(record["details"])}.')
        add(web(record["doi"], record["links"][0]["url"]) if "doi" in record else web(record["links"][0]["label"], record["links"][0]["url"]))

    story.append(f'<div class="new-page" aria-hidden="true"><p class="name">{e(PERSON["name"])}</p>'
                 '<p class="label">CURRICULUM VITAE</p></div>')
    section("Selected engineering projects")
    for project in CONTENT["engineering"]:
        item(project["title"], project["contribution"])
    section("Clinical research, teaching, and service")
    for experience in cv_records("experience", "experience_ids"):
        item(f'{experience["title"]} | {experience["organization"]}', f'{experience["date"]}. {experience["description"]}')
    section("Research fellowships")
    for fellowship in CONTENT["fellowships"]:
        add(f'<b>{e(fellowship["title"])}</b> · {e(fellowship["date"])}.')
    section("Selected methods and tools")
    add(e(CV["methods"]))

    print_pdf(chrome, CV, f'{PERSON["name"]} - Public Curriculum Vitae', "cv")


def make_resume(chrome):
    story.clear()
    projects = {item["id"]: item for group in ("research", "engineering") for item in CONTENT[group]}
    teaching = next(item for item in CONTENT["experience"] if item["id"] == "ta")
    paper = cv_records("publications", "publication_ids")[0]
    profile = next(item for item in PERSON["profiles"] if item["label"] == PERSON["contact_profile"])

    add(e(PERSON["name"]), "name")
    add("ENGINEERING RÉSUMÉ", "label")
    contact(web(profile["label"], profile["url"]))
    section("Education")
    item(PERSON["institution"], f'{PERSON["degree"]} · {PERSON["minor"]} · {PERSON["graduation"]}')

    section("Engineering and research experience")
    add("INQUIRE Lab | Undergraduate Researcher", "entry")
    add(project_text(projects["fugaz"], "/engineering/", include_result=True))
    add("INQUIRE Lab | Provost’s Summer UReCA Fellow", "entry")
    add(project_text(projects["edge-imaging"], "/research/", include_result=True))
    add("Tang Lab | CURE Research Fellow", "entry")
    oct_case = projects["bile-duct-oct"]
    add(project_text(oct_case, "/research/", include_result=True))

    section("Engineering design projects")
    add(project_text(projects["wearable-sensor"], "/engineering/"))
    add(project_text(projects["adaptive-toothbrush"], "/engineering/", include_result=True))

    section("Teaching and publication")
    add(f'<b>{e(teaching["title"])}</b> · {e(teaching["description"])}')
    add(f'IEEE AIxDKE coauthor · {web(paper["title"], paper["links"][0]["url"])} ({e(paper["details"])}).')

    section("Technical skills")
    add("Analog circuit design, PCB assembly, oscilloscopes, function generators, Arduino Uno, "
        "NGSpice, COMSOL, CAD prototyping, Python, MATLAB, TensorFlow Lite, and ImageJ.")

    print_pdf(chrome, RESUME, f'{PERSON["name"]} - Engineering Resume', "resume")


def project_text(record, collection, include_result=False):
    project_link = web(record["title"], ORIGIN + collection + "#" + record["id"])
    text = record["summary"]
    if include_result:
        text += " " + record["card_result"]
    return f'<b>{project_link}</b> · {e(text)}'


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--resume", action="store_true", help="Generate the one-page public engineering résumé.")
    parser.add_argument("--chrome", default=shutil.which("google-chrome") or shutil.which("chromium")
                        or "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                        help="Path to a recent Chrome or Chromium executable.")
    args = parser.parse_args()
    (make_resume if args.resume else make_cv)(args.chrome)
