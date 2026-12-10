#!/usr/bin/env python3
"""Load Lane's Arabic-English Lexicon into lane.db, and link it to the corpus
roots in quran.db.

E. W. Lane's *An Arabic-English Lexicon* (London, 1863-1893; eight parts,
3,064 pages) is the reference dictionary of classical Arabic in English. Lane
did not define words out of his own knowledge: he translated the classical
Arabic lexicons -- the Taj al-'Arus above all -- and names the source of every
signification in brackets: (S) al-Jawhari's Sihah, (K) the Qamus, (TA) the
Taj al-'Arus, and so on. He died in 1876 while working on the article qad;
Stanley Lane-Poole published the rest (parts 6-8) from his drafts, thinner
as the alphabet goes on, with a Supplement to parts 7 and 8 for the articles
the main text had to leave out ("See Supplement").

The text is the Perseus Digital Library's digitization as corrected by the
Lane's Lexicon project (LexiconDatabase v1.0.9), extracted unaltered into
sources/ by extract_lane.py. SOURCES.md has the provenance and what was
checked against what.

Why a second database file
--------------------------
The rendered text is 28 MB and quran.db is 95 MB already. GitHub refuses
files over 100 MiB, so the text goes into lane.db beside quran.db, and
quran.db gets the two small tables that say which root has which article:

  quran.db  lane_roots     one row per root article, as Lane heads it
            lane_root_map  which article serves which corpus root, and by
                           which rule
  lane.db   lane_entries   one row per entry, with its text as plain text
            lane_meta      what lane.db was built from, by hash

query.py attaches lane.db as `lane`; elsewhere: ATTACH 'lane.db' AS lane.

The text
--------
The entries are TEI XML. `text` renders them as plain text:
  - the headword block the entry opens with is left out; it is in `key`,
    `headword` and `itype`
  - a word Lane marks with a down-arrow, meaning it has its own entry, which
    the edition turned into a link, is written as Lane prints it: an arrow
    directly before the word
  - the aorist vowel (`aor.` followed by a vowel on a stretched line, as Lane
    prints it) is written that way, from the vowel the TEI records; the
    edition spells it as a made-up word (a double-fatha form for `ـَ`)
  - the lines of a verse of poetry are joined with ' / ', and the cells of
    the three tables with ' | ' and their rows with ' / '
  - the digitizers' own notes ('Perseus transcribers were unclear about...')
    are not Lane's and stand in braces
  - a page break is not text: it moves `page_end` instead
  - everything else is the text of the element, whitespace collapsed

Where the arrowed word sits inside a longer Arabic phrase (`rebuilt_phrases`
counts these per entry), the edition rebuilt the phrase around the link and
the word order is not reliable: the Perseus transcription keeps phrase order
inconsistently, and the edition reorders all of them by one rule. Where such
a phrase is a checkable Quran quote, the edition's order is the mushaf's in
most cases but not all (`python3 analyses.py lane`).

Pages
-----
`page` is where an entry begins and `page_end` where it ends, from the page
breaks inside it. The source's own `page` column is the page an entry ends
on; the source's root pages disagree with the page breaks for two roots in
five and are not used: a root article's pages are those of its entries.

Linking the roots
-----------------
Lane heads an article with the root as the lexicographers write it: hamza on
its seat, a final weak letter as alif maqsura, a doubled root with two
letters. The corpus writes every hamza as alif, a final ya as ya, and a
doubled root with three letters. `lane_root_map.match` says which rule linked
a pair:

  exact         the heading, vowel marks stripped and spelled the corpus'
                way, is the corpus root (امن, سأل -> سال, هدى -> هدي)
  doubled       a two-letter heading is a doubled root (رب -> ربب)
  reduplicated  a two-letter heading also holds the reduplicated quadri-
                literal: Lane treats زَلْزَلَ under زل (زل -> زلزل)
  weak_final    a corpus root in final waw or ya that nothing above links,
                served by the heading with the other weak letter: Lane heads
                some of these with alif maqsura only (قسى -> قسو)
  pointer       a corpus root whose every article says only "See X" is
                linked to article X as well: Lane treats most roots in final
                ya under waw, and heads the ya with a pointer (سعى: See سعو)
  review        read and decided by hand, in lane_root_review.tsv

A corpus root no rule links must have a row in lane_root_review.tsv, linked
or not, and a reviewed root the rules have since come to link is a stale row:
both stop the build, so no root is ever silently without a verdict.

Idempotent: lane.db is written to lane.db.tmp and moved into place only when
complete, and the two quran.db tables are dropped and rebuilt in one
transaction.
"""

