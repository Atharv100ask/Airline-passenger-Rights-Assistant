"""Stage 2: download the five parts of the federal rules from eCFR and record them.

How it works:
  1. Ask eCFR how current Title 14 is (its "up to date as of" date), unless a date is given.
  2. Download each part in PARTS as XML for that date. eCFR requires compressed
     responses, so the request accepts gzip and the reply is unzipped here.
  3. Save each file to data/raw/ and write one row per part to data/sources.csv:
     the part's title, the rules date, file size and a checksum, so anyone can check
     they have the same files.

Run:  .venv/bin/python src/download.py                    rules as of eCFR's latest date
      .venv/bin/python src/download.py --date 2026-12-10  rules as of a fixed date
"""

import argparse
import csv
import datetime
import gzip
import hashlib
import json
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
SOURCES = ROOT / "data" / "sources.csv"
API = "https://www.ecfr.gov/api/versioner/v1"
TITLE = 14
PARTS = ["250", "254", "259", "260", "382"]


def fetch(url):
    """GET a URL, accepting gzip as eCFR requires, and return the bytes."""
    req = urllib.request.Request(url, headers={"Accept-Encoding": "gzip",
                                               "User-Agent": "passenger-rights-assistant"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = resp.read()
        if resp.headers.get("Content-Encoding") == "gzip":
            data = gzip.decompress(data)
    return data


def latest_date():
    titles = json.loads(fetch(f"{API}/titles.json"))["titles"]
    return next(t["up_to_date_as_of"] for t in titles if t["number"] == TITLE)


def part_title(xml_bytes):
    """'PART 250—OVERSALES' -> 'Oversales'."""
    head = ET.fromstring(xml_bytes).find("HEAD")
    text = " ".join("".join(head.itertext()).split())
    return text.split("—", 1)[-1].capitalize()


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--date", help="rules date, YYYY-MM-DD (default: eCFR's latest)")
    args = parser.parse_args()
    date = args.date or latest_date()

    RAW.mkdir(parents=True, exist_ok=True)
    rows = []
    for part in PARTS:
        url = f"{API}/full/{date}/title-{TITLE}.xml?part={part}"
        data = fetch(url)
        name = f"title{TITLE}_part{part}.xml"
        (RAW / name).write_bytes(data)
        rows.append({
            "file": name,
            "citation": f"{TITLE} CFR Part {part}",
            "title": part_title(data),
            "rules_as_of": date,
            "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
            "downloaded": datetime.date.today().isoformat(),
            "url": url,
        })
        print(f"{name}: {rows[-1]['title']} ({len(data):,} bytes)")

    with open(SOURCES, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"Rules as of {date}; wrote {SOURCES.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
