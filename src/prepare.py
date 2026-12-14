"""Stage 3: pull the text out of the eCFR XML files and split it into small pieces ("chunks").

Each chunk keeps the section it came from, so answers can cite it later.

How it works, for each file listed in data/sources.csv:
  1. Parse the XML. eCFR marks each part, subpart and section with its own element
     (DIV5, DIV6 and DIV8), so sections don't have to be found by guessing at headings
     the way they would in a PDF.
  2. For each section, read its number and title from its heading, e.g.
     "§ 260.6 Refunding fare for flights cancelled or significantly delayed...".
  3. Read the section's paragraphs in order. Examples, quoted notices and footnotes are
     kept; approval notes and empty footnote markers are skipped.
  4. Read the section's source note, e.g. "[... 89 FR 65537, Aug. 12, 2024]", and keep the
     Federal Register citation with the latest date: the section's latest change.
     A section with no note of its own falls back to the part's source note.
  5. Group paragraphs into chunks of at most MAX_WORDS words. A chunk never crosses
     into another section.
  6. When a chunk starts partway through a top-level paragraph ((a), (b), ...), put that
     paragraph's opening words in front of it, e.g. "[Continues (b): ... in foreign air
     transportation ...]". Otherwise a chunk that starts at "(1) No compensation is
     required..." doesn't say whether it's about domestic or international trips.
  7. Tag each chunk with its section, citation (e.g. "14 CFR 260.6"), latest change, the
     rules date and its heading path (part > subpart > section), so search and answers
     know what "382.73 How do carriers determine..." is about.

Appendices are left out: Part 382's are an image of a reporting form and a table of
old-to-new section numbers, not rules a traveler would ask about.

Run:  .venv/bin/python src/prepare.py
Out:  data/processed/chunks.jsonl   one chunk per line
      data/processed/sections.csv   one row per section, for checking
"""

import csv
import datetime
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "processed"
MAX_WORDS = 300
LEAD_WORDS = 50   # words of a top-level paragraph carried into a chunk that continues it
MIN_WORDS = 5

SKIP = {"HEAD", "CITA", "APPRO", "SECAUTH", "FTREF", "img"}  # not part of the rule's text
CONTAINERS = {"EXTRACT", "FTNT", "NOTE", "DIV"}                # hold their own paragraphs
MONTHS = {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "june": 6, "jun": 6, "july": 7,
          "jul": 7, "aug": 8, "sept": 9, "sep": 9, "oct": 10, "nov": 11, "dec": 12}
FR_CITE = re.compile(r"(\d+)\s+FR\s+(\d+),\s+([A-Z][a-z]+)\.?\s+(\d{1,2}),\s+(\d{4})")


def clean(element):
    """All the text inside an element, with whitespace collapsed."""
    return " ".join("".join(element.itertext()).split())


def latest_change(note):
    """From a source note, the Federal Register citation with the latest date.
    '[ER-1306, 47 FR 52985, Nov. 24, 1982, as amended ... 86 FR 2537, Jan. 13, 2021]'
    -> ('86 FR 2537', '2021-01-13'). Returns ('', '') if the note has no FR citation."""
    best = ("", "")
    for volume, page, month, day, year in FR_CITE.findall(note):
        m = MONTHS.get(month.lower())
        if not m:
            continue
        date = datetime.date(int(year), m, int(day)).isoformat()
        if date > best[1]:
            best = (f"{volume} FR {page}", date)
    return best


def paragraphs(element):
    """The paragraphs of a section, in order, as plain text."""
    out = []
    for child in element:
        if child.tag in SKIP:
            continue
        if child.tag in CONTAINERS:
            out += paragraphs(child)
        elif child.tag == "TABLE":
            for row in child.iter("TR"):
                out.append(" | ".join(clean(cell) for cell in row))
        elif child.tag == "EXAMPLE":  # a label and its text, kept together
            out.append(" ".join(clean(part) for part in child))
        else:  # P, HD1, HD2, ...
            text = clean(child)
            if text:
                out.append(text)
    return out


def to_chunks(paragraphs, max_words=MAX_WORDS):
    """Group paragraphs into chunks of at most max_words words.
    A paragraph longer than that is split at sentence ends; a sentence still too long
    is cut every max_words words."""
    pieces = []
    for p in paragraphs:
        if len(p.split()) <= max_words:
            pieces.append(p)
            continue
        sentence, words = [], 0
        for s in re.split(r"(?<=[.;:])\s+", p):
            n = len(s.split())
            if sentence and words + n > max_words:
                pieces.append(" ".join(sentence))
                sentence, words = [], 0
            sentence.append(s)
            words += n
        if sentence:
            pieces.append(" ".join(sentence))
    split_pieces = []
    for piece in pieces:
        w = piece.split()
        split_pieces += [" ".join(w[k:k + max_words]) for k in range(0, len(w), max_words)]

    chunks, current, words = [], [], 0
    for piece in split_pieces:
        n = len(piece.split())
        if current and words + n > max_words:
            chunks.append("\n\n".join(current))
            current, words = [], 0
        current.append(piece)
        words += n
    if current:
        chunks.append("\n\n".join(current))
    return [c for c in chunks if len(c.split()) >= MIN_WORDS]


