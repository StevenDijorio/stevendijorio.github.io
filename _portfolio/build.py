#!/usr/bin/env python3
"""Render the public portfolio to the existing GitHub Pages branch root."""

import argparse
import json
import re
import shutil
from collections import defaultdict
from datetime import date
from html import escape
from itertools import groupby
from pathlib import Path
from urllib.parse import urlsplit

SOURCE = Path(__file__).resolve().parent
ROOT = SOURCE.parent
ORIGIN = "https://stevendijorio.com"
CONTENT = json.loads((SOURCE / "content.json").read_text())
RESOURCES = json.loads((SOURCE / "resources.json").read_text())
DOCUMENT_READERS = json.loads((SOURCE / "document_readers.json").read_text())
PERSON = CONTENT["person"]
RECRUITING_EMAIL = PERSON["recruiting_email"]
CV = CONTENT["documents"]["cv"]
RESUME = CONTENT["documents"]["resume"]
NAV = {
    "/engineering/": "Engineering",
    "/research/": "Research",
    "/experience/": "Experience",
    "/publications/": "Publications",
}
HOME_DESCRIPTION = "Steven Di Jorio is a biomedical engineering student at the University of Oklahoma. See his work in analog circuit testing, biomedical imaging, and machine-learning evaluation."


def e(value):
    return escape(value, quote=True)


def link(label, url, style="text-link", attributes=""):
    return f'<a class="{style}" href="{e(url)}"{attributes}>{e(label)}</a>'


def links(items, style="link-list"):
    if not items:
        return ""
    return f'<ul class="{style}">' + "".join(
        f'<li>{link(item["label"], item["url"])}</li>' for item in items
    ) + "</ul>"


def recruiting_link():
    return link(RECRUITING_EMAIL, f"mailto:{RECRUITING_EMAIL}", "text-link recruiting-email")


def action(label, url, secondary=False):
    style = "button button-secondary" if secondary else "button"
    return link(label, url, style)


def heading(label, title, intro="", supporting_link=None):
    description = f'<p class="page-description">{e(intro)}</p>' if intro else ""
    eyebrow = f'<p class="eyebrow">{e(label)}</p>' if label else ""
    supporting = '<p class="case-document">' + link(*supporting_link) + '</p>' if supporting_link else ""
    return f'''<header class="page-heading wrap">
      {eyebrow}
      <h1>{e(title)}</h1>{description}{supporting}
    </header>'''


def navigation(route):
    return "".join(
        f'<li>{link(label, path, "", " aria-current=\"page\"" if route == path else "")}</li>'
        for path, label in NAV.items()
    )


def header(route):
    items = navigation(route)
    resume = f'<li>{link("Résumé", RESUME["view"], "nav-cv")}</li>'
    contact = f'<li>{link("Contact", "#contact", "")}</li>'
    return f'''<a class="skip" href="#main">Skip to content</a>
    <header class="site-header">
      <div class="wrap header-inner">
        <a class="wordmark" href="/">{e(PERSON["name"])}</a>
        <nav class="desktop-nav" aria-label="Main"><ul>{items}{contact}{resume}</ul></nav>
        <details class="mobile-menu">
          <summary>Menu <span class="menu-icon" aria-hidden="true"></span></summary>
          <nav aria-label="Main"><ul>{items}{contact}{resume}</ul></nav>
        </details>
      </div>
    </header>'''


def footer():
    contact = next(profile for profile in PERSON["profiles"] if profile["label"] == PERSON["contact_profile"])
    other_profiles = [profile for profile in PERSON["profiles"] if profile != contact]
    return f'''<footer class="site-footer" id="contact" tabindex="-1">
      <div class="wrap footer-inner">
        <div><p class="eyebrow">Contact</p><h2>Get in touch</h2>
          <p class="footer-email">{recruiting_link()}</p>
          {link("Connect on " + contact["label"], contact["url"])}
        </div>
        <div class="footer-right">
          <ul class="footer-profiles">
            <li>{link("Engineering résumé", RESUME["view"])}</li>
            <li>{link("Research CV", "/cv/")}</li>
          </ul>
          {links(other_profiles, "footer-profiles")}
          <p>{e(PERSON["name"])} · {e(PERSON["institution"])}</p>
        </div>
      </div>
    </footer>'''