import csv
import gzip
import hashlib
import json
import os
import re
import sqlite3
import sys
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).parent
DB = HERE / "quran.db"
LANE_DB = HERE / "lane.db"
LANE_TMP = HERE / "lane.db.tmp"
ROOTS_SRC = HERE / "sources" / "lane_roots.tsv"
ENTRIES_SRC = HERE / "sources" / "lane_entries.jsonl.gz"
REVIEW = HERE / "lane_root_review.tsv"

EDITION = "Lane's Lexicon project, LexiconDatabase v1.0.9"
LAST_PAGE = 3064            # the last page of the printed lexicon
SUPPLEMENT_FIRST_PAGE = 2983

MATCHES = ("exact", "doubled", "reduplicated", "weak_final", "pointer", "review")

# the whole text of a pointer entry: "See سعو"
POINTER = re.compile(r"See ([\u0621-\u064A]+)\.?")

# Arrowed words the edition kept as they were (a word, a split phrase, a
# pointer) against those it merged with the Arabic around them.
SIMPLE_REF = {"WO", "SO", "PO", "O"}

# vowel marks, the dagger alif and the tatweel
MARKS = re.compile("[ً-ٰٟـ]")
FOLD = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ؤ": "ا",
                      "ئ": "ا", "ء": "ا", "ى": "ي"})
LETTERS = re.compile("[ء-ي]+")
AORIST = {"Ba": "ـَ", "Bi": "ـِ", "Bu": "ـُ"}


def heading_key(heading):
    """A Lane root heading spelled the way the corpus spells roots."""
    return MARKS.sub("", heading).translate(FOLD)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


# --------------------------------------------------------------------------
# the text

def render(xml):
    """Plain text of one entry, its page breaks, and its rebuilt phrases.

    Returns (text, page_breaks, rebuilt, opens_with_break): `page_breaks`
    lists the page numbers of the breaks inside the entry, `rebuilt` counts
    the arrowed words the edition merged with the Arabic around them, and
    `opens_with_break` says whether a break comes before anything else.
    """
    root = ET.fromstring(xml)
    opens_with_break = (len(root) > 0 and root[0].tag == "pb"
                        and not (root.text or "").strip())
    out, breaks, rebuilt = [], [], [0]

    def inner(el):
        """Render the content of `el` (its text and children, not its tail)."""
        if el.text:
            out.append(el.text)
        children = list(el)
        lines = [c for c in children if c.tag == "L"]
        rows = [c for c in children if c.tag == "row"]
        for child in children:
            if child.tag == "L" and child is not lines[0]:
                out.append(" / ")
            if child.tag == "row" and child is not rows[0]:
                out.append(" / ")
            if child.tag == "cell" and child is not el.find("cell"):
                out.append(" | ")
            element(child)
            if child.tail:
                out.append(child.tail)

    def element(el):
        tag = el.tag
        if tag == "pb":
            if (el.get("n") or "").isdigit():
                breaks.append(int(el.get("n")))
        elif tag == "lb":
            out.append(" ")
        elif tag == "anchor":
            pass
        elif tag == "ref":
            if (el.get("subtype") or "") not in SIMPLE_REF:
                rebuilt[0] += 1
            out.append(" ↓" + (el.get("target") or "").strip() + " ")
        elif tag == "note":
            out.append(" {")
            inner(el)
            out.append("} ")
        elif tag == "form" and el.get("n") == "infl":
            for orth in el.iter("orth"):
                vowel = AORIST.get(orth.get("orig") or "")
                out.append(" " + (vowel or (orth.text or "").strip()) + " ")
        else:
            inner(el)

    # The headword block the entry opens with is not repeated in the text;
    # it is in `key`, `headword` and `itype`. Only a leading <form> is that
    # block: a <form> further on is an inflected form inside the prose.
    if root.text:
        out.append(root.text)
    for i, child in enumerate(root):
        if not (i == 0 and child.tag == "form" and not (root.text or "").strip()):
            element(child)
        if child.tail:
            out.append(child.tail)

    text = re.sub(r"\s+", " ", "".join(out)).strip()
    # the arrow and its word were padded so no neighbour sticks to them; a
    # punctuation mark after them goes back against the word, as in the print
    text = re.sub(r" ([,;:.)\]])", r"\1", text)
    text = re.sub(r"↓ ", "↓", text)
    if text.startswith(":") or text.startswith(","):
        text = text[1:].lstrip()
    return text, breaks, rebuilt[0], opens_with_break