TOP_LEVEL = re.compile(r"^\(([a-z])\)")


def leads(texts, max_words=LEAD_WORDS):
    """For each chunk, the opening of the top-level paragraph it continues, or "" when the
    chunk starts a new one (or the section has no lettered paragraphs).
    Top-level paragraphs are lettered in order, (a), (b), (c) ..., so a paragraph counts as
    top-level only if its letter is the next one expected; that keeps a roman "(i)" or "(v)"
    inside a paragraph from being mistaken for one."""
    out, expected, current = [], "a", ""
    for text in texts:
        paras = text.split("\n\n")
        m = TOP_LEVEL.match(paras[0])
        if current and not (m and m.group(1) == expected):
            words = current.split()
            out.append(f"[Continues {current[:3]}: {' '.join(words[:max_words])}"
                       f"{' ...' if len(words) > max_words else ''}]")
        else:
            out.append("")
        for para in paras:
            m = TOP_LEVEL.match(para)
            if m and m.group(1) == expected:
                current, expected = para, chr(ord(expected) + 1)
    return out


def split_heading(text):
    """'§ 250.2a Policy regarding denied boarding.' -> ('250.2a', 'Policy regarding denied boarding')
    'Subpart E—Accessibility of Aircraft' -> ('E', 'Accessibility of Aircraft')"""
    m = re.match(r"(?:§\s*|Subpart\s+|PART\s+)([\w.]+)\s*[—-]?\s*(.*)", text)
    number, title = m.groups()
    return number, title.rstrip(".")


def read_part(path):
    """Return the part's number and title, its source note, and its sections in order."""
    root = ET.parse(path).getroot()
    part, part_title = split_heading(clean(root.find("HEAD")))
    source = root.find("SOURCE")
    part_note = clean(source) if source is not None else ""
    sections = []
    for div in root.iter():
        if div.get("TYPE") != "SECTION":
            continue
        number, title = split_heading(clean(div.find("HEAD")))
        if "[Reserved]" in title:
            continue
        cita = div.find("CITA")
        note, from_part = (clean(cita), False) if cita is not None else (part_note, True)
        sections.append({"number": number, "title": title, "paragraphs": paragraphs(div),
                         "note": note, "note_from_part": from_part})
    # Attach each section's subpart, if the part has subparts.
    for sub in root.iter("DIV6"):
        letter, sub_title = split_heading(clean(sub.find("HEAD")))
        numbers = {d.get("N") for d in sub.iter("DIV8")}
        for s in sections:
            if s["number"] in numbers:
                s["subpart"] = f"Subpart {letter} {sub_title}"
    return part, part_title.capitalize(), part_note, sections


def heading_path(part, part_title, section):
    levels = [f"Part {part} {part_title}", section.get("subpart"),
              f"{section['number']} {section['title']}"]
    return " > ".join(level for level in levels if level)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    with open(ROOT / "data" / "sources.csv") as f:
        sources = list(csv.DictReader(f))

    all_chunks, section_rows = [], []
    for src in sources:
        part, part_title, _, sections = read_part(RAW / src["file"])
        part_chunks = 0
        for s in sections:
            change, change_date = latest_change(s["note"])
            texts = to_chunks(s["paragraphs"])
            texts_leads = leads(texts)
            for n, (text, lead) in enumerate(zip(texts, texts_leads), start=1):
                all_chunks.append({
                    "id": f"{s['number']}-{n}",
                    "part": part,
                    "subpart": s.get("subpart", ""),
                    "section": s["number"],
                    "title": s["title"],
                    "heading_path": heading_path(part, part_title, s),
                    "citation": f"14 CFR {s['number']}",
                    "latest_change": change,
                    "latest_change_date": change_date,
                    "change_from_part_note": s["note_from_part"],
                    "rules_as_of": src["rules_as_of"],
                    "lead": lead,
                    "text": f"{lead}\n\n{text}" if lead else text,
                })
            part_chunks += len(texts)
            section_rows.append({"part": part, "subpart": s.get("subpart", ""),
                                 "section": s["number"], "title": s["title"],
                                 "latest_change": change, "latest_change_date": change_date,
                                 "change_from_part_note": s["note_from_part"],
                                 "words": sum(len(t.split()) for t in texts),
                                 "chunks": len(texts)})
        print(f"{src['file']}: {len(sections)} sections, {part_chunks} chunks")

    with open(OUT / "chunks.jsonl", "w") as f:
        for c in all_chunks:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")
    with open(OUT / "sections.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(section_rows[0]))
        w.writeheader()
        w.writerows(section_rows)

    words = sorted(len(c["text"].split()) for c in all_chunks)
    print(f"Total: {len(section_rows)} sections, {len(all_chunks)} chunks; words per chunk: "
          f"min {words[0]}, median {words[len(words) // 2]}, max {words[-1]}")


if __name__ == "__main__":
    main()