def structured_profile():
    return {
        "@context": "https://schema.org",
        "@type": "ProfilePage",
        "url": ORIGIN + "/",
        "mainEntity": {
            "@type": "Person", "@id": ORIGIN + "/#person", "name": PERSON["name"],
            "url": ORIGIN + "/", "image": ORIGIN + "/assets/portrait-800.webp",
            "affiliation": {"@type": "CollegeOrUniversity", "name": PERSON["institution"]},
            "jobTitle": PERSON["identity"], "description": PERSON["intro"],
            "sameAs": [profile["url"] for profile in PERSON["profiles"]]
        }
    }


def page(route, title, description, body, structured=None, canonical=None, indexable=True, head_extra=""):
    canonical = ORIGIN + (canonical or route)
    title = f"{title} | {PERSON['name']}" if route != "/" else f"{PERSON['name']} | Biomedical Engineering & Research"
    robots = "" if indexable else '<meta name="robots" content="noindex,follow">'
    schema = "" if structured is None else (
        '<script type="application/ld+json">' + json.dumps(structured, ensure_ascii=True).replace("<", "\\u003c") + "</script>"
    )
    return f'''<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{e(title)}</title>
  <meta name="description" content="{e(description)}">
  <link rel="canonical" href="{e(canonical)}">
  {robots}
  <meta property="og:type" content="{'profile' if route == '/' else 'website'}">
  <meta property="og:title" content="{e(title)}">
  <meta property="og:description" content="{e(description)}">
  <meta property="og:url" content="{e(canonical)}">
  <meta property="og:site_name" content="{e(PERSON['name'])}">
  <meta property="og:image" content="{ORIGIN}/assets/social-preview.jpg">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="630">
  <meta property="og:image:alt" content="Steven Di Jorio beside his CURE research poster">
  <meta name="twitter:card" content="summary_large_image">
  <link rel="icon" href="/assets/icon.png" type="image/png">
  <link rel="stylesheet" href="/assets/site.css">
  <script src="/assets/navigation.js" defer></script>
  {head_extra + chr(10) + "  " if head_extra else ""}{schema}
</head>
<body>
  {header(route)}
  <main id="main" tabindex="-1">
    {body}
  </main>
  {footer()}
</body>
</html>
'''


def portrait():
    sizes = "(max-width: 630px) min(calc(100vw - 40px), 352px), (max-width: 900px) 36vw, 424px"
    return f'''<figure class="hero-portrait">
      <picture>
        <source type="image/avif" srcset="/assets/portrait-460.avif 460w, /assets/portrait-800.avif 800w" sizes="{sizes}">
        <img src="/assets/portrait-460.webp" srcset="/assets/portrait-460.webp 460w, /assets/portrait-800.webp 800w"
          sizes="{sizes}" width="460" height="460" alt="Portrait of Steven Di Jorio" fetchpriority="high">
      </picture>
    </figure>'''


def poster():
    credit = '<figcaption>Presenting bile duct OCT research at the 2025 CURE Summer Research Symposium.</figcaption>'
    sizes = "(max-width: 630px) calc(100vw - 40px), (max-width: 900px) 54vw, 660px"
    return f'''<figure class="poster">
      <picture>
        <source type="image/avif" srcset="/assets/cure-poster-600.avif 600w, /assets/cure-poster-1200.avif 1200w" sizes="{sizes}">
        <img src="/assets/cure-poster-600.webp" srcset="/assets/cure-poster-600.webp 600w, /assets/cure-poster-1200.webp 1200w"
          sizes="{sizes}" width="600" height="400" loading="lazy"
          alt="Steven Di Jorio stands beside his poster on optical coherence tomography for bile duct evaluation">
      </picture>
      {credit}
    </figure>'''


def quantization_poster():
    return '''<figure class="poster quantization-poster-photo">
      <img src="/assets/quantization-poster-photo.webp" width="1200" height="1682" loading="lazy"
        alt="Steven Di Jorio wearing a presenter badge beside his biomedical imaging quantization poster.">
      <figcaption>Steven Di Jorio with his Quantization for Portable Biomedical Imaging poster, University of Oklahoma, 2026. Faculty mentor: Dr. Yaser Mike Banad.</figcaption>
    </figure>'''


def dataset_figure():
    return '''<figure class="poster dataset-figure">
      <img src="/assets/red-blood-cell-segmentation-reference.webp" width="752" height="568" loading="lazy"
        alt="Three rows show blood-smear images, detected red blood cells, segmentation masks, and the corresponding overlays.">
      <figcaption>Reference figure from the dataset study. It shows how red blood cells were segmented before release of the cell images used in this project.
        <a href="https://pubmed.ncbi.nlm.nih.gov/29682411/">Rajaraman et al. (2018), figure 2</a> ·
        <a href="https://creativecommons.org/publicdomain/zero/1.0/">CC0</a>.
      </figcaption>
    </figure>'''


