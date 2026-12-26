#!/usr/bin/env python3
"""Unit tests for verdict() in add_wazifa.py: four books of i'rab, one function.

Each case is a waw from waw_review.tsv, with what Safi, al-Darwish, al-Da''as
and al-I'rab al-muyassar say about it, the corpus tag, and the verdict that
follows. validate.py checks every row of that file against verdict(); these
cases check verdict() itself, against outcomes worked out by hand.

    python3 test_waw_review.py
"""

import sys

from add_wazifa import verdict

A, I, H = ("atf",), ("istinafiyyah",), ("haliyyah",)
OATH, TOGETHER, EMPHASIS, ASIDE = ("jarr",), ("maiyyah",), ("zaidah",), ("itiradiyyah",)
SILENT = ()

CASES = [
    # (what the case shows, votes, corpus tag, verdict)
    ("78:37:4 four books against the corpus", (A, A, A, A), "REM", "atf"),
    ("51:1:1 an oath the corpus counts as coupling", (OATH, OATH, OATH, OATH), "CONJ", "jarr"),
    ("3:142:12 four books with the corpus", (TOGETHER,) * 4, "COM", "maiyyah"),
    ("82:19:7 two votes are enough, a book may be silent", (H, SILENT, I, H), "REM", "haliyyah"),
    ("104:5:1 the parenthetical waw counts as istinafiyyah", (ASIDE, A, I, H), "CONJ", "istinafiyyah"),
    ("82:10:1 the first possibility weighs more", (H + I, H + I, H, H), "REM", "haliyyah"),
    ("82:16:1 less than two votes: the corpus stands", (A, SILENT, H, A + H), "CIRC", "haliyyah"),
    ("86:2:1 as many for both: the corpus stands", (ASIDE, A, A, ASIDE), "CONJ", "atf"),
    ("20:72:9 a tie of halves: the corpus stands", (A + OATH, A + OATH, OATH, A + OATH), "CONJ", "atf"),
    ("91:15:1 three possibilities in one book", (H + I, A, H, A + H + I), "CONJ", "atf"),
    ("25:60:7 a waw the books call redundant", (A + EMPHASIS, EMPHASIS, EMPHASIS, EMPHASIS), "CONJ", "zaidah"),
    ("2:253:35 SUP follows the books", (A, I, I, I), "SUP", "istinafiyyah"),
    ("5:104:17 SUP without a majority falls back on atf", (I, A + H, H, A + H), "SUP", "atf"),
    ("no book says anything", (SILENT,) * 4, "REM", "istinafiyyah"),
]


def main():
    failed = 0
    for name, votes, tag, want in CASES:
        got = verdict(votes, tag)
        if got != want:
            failed += 1
            print(f"FAIL  {name}: {got}, expected {want}")
    print(f"{len(CASES) - failed} of {len(CASES)} cases passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
