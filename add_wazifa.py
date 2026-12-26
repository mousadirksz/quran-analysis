#!/usr/bin/env python3
"""Add a `wazifa` column: the classical (nahw) function name of each segment.

A "word" in the classical sense is then uniquely identified by
(lemma, kalima_type, wazifa): maa/ism/istifhamiyyah, maa/ism/shartiyyah and
maa/harf/nafiyah are three different words sharing one written form.

The function follows directly from the corpus POS tag, which was assigned
contextually per occurrence by the corpus annotators. Plain content words
(nouns, verbs, adjectives, pronouns, proper names, demonstratives) carry no
function label and keep NULL; the zuruf tags T/LOC get zarf labels.

The waw is the exception. Its tag is a choice between ʿatf, istiʾnaaf and
haal that grammarians argue about verse by verse, and in places the corpus
stands alone in it: it calls 78:37 وَمَا resumptive where four books of iʿraab
have it couple two words, and 51:1 وَٱلذَّٰرِيَٰتِ coordinating where all four read
an oath. waw_review.tsv holds the places that were read in those four books
(SOURCES.md, section 9), a function per book, and verdict() turns the four
into one. The tag itself stays what the corpus says: `tag` is the source,
`wazifa` is what this project makes of it.

Idempotent: safe to run again after rebuilding quran.db and re-running the
earlier migrations (add_kalima_type.py, add_damair_lemmas.py).
"""

import csv
import sqlite3
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).parent
REVIEW = HERE / "waw_review.tsv"

# Corpus tag -> classical function name.
WAZIFA = {
    # functions on asma'
    "REL": "mawsulah",          # relative: alladhi, maa, man
    "INTG": "istifhamiyyah",    # interrogative: maa, man, kayfa, hamza
    "COND": "shartiyyah",       # conditional: in, man, maa, mahmaa
    "T": "zarf_zaman",          # time adverb: idhaa, idh, yawma'idhin
    "LOC": "zarf_makan",        # place adverb: 'inda, bayna, haythu
    # huruf
    "P": "jarr",                # prepositions: min, fii, bi-, li-, waw qasam
    "CONJ": "atf",              # coordinating waw/fa
    "REM": "istinafiyyah",      # resumption waw/fa
    "CIRC": "haliyyah",         # circumstantial waw
    "COM": "maiyyah",           # waw of accompaniment
    "SUP": "zaidah",            # supplemental/redundant maa, waw
    "NEG": "nafiyah",           # negation: laa, maa, in, lam, lan
    "PRO": "nahiyah",           # prohibition: laa
    "PREV": "kaffah",           # preventive maa (innamaa)
    "SUB": "masdariyyah",       # subordinating: an, maa, law, kay
    "INT": "mufassirah",        # interpretive an
    "EXP": "istithnaiyyah",     # exceptive illaa
    "RES": "hasr",              # restriction illaa, innamaa
    "CERT": "tahqiq",           # certainty: qad
    "ACC": "nasikhah",          # inna and sisters
    "EMPH": "tawkid",           # lam/nun of emphasis
    "RSLT": "jawab_shart",      # fa in conditional apodosis
    "CAUS": "sababiyyah",       # causal fa
    "PRP": "taliliyyah",        # lam of purpose
    "IMPV": "amr",              # lam of command
    "FUT": "istiqbal",          # sa-, sawfa
    "DET": "tarif",             # definite article
    "VOC": "nida",              # yaa, ayyuhaa (the vocative particle prefix)
    "EQ": "taswiyah",           # equalization hamza (sawaa'un a-...)
    "INC": "ibtidaiyyah",       # inceptive: hattaa, bal
    "RET": "idrab",             # retraction: bal
    "ANS": "jawab",             # answer: na'am, balaa, idhan
    "SUR": "fujaiyyah",         # surprise: idhaa
    "EXH": "tahdid",            # exhortation: lawlaa, alaa
    "EXL": "tafsiliyyah",       # detailing: ammaa
    "AMD": "istidrak",          # amendment: laakin
    "AVR": "zajr",              # aversion: kallaa
    # content tags (N, PN, ADJ, IMPN, V, PRON, DEM, INL) keep NULL
}