def bridge():
    credit = '<figcaption>Wheatstone bridge breadboard. Arduino Uno serial voltage readings helped investigate bridge imbalance.</figcaption>'
    return f'''<div id="wearable-sensor-bench">
      <h3>Stretch-sensor bench setup</h3>
      <div class="bench-photos">
        <figure class="poster">
          <img src="/assets/wearable-bench-setup.webp" width="760" height="505" loading="lazy"
            alt="Red and black clip leads connect a black wearable band to a breadboard on the lab bench.">
          <figcaption>The wearable band connected to the breadboard with clip leads.</figcaption>
        </figure>
        <figure class="poster">
          <img src="/assets/wearable-breadboard-detail.webp" width="760" height="505" loading="lazy"
            alt="A lit blue LED, resistors, and colored jumper wires on the breadboard.">
          <figcaption>Close-up of the breadboard with the blue indicator lit.</figcaption>
        </figure>
      </div>
    </div>
    <figure class="poster">
      <picture>
        <source type="image/avif" srcset="/assets/bridge-prototype.avif">
        <img src="/assets/bridge-prototype.webp" width="980" height="679" loading="lazy"
          alt="Breadboard circuit with resistors, jumper wires, and a blue trimmer">
      </picture>
      {credit}
    </figure>'''


def strap_revision():
    return '''<figure class="poster">
      <img src="/assets/crown-strap-revision.webp" width="760" height="416" loading="lazy"
        alt="Side view showing the crown strap running from the front to the back of the headband, across the top of the head.">
      <figcaption>Illustrative side view of the crown strap added during the fit revision.</figcaption>
    </figure>'''


def compact_case(record, path):
    return f'''<article class="compact-case">
      <p class="eyebrow">{e(record["affiliation"].split(" · ")[0])}</p>
      <h3>{link(record["title"], path + "#" + record["id"], "heading-link")}</h3>
      <p>{e(record["summary"])}</p>
      <p class="card-result">{e(record["card_result"])}</p>
    </article>'''


def home():
    featured = CONTENT["featured"]
    projects = {
        item["id"]: (item, f"/{collection}/")
        for collection in ("engineering", "research") for item in CONTENT[collection]
    }
    selected = "".join(compact_case(*projects[key]) for key in featured["projects"])
    more = "".join(compact_case(*projects[key]) for key in featured["more_projects"])
    paper = next(item for item in CONTENT["publications"] if item["id"] == featured["publication"])
    teaching = next(item for item in CONTENT["experience"] if item["id"] == "ta")
    clinical = next(item for item in CONTENT["experience"] if item["id"] == "pemrap")
    return f'''<section class="hero-shell" id="hero" aria-labelledby="name">
      <div class="wrap hero">
      <div class="hero-copy" id="about">
        <p class="eyebrow hero-label">{e(PERSON["institution"])}</p>
        <h1 id="name">{e(PERSON["name"])}</h1>
        <p class="hero-role">{e(PERSON["degree"])} · {e(PERSON["graduation"])}</p>
        <p class="hero-intro">{e(PERSON["intro"])}</p>
        <div class="actions">{action("See engineering projects", "/engineering/")}
          {action("Engineering résumé", RESUME["view"], secondary=True)}</div>
        <p class="hero-project">{link("Analog board and bench tests", "/engineering/#fugaz")}</p>
        {links([{"label": "Research CV", "url": "/cv/"}, *PERSON["profiles"]], "profile-links")}
      </div>
      {portrait()}
      </div>
    </section>
    <section class="wrap block" id="projects" aria-labelledby="home-projects">
      <div class="section-heading"><h2 id="home-projects">Selected projects</h2></div>
      <div class="compacts three">{selected}</div>
      <nav class="project-indexes" aria-label="Project collections">
        {link("All engineering projects", "/engineering/")}{link("All research", "/research/")}
      </nav>
    </section>
    <section class="research-band" id="research" aria-labelledby="home-research">
      <div class="wrap block">
        <div class="section-heading"><h2 id="home-research">More projects</h2></div>
        <div class="compacts three">{more}</div>
      </div>
    </section>
    <section class="publication-band" aria-labelledby="home-paper">
      <div class="wrap spotlight">
        <div><h2 id="home-paper">Selected publication</h2>
          <p>{link(paper["title"], "/publications/#" + paper["id"])} <span>· IEEE, 2026</span></p>
        </div>
        <div class="spotlight-links">{link("View citation", "/publications/#" + paper["id"])}</div>
      </div>
    </section>
    <section class="wrap block home-experience" id="awards" aria-labelledby="home-experience">
      <div class="section-heading"><h2 id="home-experience">Experience</h2>{link("View experience", "/experience/")}</div>
      <div class="compacts home-roles">
        <div><h3>Engineering teaching</h3><p>{e(teaching["homepage_summary"])}</p>
          {link("Teaching experience", "/experience/#ta")}</div>
        <div><h3>Clinical research</h3><p>{e(clinical["homepage_summary"])}</p>
          {link("Clinical research experience", "/experience/#pemrap")}</div>
      </div>
      <p class="experience-link">{link("Research fellowships", "/experience/#fellowships")}</p>
    </section>
    <aside class="wrap home-cv" id="resume" aria-label="Professional documents">
      <h2>Professional documents</h2>
      <div class="document-actions">{link("Engineering résumé", RESUME["view"])}
        {link("Research CV", "/cv/")}</div>
    </aside>'''