def phrase_order(entries, verses):
    """Where a rebuilt phrase is a Quran quote, which word order is right.

    A rebuilt phrase is an arrowed word that the edition merged with the
    Arabic around it. Perseus has such a phrase as the rest of it followed by
    the arrowed part; the edition moves the arrowed part to where it reckons
    it belongs. For a phrase of three words or more that quotes the Quran,
    the consonantal skeleton of each order can be looked up in the mushaf,
    and the one that is found is the right one. Verses are joined within a
    sura, so a quote across a verse boundary counts.

    `verses` is (surah, text) in mushaf order. Returns a Counter with
    `rebuilt` (all of them), `short` (under three words, or the same both
    ways), `edition` (the edition's order is in the mushaf), `perseus` (the
    other order is), `both` and `neither` (not a Quran quote, or not one
    word for word).
    """
    from resolve_citations import normalize, skeleton

    def skel(s):
        return " " + skeleton(normalize(s)) + " "

    suras = defaultdict(list)
    for surah, text in verses:
        suras[surah].append(skeleton(normalize(text)))
    mushaf = " | ".join(" " + " ".join(v) + " " for _, v in sorted(suras.items()))

    counts = Counter()
    for e in entries:
        for foreign in ET.fromstring(e["xml"]).iter("foreign"):
            refs = list(foreign.iter("ref"))
            if len(refs) != 1 or (refs[0].get("subtype") or "") in SIMPLE_REF:
                continue
            counts["rebuilt"] += 1
            before, word, after = (foreign.text or ""), (refs[0].get("target") or ""), (refs[0].tail or "")
            edition = skel(before + " " + word + " " + after)
            perseus = skel(after + " " + before + " " + word)
            if len(edition.split()) < 3 or edition == perseus:
                counts["short"] += 1
                continue
            found = (edition in mushaf, perseus in mushaf)
            counts[{(True, True): "both", (True, False): "edition",
                    (False, True): "perseus", (False, False): "neither"}[found]] += 1
    return counts


# --------------------------------------------------------------------------
# the sources

def read_roots():
    with ROOTS_SRC.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))
    for r in rows:
        for k in ("id", "supplement", "quasi", "alternates", "page"):
            r[k] = int(r[k])
    return rows


def read_entries():
    with gzip.open(ENTRIES_SRC, "rt", encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def read_review():
    with REVIEW.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))
    seen = Counter(r["root_ar"] for r in rows)
    dup = sorted(r for r, n in seen.items() if n > 1)
    if dup:
        sys.exit("lane_root_review.tsv: wortel twee keer beoordeeld: %s" % ", ".join(dup))
    bad = [r["root_ar"] for r in rows if r["oordeel"] not in ("koppel", "geen")]
    if bad:
        sys.exit("lane_root_review.tsv: oordeel moet koppel of geen zijn: %s" % ", ".join(bad))
    return rows


# --------------------------------------------------------------------------
# the links

def pointer_targets(roots, entries):
    """{lane_id: headings} for every article that consists of pointer entries
    and nothing else, with the headings they send the reader to."""
    assigned = assign_roots(roots, entries)
    by_article = defaultdict(list)
    for e in entries:
        by_article[assigned[e["id"]]].append(e)
    out = {}
    for lane_id, es in by_article.items():
        if not all(e["type"] == 1 for e in es):
            continue
        found = [POINTER.fullmatch(render(e["xml"])[0]) for e in es]
        if all(found):
            out[lane_id] = {m.group(1) for m in found}
    return out


