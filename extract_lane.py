#!/usr/bin/env python3
"""Extract Lane's Arabic-English Lexicon from the Lane's Lexicon project's
database into the two source files that parse_lane.py reads.

Not a build step, like convert.py: the extracted files are committed, so this
only needs running again to take in a new release of the database.

The database is the Lane's Lexicon project's `lexicon.sqlite`, release v1.0.9
of github.com/laneslexicon/LexiconDatabase. The release ships it zipped twice;
unzip `lexicon.sqlite.zip` and pass the resulting file:

  python3 extract_lane.py /path/to/lexicon.sqlite

Two of its tables are kept, with their values unaltered:

  root   -> sources/lane_roots.tsv          one row per root article
  entry  -> sources/lane_entries.jsonl.gz   one JSON object per entry

Left out, and why:
  - entry.perseusxml: the same entry in Perseus' original transliterated
    encoding (59 MB). `xml` is that text after the project's corrections, with
    the Arabic in Arabic script; it is the one the project itself displays.
  - entry.datasource, root.datasource: 1 on every row.
  - root.xml: despite the name it holds only the name of the Perseus source
    file the root came from (`z0`), which entry.file carries as well.
  - the tables xref (a word index), links (resolved cross-references), pos,
    alternate, itype and lexicon (one row of version metadata, recorded in
    SOURCES.md instead).

The entries file is JSON Lines rather than TSV because `xml` spans lines.
It is gzipped with a zero timestamp, so extracting the same release twice
writes the same bytes and git sees no change.
"""

import csv
import gzip
import json
import sqlite3
import sys
from pathlib import Path

HERE = Path(__file__).parent
ROOTS_OUT = HERE / "sources" / "lane_roots.tsv"
ENTRIES_OUT = HERE / "sources" / "lane_entries.jsonl.gz"

ROOT_COLUMNS = ("id", "word", "bword", "letter", "bletter", "supplement",
                "quasi", "alternates", "page")
ENTRY_COLUMNS = ("id", "root", "broot", "word", "bword", "itype", "nodeid",
                 "headword", "bareword", "page", "supplement", "file",
                 "nodenum", "type", "xml")


def main():
    if len(sys.argv) != 2:
        sys.exit("gebruik: python3 extract_lane.py /pad/naar/lexicon.sqlite")
    src = Path(sys.argv[1])
    if not src.exists():
        sys.exit("ontbreekt: %s" % src)
    con = sqlite3.connect("file:%s?mode=ro" % src, uri=True)

    roots = con.execute("SELECT %s FROM root ORDER BY id"
                        % ", ".join(ROOT_COLUMNS)).fetchall()
    for row in roots:
        for value in row:
            if isinstance(value, str) and ("\t" in value or "\n" in value):
                sys.exit("tab of regeleinde in root %r; TSV kan dat niet dragen"
                         % (row,))
    with ROOTS_OUT.open("w", encoding="utf-8", newline="") as f:
        out = csv.writer(f, delimiter="\t", lineterminator="\n",
                         quoting=csv.QUOTE_NONE, escapechar=None)
        out.writerow(ROOT_COLUMNS)
        out.writerows(roots)

    n = 0
    with ENTRIES_OUT.open("wb") as raw:
        with gzip.GzipFile(fileobj=raw, mode="wb", compresslevel=9,
                           filename="", mtime=0) as gz:
            for row in con.execute("SELECT %s FROM entry ORDER BY id"
                                   % ", ".join(ENTRY_COLUMNS)):
                record = dict(zip(ENTRY_COLUMNS, row))
                gz.write((json.dumps(record, ensure_ascii=False,
                                     separators=(",", ":")) + "\n").encode("utf-8"))
                n += 1

    print("lane_roots.tsv: %s wortels; lane_entries.jsonl.gz: %s lemma's (%.1f MB)"
          % (format(len(roots), ","), format(n, ","),
             ENTRIES_OUT.stat().st_size / 1e6))


if __name__ == "__main__":
    main()