def contents(items, label, case_index=False):
    style, title = ("contents case-index", "Jump to a project") if case_index else ("contents", "On this page")
    return f'<nav class="{style}" aria-label="{e(label)}"><p class="eyebrow">{title}</p>' + links(
        [{"label": item["title"], "url": "#" + item["id"]} for item in items]
    ) + "</nav>"


def workflow_figure(workflow):
    steps = "".join(f'<li><strong>{e(label)}</strong><span>{e(detail)}</span></li>'
                    for label, detail in workflow["steps"])
    return f'''<figure class="workflow-figure">
      <figcaption><strong>{e(workflow["title"])}</strong>{e(workflow["caption"])}</figcaption>
      <ol>{steps}</ol>
    </figure>'''


def result_table(table):
    headers = "".join(f'<th scope="col">{e(column)}</th>' for column in table["columns"])
    rows = []
    for label, *values in table["rows"]:
        cells = "".join(f"<td>{e(value)}</td>" for value in values)
        rows.append(f'<tr><th scope="row">{e(label)}</th>{cells}</tr>')
    return f'''<table class="result-table">
      <caption>{e(table["caption"])}</caption>
      <thead><tr>{headers}</tr></thead><tbody>{"".join(rows)}</tbody>
    </table><p class="result-note">{e(table["note"])}</p>'''


def fabrication_figures(section_id, figures):
    previews = "".join(
        f'''<figure class="poster">
          <img src="{e(figure["src"])}" width="{figure["width"]}" height="{figure["height"]}"
            loading="lazy" alt="{e(figure["alt"])}">
          <figcaption>{e(figure["caption"])}</figcaption>
        </figure>'''
        for figure in figures
    )
    return f'''<div class="case-results" id="{e(section_id)}">
      <h3>Prototype demo, SolidWorks, and print preparation</h3>
      {previews}
    </div>'''


def case_study(item, asset=""):
    tags = "".join(f"<li>{e(method)}</li>" for method in item["methods"])
    workflow = workflow_figure(item["workflow"]) if "workflow" in item else ""
    table = result_table(item["result_table"]) if "result_table" in item else ""
    result_links = links(item.get("result_links", []), "link-list case-result-links")
    references = item["links"]
    if "evidence_label" in item:
        evidence = {"label": item["evidence_label"], "url": "#" + item["id"] + "-results"}
        more_references = references
    else:
        evidence, *more_references = references
    more_sources = links(more_references)
    first_links = [link(evidence["label"], evidence["url"])]
    fabrication = ""
    if figures := item.get("fabrication_figures"):
        section_id = item["id"] + "-fabrication"
        first_links.insert(0, link("Prototype demo and SolidWorks", "#" + section_id))
        fabrication = fabrication_figures(section_id, figures)
    related = "".join(f'<h3>{e(record["title"])}</h3><p>{e(record["description"])}</p>'
                      for record in item.get("related", []))
    return f'''<article class="case-study" id="{e(item["id"])}">
      <header><p class="eyebrow">{e(item["affiliation"])}</p>
        <h2>{e(item["title"])}</h2><p class="case-summary">{e(item["summary"])}</p>
        <p class="case-first-link">{" · ".join(first_links)}</p>
      </header>
      <div class="case-layout">
        <div class="case-main">
          <h3>My contribution</h3><p>{e(item["contribution"])}</p>{fabrication}
          <div class="case-results" id="{e(item["id"])}-results">
            <h3>Outcome and status</h3><p>{e(item["outcome"])}</p>{table}{workflow}{result_links}{asset}
          </div>
          <h3>Context</h3><p>{e(item["context"])}</p>
          {related}
          <h3>Limitations</h3><p>{e(item["limit"])}</p>
        </div>
        <aside class="case-evidence">
          <h3>Methods &amp; tools</h3>
          <ul class="method-list">{tags}</ul>
          {f'<h3>Sources &amp; related work</h3>{more_sources}' if more_sources else ''}
        </aside>
      </div>
    </article>'''