def link_roots(roots, corpus_roots, review, pointers):
    """{(root_ar, lane_id): match} for every corpus root Lane has an article on.
    `pointers` is pointer_targets(): the articles that only send the reader
    on, and where to."""
    links = {}
    linked = set()

    def add(root_ar, lane_id, match):
        links.setdefault((root_ar, lane_id), match)
        linked.add(root_ar)

    for r in roots:
        key = heading_key(r["word"])
        if not LETTERS.fullmatch(key):
            continue
        if key in corpus_roots:
            add(key, r["id"], "exact")
        if len(key) == 2:
            if key + key[1] in corpus_roots:
                add(key + key[1], r["id"], "doubled")
            if key + key in corpus_roots:
                add(key + key, r["id"], "reduplicated")

    # Only for a root nothing has linked yet: where both weak letters head an
    # article (جوى beside جو for the corpus' جوو) they are different roots.
    for r in roots:
        key = heading_key(r["word"])
        if len(key) == 3 and key[-1] in "وي":
            other = key[:-1] + ("ي" if key[-1] == "و" else "و")
            if other in corpus_roots and other not in linked:
                links.setdefault((other, r["id"]), "weak_final")
    linked |= {root_ar for root_ar, _ in links}

    # A root whose articles all say "See X" is treated under X: the pointer
    # stays linked, as Lane prints it, and X is linked beside it.
    by_heading = defaultdict(list)
    for r in roots:
        by_heading[MARKS.sub("", r["word"])].append(r["id"])
    articles = defaultdict(set)
    for root_ar, lane_id in links:
        articles[root_ar].add(lane_id)
    for root_ar, ids in sorted(articles.items()):
        if all(i in pointers for i in ids):
            for heading in sorted(set().union(*(pointers[i] for i in ids))):
                for lane_id in by_heading.get(heading, []):
                    links.setdefault((root_ar, lane_id), "pointer")

    by_place = defaultdict(list)
    for r in roots:
        by_place[(r["word"], r["supplement"], r["page"])].append(r["id"])
    stale, undecided, problems = [], [], []
    for row in review:
        root_ar = row["root_ar"]
        if root_ar not in corpus_roots:
            problems.append("%s is geen wortel van het corpus" % root_ar)
            continue
        if root_ar in linked:
            stale.append(root_ar)
            continue
        if row["oordeel"] == "koppel":
            place = (row["lane_kop"], int(row["supplement"]), int(row["pagina"]))
            ids = by_place.get(place, [])
            if len(ids) != 1:
                problems.append("%s: kop %s (supplement %s, p. %s) wijst %d artikelen aan"
                                % (root_ar, place[0], place[1], place[2], len(ids)))
                continue
            links[(root_ar, ids[0])] = "review"
    reviewed = {row["root_ar"] for row in review}
    undecided = sorted(corpus_roots - linked - reviewed)
    if stale:
        problems.append("al door de regels gekoppeld, de beoordeling is verouderd: %s"
                        % ", ".join(sorted(stale)))
    if undecided:
        problems.append("geen koppeling en geen oordeel in lane_root_review.tsv: %s"
                        % ", ".join(undecided))
    if problems:
        sys.exit("lane_root_review.tsv klopt niet met de data:\n  " + "\n  ".join(problems))
    return links


# --------------------------------------------------------------------------
# the build

def assign_roots(roots, entries):
    """lane_id for every entry: its heading and part, and of two articles
    with the same heading in the same part, the last one before it."""
    by_heading = defaultdict(list)
    for r in roots:
        by_heading[(r["word"], r["supplement"])].append(r)
    for rs in by_heading.values():
        rs.sort(key=lambda r: (r["page"], r["id"]))
    assigned = {}
    for e in entries:
        cands = by_heading.get((e["root"], e["supplement"]))
        if not cands:
            sys.exit("lemma %s staat onder kop %s, die niet in lane_roots.tsv staat"
                     % (e["nodeid"], e["root"]))
        before = [r for r in cands if r["page"] <= e["page"]]
        assigned[e["id"]] = (before[-1] if before else cands[0])["id"]
    return assigned


def build_lane_db(entries, assigned, rendered):
    if LANE_TMP.exists():
        LANE_TMP.unlink()
    con = sqlite3.connect(LANE_TMP)
    con.execute("""CREATE TABLE lane_entries (
        id INTEGER PRIMARY KEY,
        nodeid TEXT NOT NULL UNIQUE,
        seq INTEGER NOT NULL UNIQUE,
        lane_id INTEGER NOT NULL,
        root_heading TEXT NOT NULL,
        key TEXT,
        headword TEXT,
        bareword TEXT,
        itype TEXT,
        page INTEGER NOT NULL,
        page_end INTEGER NOT NULL,
        supplement INTEGER NOT NULL,
        kind TEXT NOT NULL,
        rebuilt_phrases INTEGER NOT NULL,
        text TEXT NOT NULL)""")
    rows = []
    for e in entries:
        text, page, page_end, rebuilt = rendered[e["id"]]
        rows.append([e["id"], e["nodeid"], None, assigned[e["id"]], e["root"],
                     e["word"] or None, e["headword"] or None, e["bareword"] or None,
                     e["itype"] or None, page, page_end, e["supplement"],
                     "pointer" if e["type"] == 1 else "entry", rebuilt, text])
    # document order: by page, then by Perseus' node number within a page
    order = sorted(range(len(rows)), key=lambda i: (rows[i][9], entries[i]["nodenum"], rows[i][0]))
    for seq, i in enumerate(order, 1):
        rows[i][2] = seq
    con.executemany("INSERT INTO lane_entries VALUES (%s)" % ",".join("?" * 15), rows)
    con.execute("CREATE INDEX idx_lane_entries_root ON lane_entries(lane_id, seq)")
    con.execute("CREATE INDEX idx_lane_entries_bareword ON lane_entries(bareword)")
    con.execute("CREATE TABLE lane_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    meta = [("edition", EDITION),
            ("built_by", "parse_lane.py"),
            ("entries", str(len(rows))),
            ("source " + ROOTS_SRC.name, sha256(ROOTS_SRC)),
            ("source " + ENTRIES_SRC.name, sha256(ENTRIES_SRC)),
            ("source " + REVIEW.name, sha256(REVIEW))]
    con.executemany("INSERT INTO lane_meta VALUES (?, ?)", meta)
    con.commit()
    con.execute("VACUUM")
    con.close()