# The columns of waw_review.tsv that hold a book's answer: Safi, Darwish,
# al-Daʿʿas and his co-authors, and al-Iʿrab al-muyassar.
BOOKS = ("safi", "darwish", "daas", "muyassar")
# How the waw is written as a segment of its own: وَ, and وَّ after idghaam.
WAW = ("wa", "w~a")
# The parenthetical waw (iʿtiraad) has no tag in the corpus. The sentence
# after it starts afresh and has no place in the one around it, so it counts
# as istiʾnaaf.
PARENTHESIS = "itiradiyyah"
# What a book's vote is worth, in twelfths: it has one, and where it allows
# more than one function the first counts for more than the rest.
SHARE = {1: (12,), 2: (8, 4), 3: (6, 3, 3)}
TWO_VOTES = 24


def verdict(votes, tag):
    """The function of a waw, from what the books say and the corpus tag.

    `votes` has a tuple per book, the functions it allows in its own order,
    empty where it says nothing about the waw. The function with most votes
    wins, if that is at least two votes and no other function has as many.
    Otherwise the corpus' own label stands -- except for SUP: none of the four
    books calls such a waw redundant as its first choice, so there the label
    is ʿatf, which is what Sibawayhi and most grammarians call the waw after a
    question hamza (Ibn Hisham, Mughni al-labib, p. 22).
    """
    count = Counter()
    for options in votes:
        for function, share in zip(options, SHARE[len(options)] if options else ()):
            count["istinafiyyah" if function == PARENTHESIS else function] += share
    best = max(count.values(), default=0)
    first = [function for function, n in count.items() if n == best]
    if best >= TWO_VOTES and len(first) == 1:
        return first[0]
    return "atf" if tag == "SUP" else WAZIFA[tag]


def read_review():
    """The rows of waw_review.tsv, with `place` (surah, ayah, word) and `votes`."""
    with REVIEW.open(encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh, delimiter="\t"))
    for row in rows:
        row["place"] = tuple(int(row[c]) for c in ("surah", "ayah", "word"))
        row["votes"] = [tuple(filter(None, row[book].split("/"))) for book in BOOKS]
    return rows


def main():
    db = HERE / "quran.db"
    conn = sqlite3.connect(str(db))
    cur = conn.cursor()

    cols = [row[1] for row in cur.execute("PRAGMA table_info(corpus)")]
    if "wazifa" not in cols:
        cur.execute("ALTER TABLE corpus ADD COLUMN wazifa TEXT")

    for tag, wazifa in WAZIFA.items():
        cur.execute("UPDATE corpus SET wazifa=? WHERE tag=?", (wazifa, tag))

    # The waws that were read. A row that no longer fits the corpus stops the
    # build: a verdict that lands on another word is worse than none.
    review = read_review()
    for row in review:
        cur.execute(
            "UPDATE corpus SET wazifa=? WHERE surah=? AND ayah=? AND word=? "
            "AND tag=? AND form_bw IN (?, ?)",
            (row["oordeel"], *row["place"], row["tag"], *WAW))
        if cur.rowcount != 1:
            sys.exit("%s: %d:%d:%d is not one waw with tag %s"
                     % (REVIEW.name, *row["place"], row["tag"]))

    cur.execute("CREATE INDEX IF NOT EXISTS idx_wazifa ON corpus(wazifa)")
    conn.commit()

    cur.execute(
        "SELECT COUNT(DISTINCT lemma||'|'||kalima_type||'|'||IFNULL(wazifa,'')) "
        "FROM corpus WHERE lemma!=''"
    )
    print("distinct words (lemma, kalima_type, wazifa):", cur.fetchone()[0])
    changed = sum(row["oordeel"] != WAZIFA[row["tag"]] for row in review)
    print("waws read in the books:", len(review), "- not as the corpus has it:", changed)
    for row in cur.execute(
        "SELECT lemma_ar, kalima_type, wazifa, COUNT(*) FROM corpus "
        "WHERE lemma='maA' GROUP BY kalima_type, wazifa ORDER BY 4 DESC"
    ):
        print(row)
    conn.close()


if __name__ == "__main__":
    main()