def case_page(collection, title, intro, assets):
    items = CONTENT[collection]
    document = ("Research CV", "/cv/") if collection == "research" else None
    return heading("", title, intro, document) + f'''<div class="wrap editorial-layout">
      {contents(items, f"{title} on this page", case_index=True)}
      <div>{''.join(case_study(item, assets.get(item["id"], "")) for item in items)}</div>
    </div>'''


def authors(item):
    ordered = (
        f'<strong>{e(name)}</strong>' if name == item.get("person-author", "") else e(name)
        for name in item["authors"]
    )
    return f'<p class="authors">{", ".join(ordered)}</p>' if item["authors"] else ""


def citation_links(record):
    if "doi" not in record:
        status = f'<p><strong>{e(record["status"])}</strong></p>' if "status" in record else ""
        return status + links(record["links"])
    return f'''<p class="citation-doi">DOI <span>{e(record["doi"])}</span></p>
      {link("Read IEEE paper", record["links"][0]["url"], "text-link citation-action")}'''


def publications():
    groups = defaultdict(list)
    for item in CONTENT["publications"]:
        groups[item["type"]].append(item)
    sections = []
    for label, records in groups.items():
        citations = "".join(
            f'''<article class="citation" id="{e(item["id"])}">
              <h3>{e(item['title'])}</h3>
              {authors(item)}
              <p class="citation-venue">{e(item['venue'])} <span>·</span> {e(item['details'])}</p>
              {citation_links(item)}
            </article>'''
            for item in sorted(records, key=lambda item: item["date"], reverse=True)
        )
        sections.append(f'<section class="citation-group"><h2>{e(label)}</h2><div>{citations}</div></section>')
    return heading("Scholarship", "Publications & presentations",
                   "Published proceedings, manuscripts under review, preprints, conference abstracts, and research posters.") + '<div class="wrap listing">' + "".join(sections) + "</div>"


def scholarly_schema():
    records = []
    for item in CONTENT["publications"]:
        if "doi" not in item:
            continue
        article = {
            "@type": "ScholarlyArticle", "@id": ORIGIN + "/publications/#" + item["id"],
            "name": item["title"], "datePublished": item["date"],
            "sameAs": [reference["url"] for reference in item["links"]],
            "identifier": item["doi"],
            "author": [
                {"@type": "Person", "name": name, **({"@id": ORIGIN + "/#person"} if name == item["person-author"] else {})}
                for name in item["authors"]
            ],
            "isPartOf": {"@type": "CreativeWork", "name": item["venue"]}
        }
        if "pages" in item:
            article["pagination"] = item["pages"]
        records.append(article)
    return {"@context": "https://schema.org", "@graph": records}


def role_details(details):
    if not details:
        return ""
    return '<ul class="role-details">' + "".join(f"<li>{e(detail)}</li>" for detail in details) + "</ul>"


def experience():
    timeline = "".join(
        f'''<article class="timeline-item" id="{e(item["id"])}">
          <p class="eyebrow">{e(item["date"])}</p><div>
          <h3>{e(item["title"])}</h3><p class="where">{e(item["organization"])}</p>
          <p>{e(item["description"])}</p>{role_details(item.get("details"))}{links(item["links"])}</div>
        </article>''' for item in CONTENT["experience"]
    )
    fellowships = "".join(
        f'''<article class="timeline-item"><p class="eyebrow">{e(item["date"])}</p><div>
          <h3>{e(item["title"])}</h3><p>{e(item["description"])}</p>
          {link(item["link"]["label"], item["link"]["url"])}</div></article>'''
        for item in CONTENT["fellowships"]
    )
    skills = "".join(
        f'''<article class="competency"><h3>{e(item["title"])}</h3>
          <p>{e(item["description"])}</p>{link(item["link"]["label"], item["link"]["url"])}</article>'''
        for item in CONTENT["competencies"]
    )
    return heading("Background", "Experience", "Research, clinical study support, and engineering teaching at the University of Oklahoma.") + f'''
      <div class="wrap editorial-layout">
        <nav class="contents" aria-label="Experience on this page"><p class="eyebrow">On this page</p>{links([
            {"label": "Education", "url": "#education"},
            {"label": "Clinical research", "url": "#pemrap"},
            {"label": "Engineering teaching", "url": "#ta"},
            {"label": "Research, teaching & service", "url": "#roles"},
            {"label": "Fellowships", "url": "#fellowships"},
            {"label": "Technical competencies", "url": "#competencies"},
        ])}</nav>
        <div>
          <section class="experience-section" id="education">
            <h2>Education</h2><p class="where">{e(PERSON["institution"])}</p>
            <p>{e(PERSON["degree"])} · {e(PERSON["minor"])} · {e(PERSON["graduation"])}</p>
          </section>
          <section class="experience-section" id="roles"><h2>Research, teaching &amp; service</h2>{timeline}</section>
          <section class="experience-section" id="fellowships"><h2>Research fellowships</h2>{fellowships}</section>
          <section class="experience-section" id="competencies"><h2>Technical competencies</h2><div class="competencies">{skills}</div></section>
        </div>
      </div>'''