def main():
    for path in (ROOTS_SRC, ENTRIES_SRC, REVIEW, DB):
        if not path.exists():
            sys.exit("ontbreekt: %s" % path)
    roots = read_roots()
    entries = read_entries()
    review = read_review()

    q = sqlite3.connect(DB)
    corpus_roots = {r for (r,) in q.execute(
        "SELECT DISTINCT root_ar FROM corpus WHERE root_ar IS NOT NULL AND root_ar <> ''")}
    links = link_roots(roots, corpus_roots, review, pointer_targets(roots, entries))

    assigned = assign_roots(roots, entries)
    rendered = {}
    for e in entries:
        text, breaks, rebuilt, opens_with_break = render(e["xml"])
        if breaks:
            # the entry began on the page before its first break, unless the
            # break comes before anything of the entry itself
            page = min(breaks) if opens_with_break else min(breaks) - 1
            page_end = max(breaks)
        else:
            page = page_end = e["page"]
        rendered[e["id"]] = (text, page, page_end, rebuilt)

    per_root = defaultdict(list)
    for e in entries:
        per_root[assigned[e["id"]]].append(rendered[e["id"]])

    build_lane_db(entries, assigned, rendered)

    cur = q.cursor()
    cur.execute("BEGIN")
    cur.execute("DROP TABLE IF EXISTS lane_root_map")
    cur.execute("DROP TABLE IF EXISTS lane_roots")
    cur.execute("""CREATE TABLE lane_roots (
        lane_id INTEGER PRIMARY KEY,
        heading TEXT NOT NULL,
        letter TEXT NOT NULL,
        supplement INTEGER NOT NULL,
        quasi INTEGER NOT NULL,
        page INTEGER NOT NULL,
        page_end INTEGER NOT NULL,
        n_entries INTEGER NOT NULL)""")
    root_rows = []
    for r in roots:
        mine = per_root.get(r["id"], [])
        if mine:
            page, page_end = min(m[1] for m in mine), max(m[2] for m in mine)
        else:
            # an article with no entry of its own (a heading the source
            # repeats); only here is the source's root page all there is
            page = page_end = r["page"]
        root_rows.append((r["id"], r["word"], r["letter"], r["supplement"],
                          r["quasi"], page, page_end, len(mine)))
    cur.executemany("INSERT INTO lane_roots VALUES (?,?,?,?,?,?,?,?)", root_rows)
    cur.execute("""CREATE TABLE lane_root_map (
        root_ar TEXT NOT NULL,
        lane_id INTEGER NOT NULL REFERENCES lane_roots(lane_id),
        match TEXT NOT NULL,
        PRIMARY KEY (root_ar, lane_id))""")
    cur.executemany("INSERT INTO lane_root_map VALUES (?,?,?)",
                    sorted((k[0], k[1], m) for k, m in links.items()))
    cur.execute("CREATE INDEX idx_lane_root_map_lane ON lane_root_map(lane_id)")
    q.commit()
    q.close()
    os.replace(LANE_TMP, LANE_DB)

    linked = {k[0] for k in links}
    by_match = Counter(links.values())
    print("lane.db: %s lemma's onder %s wortelkoppen, %.1f MB"
          % (format(len(entries), ","), format(len(roots), ","), LANE_DB.stat().st_size / 1e6))
    print("lane_root_map: %s van %s corpuswortels hebben een artikel (%s)"
          % (format(len(linked), ","), format(len(corpus_roots), ","),
             ", ".join("%s %d" % (m, by_match[m]) for m in MATCHES if by_match[m])))
    print("zonder artikel: %d, met een reden in %s"
          % (len(corpus_roots - linked), REVIEW.name))


if __name__ == "__main__":
    main()
