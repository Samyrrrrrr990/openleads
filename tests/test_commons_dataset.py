"""commons/formats.csv, as committed: every row must follow the Commons rules, so a pull
request can't add a name, an address, a free-mail domain or a format seen for fewer
than three people."""
import csv
from pathlib import Path

from openleads import commons

DATASET = Path(__file__).resolve().parent.parent / "commons" / "formats.csv"


def test_the_dataset_follows_the_rules():
    text = DATASET.read_text(encoding="utf-8")
    assert text.splitlines()[0] == ",".join(commons.HEADER)
    rows = list(csv.DictReader(text.splitlines()))
    kept, skipped = commons.read(text)
    assert skipped == 0, "rows that break the rules: fix or remove them"
    assert len(kept) == len(rows)
    keys = [(r["domain"], r["format"]) for r in rows]
    assert keys == sorted(set(keys)), "rows must be unique and sorted by domain, format"
    for r in rows:
        assert "@" not in ",".join(r.values())
        assert r["sources"] and all(commons._SOURCE_RE.match(s) for s in r["sources"].split())