def cv_records(collection, selection):
    by_id = {item["id"]: item for item in CONTENT[collection]}
    return [by_id[identifier] for identifier in CV[selection]]


def cv_entry(title, description, meta="", details=None):
    metadata = f'<p class="cv-meta">{e(meta)}</p>' if meta else ""
    return f'<div class="cv-entry"><h3>{e(title)}</h3>{metadata}<p>{e(description)}</p>{role_details(details)}</div>'


def cv_role(role):
    meta = " · ".join(role[key] for key in ("organization", "date") if key in role)
    return cv_entry(role["title"], role["description"], meta, role.get("details"))


def cv():
    scholarship = "".join(
        f'''<div class="cv-entry">
          <h3>{e(item["title"])}</h3>{authors(item)}
          <p class="cv-meta">{e(item["venue"])} · {e(item["details"])}</p>
          {links(item["links"][:1])}
        </div>'''
        for item in cv_records("publications", "publication_ids")
    )
    sections = [
        ("education", "Education", cv_entry(PERSON["institution"],
            f'{PERSON["degree"]} · {PERSON["minor"]}. {PERSON["graduation"]}.')),
        ("research-experience", "Research experience", "".join(cv_role(role) for role in CV["research"])),
        ("scholarly-work", "Selected scholarly work", scholarship),
        ("engineering-projects", "Selected engineering projects", "".join(
            cv_entry(project["title"], project["contribution"]) for project in CONTENT["engineering"]
        )),
        ("clinical-research-and-service", "Clinical research, teaching, and service", "".join(
            cv_role(role) for role in cv_records("experience", "experience_ids")
        )),
        ("fellowships", "Research fellowships", '<ul class="cv-fellowships">' + "".join(
            f'<li><strong>{e(record["title"])}</strong> · {e(record["date"])}</li>'
            for record in CONTENT["fellowships"]
        ) + "</ul>"),
        ("methods", "Selected methods and tools", f'<p>{e(CV["methods"])}</p>'),
    ]
    index = contents([{"id": identifier, "title": label} for identifier, label, _ in sections], "CV sections")
    body = "".join(
        f'<section class="cv-section" id="{identifier}"><h2>{e(label)}</h2>{details}</section>'
        for identifier, label, details in sections
    )
    return heading(PERSON["name"], "Research CV") + f'''
      <div class="wrap document-layout">
        <div class="document-card">
          <p>Updated {e(CV["updated"])}</p>
          <div class="document-options">
            <div>
              {action("View Research CV", CV["view"])}
              {link("Download Research CV (PDF)", CV["path"], "text-link", " download")}
            </div>
            <div>
              {action("View engineering résumé", RESUME["view"])}
              {link("Download engineering résumé (PDF)", RESUME["path"], "text-link", " download")}
            </div>
          </div>
        </div>
      </div>
      <div class="wrap editorial-layout cv-layout">
        {index}
        <div>{body}</div>
      </div>'''


def document_reader(title, document, blocks):
    def inline(block):
        return "".join(
            link(part["text"], part["url"], "") if "url" in part else e(part["text"])
            for part in block["parts"]
        )

    body = []
    for kind, group in groupby(blocks, key=lambda item: item["kind"]):
        if kind == "bullet":
            body.append("<ul>" + "".join(f"<li>{inline(block)}</li>" for block in group) + "</ul>")
        else:
            tag = {"section": "h2", "entry": "h3"}.get(kind, "p")
            style = ' class="document-detail"' if kind == "detail" else ""
            body.extend(f"<{tag}{style}>{inline(block)}</{tag}>" for block in group)
    return heading(PERSON["name"], title) + f'''
      <article class="wrap document-reader">
        <nav class="document-actions" aria-label="Document options">
          {link("Download PDF", document["path"], "text-link", " download")}
          {link("All professional documents", "/cv/")}
        </nav>
        <div class="document-body">{"".join(body)}</div>
      </article>'''


