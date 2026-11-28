#!/usr/bin/env python3
"""Create the public CV or engineering résumé from selected portfolio records."""

import argparse
import os
from datetime import datetime, timezone

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer

from build import CONTENT, CV, ORIGIN, PERSON, RESUME, ROOT, cv_records, e

INK = colors.HexColor("#172136")
BODY = colors.HexColor("#344057")
BLUE = colors.HexColor("#263da7")
LINE = colors.HexColor("#c9d1e4")

STYLES = {
    "name": ParagraphStyle("name", fontName="Times-Roman", fontSize=31, leading=35, textColor=INK),
    "label": ParagraphStyle("label", fontName="Helvetica-Bold", fontSize=10, leading=13, textColor=BLUE),
    "section": ParagraphStyle("section", fontName="Helvetica-Bold", fontSize=12, leading=15, spaceBefore=15, spaceAfter=5,
                              textColor=BLUE, keepWithNext=True),
    "entry": ParagraphStyle("entry", fontName="Helvetica-Bold", fontSize=10.6, leading=14, textColor=INK,
                            spaceBefore=6, spaceAfter=1, keepWithNext=True),
    "body": ParagraphStyle("body", fontName="Helvetica", alignment=TA_LEFT, fontSize=10.1, leading=14.5,
                           textColor=BODY, spaceAfter=3, splitLongWords=False),
}

story = []


def add(text, style="body"):
    story.append(Paragraph(text, STYLES[style]))


def section(title):
    add(e(title), "section")


def item(title, description):
    add(e(title), "entry")
    add(e(description))


def web(label, url):
    return f'<link href="{e(url)}" color="#263da7">{e(label)}</link>'


def page_footer(canvas, doc):
    canvas.saveState()
    canvas.setStrokeColor(LINE)
    canvas.line(53, 42, letter[0] - 53, 42)
    canvas.setFillColor(BODY)
    canvas.setFont("Helvetica", 8.5)
    canvas.drawString(53, 28, f'{PERSON["name"]}  |  Curriculum vitae')
    canvas.drawRightString(letter[0] - 53, 28, str(doc.page))
    canvas.restoreState()


def make_cv():
    story.clear()
    os.environ["SOURCE_DATE_EPOCH"] = str(int(datetime.fromisoformat(CV["modified"]).replace(tzinfo=timezone.utc).timestamp()))
    add(e(PERSON["name"]), "name")
    add("CURRICULUM VITAE", "label")
    story.append(Spacer(1, 5))
    add(f'{web("stevendijorio.com", ORIGIN)}  |  Updated {e(CV["updated"])}')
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

    story.append(PageBreak())
    add(e(PERSON["name"]), "name")
    add("CURRICULUM VITAE", "label")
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

    output = ROOT / CV["path"].lstrip("/")
    output.parent.mkdir(parents=True, exist_ok=True)
    SimpleDocTemplate(
        str(output), pagesize=letter, leftMargin=53, rightMargin=53, topMargin=49, bottomMargin=56,
        title=f'{PERSON["name"]} - Public Curriculum Vitae', author=PERSON["name"], invariant=1,
    ).build(story, onFirstPage=page_footer, onLaterPages=page_footer)
    print(output.relative_to(ROOT))


def make_resume():
    story.clear()
    os.environ["SOURCE_DATE_EPOCH"] = str(int(datetime.fromisoformat(RESUME["modified"]).replace(tzinfo=timezone.utc).timestamp()))
    projects = {item["id"]: item for group in ("research", "engineering") for item in CONTENT[group]}
    teaching = next(item for item in CONTENT["experience"] if item["id"] == "ta")
    paper = cv_records("publications", "publication_ids")[0]
    profile = next(item for item in PERSON["profiles"] if item["label"] == PERSON["contact_profile"])

    add(e(PERSON["name"]), "name")
    add("ENGINEERING RÉSUMÉ", "label")
    add(f'{web("stevendijorio.com", ORIGIN)}  |  {web(profile["label"], profile["url"])}')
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
    for identifier in ("wearable-sensor", "adaptive-toothbrush"):
        add(project_text(projects[identifier], "/engineering/"))

    section("Teaching and publication")
    add(f'<b>{e(teaching["title"])}</b> · {e(teaching["description"])}')
    add(f'IEEE AIxDKE coauthor · {web(paper["title"], paper["links"][0]["url"])} ({e(paper["details"])}).')

    section("Technical skills")
    add("Analog circuit design, PCB assembly, oscilloscopes, function generators, Arduino Uno, "
        "NGSpice, COMSOL, CAD prototyping, Python, MATLAB, TensorFlow Lite, and ImageJ.")

    output = ROOT / RESUME["path"].lstrip("/")
    output.parent.mkdir(parents=True, exist_ok=True)

    def one_page(_canvas, doc):
        raise ValueError(f"Engineering résumé exceeded one page ({doc.page})")

    SimpleDocTemplate(
        str(output), pagesize=letter, leftMargin=53, rightMargin=53, topMargin=43, bottomMargin=45,
        title=f'{PERSON["name"]} - Engineering Resume', author=PERSON["name"], invariant=1,
    ).build(story, onLaterPages=one_page)
    print(output.relative_to(ROOT))


def project_text(record, collection, include_result=False):
    project_link = web(record["title"], ORIGIN + collection + "#" + record["id"])
    text = record["summary"]
    if include_result:
        text += " " + record["card_result"]
    return f'<b>{project_link}</b> · {e(text)}'


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--resume", action="store_true", help="Generate the one-page public engineering résumé.")
    args = parser.parse_args()
    (make_resume if args.resume else make_cv)()
