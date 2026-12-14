"""Checks for src/prepare.py: reading headings, paragraphs and source notes from eCFR XML."""

import json
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from prepare import MAX_WORDS, heading_path, latest_change, leads, paragraphs, split_heading, to_chunks

CHUNKS = Path(__file__).resolve().parent.parent / "data" / "processed" / "chunks.jsonl"


def test_latest_change_picks_the_latest_date():
    note = ("[ER-1306, 47 FR 52985, Nov. 24, 1982, as amended by 68 FR 52836, Sept. 8, 2003; "
            "Doc. No. DOT-OST-2020-0251, 86 FR 2538, Jan. 13, 2021]")
    assert latest_change(note) == ("86 FR 2538", "2021-01-13")


def test_latest_change_handles_line_break_and_no_citation():
    assert latest_change("[DOT-OST-2022-0144,\n89 FR 102442, Dec. 17, 2024]") == ("89 FR 102442", "2024-12-17")
    assert latest_change("") == ("", "")


def test_split_heading():
    assert split_heading("§ 250.2a Policy regarding denied boarding.") == ("250.2a", "Policy regarding denied boarding")
    assert split_heading("Subpart E—Accessibility of Aircraft") == ("E", "Accessibility of Aircraft")
    assert split_heading("PART 250—OVERSALES") == ("250", "OVERSALES")
    # A question title keeps its question mark.
    assert split_heading("§ 382.93 Must carriers offer preboarding?")[1] == "Must carriers offer preboarding?"


def test_paragraphs_skip_notes_and_keep_examples_and_extracts():
    section = ET.fromstring(
        "<DIV8><HEAD>§ 1.1 Test.</HEAD>"
        "<P>(a) A rule with <I>italics</I>.<FTREF/></P>"
        "<EXAMPLE><HED>Example 1:</HED><PSPACE>A passenger books a flight.</PSPACE></EXAMPLE>"
        "<EXTRACT><HD1>Notice</HD1><P>Quoted text.</P></EXTRACT>"
        "<APPRO>(Approved by OMB)</APPRO><CITA>[1 FR 1, Jan. 1, 2000]</CITA></DIV8>")
    assert paragraphs(section) == ["(a) A rule with italics.",
                                   "Example 1: A passenger books a flight.",
                                   "Notice", "Quoted text."]


def test_paragraphs_flatten_table_rows():
    section = ET.fromstring("<DIV8><TABLE><TR><TD>a</TD><TD>b</TD></TR></TABLE></DIV8>")
    assert paragraphs(section) == ["a | b"]


def test_to_chunks_respects_the_word_limit():
    long_paragraph = " ".join(["word."] * (MAX_WORDS * 2 + 10))
    chunks = to_chunks(["Short paragraph here, five words.", long_paragraph])
    assert all(len(c.split()) <= MAX_WORDS for c in chunks)
    assert sum(len(c.split()) for c in chunks) == 5 + MAX_WORDS * 2 + 10


def test_heading_path_with_and_without_subpart():
    s = {"number": "382.73", "title": "Service animals", "subpart": "Subpart E Aircraft"}
    assert heading_path("382", "Disability", s) == "Part 382 Disability > Subpart E Aircraft > 382.73 Service animals"
    assert heading_path("250", "Oversales", {"number": "250.5", "title": "Amount"}) == "Part 250 Oversales > 250.5 Amount"


@pytest.mark.skipif(not CHUNKS.exists(), reason="run src/download.py and src/prepare.py first")
def test_processed_chunks():
    chunks = [json.loads(line) for line in open(CHUNKS)]
    assert len({c["section"] for c in chunks}) == 114
    assert all(len(c["text"].split()) - len(c["lead"].split()) <= MAX_WORDS for c in chunks)
    assert all(c["citation"].startswith("14 CFR ") and c["latest_change"] for c in chunks)


def test_leads_carry_the_top_level_paragraph_into_a_continuing_chunk():
    texts = ["(a) Domestic flights pay 400%.\n\n(1) One hour: nothing.",
             "(b) International flights pay as follows:\n\n(1) One to four hours: 200%.",
             "(2) Over four hours: 400%.\n\n(i) A roman item.",
             "(ii) Another roman item."]
    out = leads(texts, max_words=3)
    assert out[0] == "" and out[1] == ""              # both start a top-level paragraph
    assert out[2] == "[Continues (b): (b) International flights ...]"
    assert out[3] == out[2]                           # "(i)" wasn't taken for a top-level letter


def test_leads_empty_for_sections_without_lettered_paragraphs():
    assert leads(["Definitions start here.", "More definitions."]) == ["", ""]