def review():
    panels = "".join(
        f'''<details class="reading-panel" id="{e(item['id'])}"{' open' if index == 0 else ''}>
          <summary>{e(item["title"])}</summary>
          <div><p>{e(item["text"])}</p>{links([RESOURCES["sources"][item["source"]]])}</div>
        </details>''' for index, item in enumerate(RESOURCES["review"])
    )
    return heading("Interactive literature review", "Peribiliary glands & cystic dilation",
                   "A source-linked overview of gland anatomy, interpretation of cystic dilation, and open research questions.") + f'''
      <div class="wrap reading-layout">
        {panels}
        <p class="reading-note">{link("Explore the transplant injury overview", "/infographic.html")} · {link("Return to the OCT case study", "/research/#bile-duct-oct")}</p>
      </div>'''


def overview():
    topics = "".join(f'''<article class="compact-case"><h2>{link(item["title"], item["path"], "heading-link")}</h2>
      <p>{e(item["text"])}</p></article>''' for item in RESOURCES["topics"])
    return heading("Educational research resource", "Biliary injury in liver transplantation",
                   "Six short, source-linked topics on gland injury, transplant complications, and how researchers study them.") + f'''
      <div class="wrap overview-grid">{topics}</div>
      <div class="wrap reading-note">{link("Interactive peribiliary gland review", "/what_is_beales_sacculi.html")} · {link("OCT case study", "/research/#bile-duct-oct")}</div>'''


def topic(item):
    return heading("Biliary injury in liver transplantation", item["title"]) + f'''
      <div class="wrap reading-layout prose">
        <p>{e(item["text"])}</p>
        <h2>Sources</h2>{links([RESOURCES["sources"][key] for key in item["sources"]])}
        <p class="reading-note">{link("Biliary injury overview", "/infographic.html")} · {link("Peribiliary gland review", "/what_is_beales_sacculi.html")}</p>
      </div>'''


def alias():
    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Peribiliary gland review | Steven Di Jorio</title>
<link rel="canonical" href="https://stevendijorio.com/what_is_beales_sacculi.html">
<meta name="robots" content="noindex,follow">
<meta http-equiv="refresh" content="0;url=/what_is_beales_sacculi.html">
</head>
<body><main><h1>Peribiliary gland review</h1>
<p><a href="/what_is_beales_sacculi.html">Continue to the interactive literature review</a>.</p>
<p>{recruiting_link()}</p></main></body>
</html>
'''


def validate():
    if not re.fullmatch(r"[A-Za-z0-9._+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", RECRUITING_EMAIL):
        raise ValueError("Set a valid public recruiting address")
    seen = set()
    for group in ("research", "engineering", "experience", "publications"):
        for item in CONTENT[group]:
            identifier = item["id"]
            if identifier in seen or re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", identifier) is None:
                raise ValueError(f"Invalid or duplicate record ID {identifier!r}")
            seen.add(identifier)
            if not item["title"].strip():
                raise ValueError(f"Missing title for {identifier}")
            if group in ("research", "engineering"):
                for field in ("summary", "context", "contribution", "methods", "outcome", "limit"):
                    if not item[field]:
                        raise ValueError(f"Missing {field} for {identifier}")
            if group == "publications":
                if len(item["date"]) > 4:
                    value = item["date"]
                    date.fromisoformat(value + "-01" if len(value) == 7 else value)
                if item["authors"] and item.get("person-author") not in item["authors"]:
                    raise ValueError(f"Portfolio author missing from {identifier}")
                if item["type"] == "Published conference proceedings" and "doi" not in item:
                    raise ValueError(f"Missing DOI for {identifier}")

    def check_urls(value):
        if isinstance(value, dict):
            if "url" in value:
                address = value["url"]
                parts = urlsplit(address)
                if not ((address.startswith(("/", "#")) and not parts.netloc) or (parts.scheme == "https" and parts.netloc)):
                    raise ValueError(f"Invalid link: {address}")
            for child in value.values():
                check_urls(child)
        elif isinstance(value, list):
            for child in value:
                check_urls(child)

    check_urls(CONTENT)
    check_urls(RESOURCES)
    check_urls(DOCUMENT_READERS)
    project_ids = {item["id"] for group in ("engineering", "research") for item in CONTENT[group]}
    selections = CONTENT["featured"]["projects"] + CONTENT["featured"]["more_projects"]
    if len(selections) != len(project_ids) or set(selections) != project_ids:
        raise ValueError("Homepage selections must list each project once")
    if not any(item["id"] == CONTENT["featured"]["publication"] for item in CONTENT["publications"]):
        raise ValueError("Check the homepage publication selection")
    for document in (CV, RESUME):
        if not (ROOT / document["path"].lstrip("/")).is_file():
            raise ValueError(f'Missing public document: {document["path"]}')


def render():
    validate()
    research_intro = "Optical imaging for transplantation and computational experiments for resource-constrained inference."
    engineering_intro = "Circuit design, sensor troubleshooting, and assistive device prototyping."
    rendered = {
        "/": page("/", "Home", HOME_DESCRIPTION, home(), structured_profile()),
        "/research/": page("/research/", "Research", research_intro, case_page(
            "research", "Research", research_intro,
            {"bile-duct-oct": poster(), "edge-imaging": quantization_poster() + dataset_figure()},
        )),
        "/engineering/": page("/engineering/", "Engineering", engineering_intro, case_page(
            "engineering", "Engineering projects", engineering_intro,
            {"wearable-sensor": bridge(), "adaptive-toothbrush": strap_revision()},
        )),
        "/publications/": page("/publications/", "Publications & presentations", "Steven Di Jorio’s IEEE proceedings paper, spoken-action manuscript under review, FinFET preprint, conference abstracts, and posters.", publications(), scholarly_schema()),
        "/experience/": page("/experience/", "Experience", "Education, clinical and research experience, fellowships, and technical competencies.", experience()),
        "/cv/": page("/cv/", "Research CV", "View or download Steven Di Jorio’s full research CV and engineering résumé.", cv()),
        CV["view"]: page(CV["view"], "Full Research CV", "Read Steven Di Jorio’s complete research CV.",
                         document_reader("Full Research CV", CV, DOCUMENT_READERS["cv"])),
        RESUME["view"]: page(RESUME["view"], "Engineering Résumé", "Read Steven Di Jorio’s engineering résumé.",
                             document_reader("Engineering Résumé", RESUME, DOCUMENT_READERS["resume"])),
        "/what_is_beales_sacculi.html": page("/what_is_beales_sacculi.html", "Peribiliary glands & cystic dilation", "An interactive, sourced review of peribiliary glands, cystic dilation, and imaging.", review()),
        "/infographic.html": page("/infographic.html", "Biliary injury in liver transplantation", "A source-linked overview of peribiliary glands and biliary injury after liver transplantation.", overview()),
        "/cystic_dilation_review/": alias(),
    }
    for item in RESOURCES["topics"]:
        route = item["path"]
        rendered[route] = page(route, item["title"], item["text"], topic(item))
    sitemap_urls = "".join(f"  <url><loc>{ORIGIN}{e(route)}</loc></url>\n" for route in rendered if route != "/cystic_dilation_review/")
    rendered["/sitemap.xml"] = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + sitemap_urls + "</urlset>\n"
    rendered["/robots.txt"] = f"User-agent: *\nAllow: /\nSitemap: {ORIGIN}/sitemap.xml\n"
    return {route: "\n".join(line.rstrip() for line in body.splitlines()) + "\n" for route, body in rendered.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="Fail if checked-in Pages outputs need regeneration.")
    mode.add_argument("--output", type=Path, help="Write an isolated preview to a fresh directory.")
    args = parser.parse_args()
    destination_root = args.output.resolve() if args.output else ROOT
    if args.output and destination_root.exists() and any(destination_root.iterdir()):
        parser.exit(1, "Choose an empty preview directory.\n")
    stale = []
    for route, body in render().items():
        destination = destination_root / (route.lstrip("/") + ("index.html" if route.endswith("/") else ""))
        if args.check:
            if not destination.exists() or destination.read_text() != body:
                stale.append(str(destination.relative_to(ROOT)))
            continue
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(body)
    if args.output:
        shutil.copytree(ROOT / "assets", destination_root / "assets")
        for name in ("CNAME", "brawl.stars.html", "cure_research.jpg"):
            shutil.copyfile(ROOT / name, destination_root / name)
    if stale:
        parser.exit(1, "Stale generated output: " + ", ".join(stale) + "\n")
    print("Checked GitHub Pages output." if args.check else "Built GitHub Pages output.")


if __name__ == "__main__":
    main()
