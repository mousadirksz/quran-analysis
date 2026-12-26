#!/usr/bin/env python3
"""Build the website: every document and every layer of quran.db as static HTML.

    python3 site/build_site.py               write the site to _site/
    python3 site/build_site.py --serve       ... and serve it on localhost:8000
    python3 site/build_site.py --out DIR     write it somewhere else

The database pipeline is standard library only. This script is not part of
that pipeline, and it needs two packages to render the documents the way
GitHub does: markdown-it-py and mdit-py-plugins (site/requirements.txt).
quran.db, and lane.db beside it, are opened read-only; nothing in the
repository is changed. Without lane.db the site is built without Lane.

What is generated, and from where:

  /                     what is here, with the counts read from quran.db
  /boeken/...           docs/sarf-nl.md, docs/nahw-nl.md, docs/sibawayh-nl.md
  /analyse/...          BEVINDINGEN.md, OBSERVATIES.md, docs/hafs-warsh.md, and
                        overviews of the wujuh and riwaya layers from the tables
  /over/...             README.md, SOURCES.md, OPENSTAAND.md
  /soera/<n>/           one page per sura: the text, word for word
  /soera/<n>/<v>/       one page per verse: every layer the database has for it
  /wortel/<slug>/       one page per root: lemmas, occurrences, wujuh, and Lane's
                        article on it, an anchor per entry (#lane-<Perseus node id>)
  /lemma/<slug>/        one page per lemma: every verse it stands in, the words
                        that carry it marked; every lemma on the site links here
  /film/...             the films in video/, copied as they are
  /zoeken/              search in the browser: verses, roots, lemmas, glosses,
                        and the headings of the documents

Nothing on the pages is typed by hand. Every number is counted at build time,
every Arabic word is cut from the database, and a verse reference in a
document (2:255) becomes a link only when that verse exists.
"""

import argparse
import functools
import html
import http.server
import json
import re
import shutil
import sqlite3
import subprocess
import sys
import unicodedata
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))

# The same repair verses.text_ar received, and the same normalization as
# verses.text_normalized: the site shows what the database holds.
from add_metadata import repair_markers  # noqa: E402
from add_wazifa import WAZIFA  # noqa: E402
from resolve_citations import normalize  # noqa: E402
# The corpus writes the hamza of a root as alif (امن); every page writes it
# as ء (ء م ن). The database and the page addresses keep the corpus spelling.
from root_letters import hamza_root  # noqa: E402

try:
    from markdown_it import MarkdownIt
    from markdown_it.token import Token
    from mdit_py_plugins.footnote import footnote_plugin
except ImportError:
    sys.exit("nodig: pip install -r site/requirements.txt")

REPO_URL = "https://github.com/mousadirksz/quran-analysis"
CORPUS_URL = "https://corpus.quran.com"
E = html.escape
AR_DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")
ARABIC_LETTER = re.compile("[%s-%s%s-%s]" % (chr(0x0621), chr(0x064A), chr(0x0671), chr(0x06D3)))
LATIN_LETTER = re.compile(r"[A-Za-z]")


def nl(n):
    """A count the Dutch way: 77.429."""
    return f"{n:,}".replace(",", ".")


# ── the documents ───────────────────────────────────────────────────────────
# (source, url, section, card title, card text). The text on the cards is the
# only prose this script adds; every figure comes from the documents or the db.
DOCS = [
    ("docs/sarf-nl.md", "boeken/sarf/", "boeken", "Ṣarf — de vormleer",
     "Een leerboek in eenentwintig hoofdstukken, van wat een woord is tot iʿlāl, "
     "met elk voorbeeld en elke telling uit de Koran zelf."),
    ("docs/nahw-nl.md", "boeken/nahw/", "boeken", "Naḥw — de zinsleer",
     "Het vervolg over de zin: iʿrāb en bināʾ, de naamwoordelijke en de "
     "werkwoordelijke zin, en waar de riwaayaat de uitgang anders lezen."),
    ("docs/sibawayh-nl.md", "boeken/sibawayh/", "boeken", "Sībawayh en al-Kitāb",
     "Achtergrond: wie Sībawayh was, wat zijn boek bevat en hoe het de canon werd."),
    ("BEVINDINGEN.md", "analyse/bevindingen/", "analyse", "Bevindingen",
     "Wat de data bleek te zeggen, elk cijfer met de analyse die het reproduceert."),
    ("OBSERVATIES.md", "analyse/observaties/", "analyse", "Observaties",
     "Tellingen en verdelingen: kalima, lemma, wortel, en de vier wujuh-werken."),
    ("docs/hafs-warsh.md", "analyse/hafs-warsh/", "analyse", "Hafs tegenover Warsh",
     "De vergelijking van twee riwaayaat, met elk farsh-verschil en zijn vers."),
    ("README.md", "over/database/", "over", "De database (Engels)",
     "Schema, voorbeeldqueries, pijplijn, datakwaliteit en bekende beperkingen."),
    ("SOURCES.md", "over/bronnen/", "over", "Bronnen en licenties (Engels)",
     "Herkomst van elke bron: editie, licentie, en wat dit project zelf afleidde."),
    ("OPENSTAAND.md", "over/openstaand/", "over", "Openstaand",
     "Wat er nog ligt, en bij wie."),
]
DOC_URL = {src: url for src, url, *_ in DOCS}
DOC_URL.update({Path(src).name: url for src, url, *_ in DOCS})

NAV = [("soera/", "Koran", "soera"), ("wortel/", "Wortels", "wortel"),
       ("boeken/", "Boeken", "boeken"), ("analyse/", "Analyse", "analyse"),
       ("film/", "Film", "film"), ("zoeken/", "Zoeken", "zoeken"),
       ("over/", "Over", "over")]


# ── labels ──────────────────────────────────────────────────────────────────
# The corpus tagset, in Dutch; the definitions are the corpus' own.
TAGS = {
    "N": "zelfstandig naamwoord", "PN": "eigennaam", "ADJ": "bijvoeglijk naamwoord",
    "IMPN": "gebiedend werkwoordelijk naamwoord", "PRON": "persoonlijk voornaamwoord",
    "DEM": "aanwijzend voornaamwoord", "REL": "betrekkelijk voornaamwoord",
    "T": "bijwoord van tijd", "LOC": "bijwoord van plaats", "V": "werkwoord",
    "P": "voorzetsel", "EMPH": "lām van nadruk", "IMPV": "lām van gebod",
    "PRP": "lām van doel", "CONJ": "nevenschikkend voegwoord",
    "SUB": "onderschikkend voegwoord", "ACC": "partikel van de naṣb",
    "AMD": "partikel van verbetering", "ANS": "antwoordpartikel",
    "AVR": "partikel van afwijzing", "CAUS": "partikel van oorzaak",
    "CERT": "partikel van zekerheid", "CIRC": "partikel van omstandigheid",
    "COM": "partikel van begeleiding", "COND": "voorwaardepartikel",
    "EQ": "partikel van gelijkstelling", "EXH": "partikel van aansporing",
    "EXL": "partikel van uitleg", "EXP": "partikel van uitzondering",
    "FUT": "partikel van de toekomst", "INC": "inleidend partikel",
    "INT": "partikel van verklaring", "INTG": "vraagpartikel",
    "NEG": "ontkenningspartikel", "PREV": "verhinderend partikel",
    "PRO": "verbodspartikel", "REM": "partikel van hervatting",
    "RES": "partikel van beperking", "RET": "partikel van terugname",
    "RSLT": "partikel van gevolg", "SUP": "toegevoegd partikel",
    "SUR": "partikel van verrassing", "VOC": "vocatiefpartikel",
    "INL": "losse letters (muqaṭṭaʿāt)", "DET": "lidwoord",
}
KALIMA = {"ism": "ism", "fiil": "fiʿl", "harf": "ḥarf", "muqattaat": "muqaṭṭaʿāt"}
ASPECT = {"PERF": "māḍī", "IMPF": "muḍāriʿ", "IMPV": "amr"}
CASE = {"NOM": "marfūʿ", "ACC": "manṣūb", "GEN": "majrūr"}
MOOD = {"SUBJ": "manṣūb", "JUS": "majzūm"}
SEGTYPE = {"PREFIX": "voorvoegsel", "STEM": "stam", "SUFFIX": "achtervoegsel"}
WORKS = [  # in the order the authors died
    ("ibnsallam", "Yaḥyā ibn Sallām", "200"),
    ("askari", "Abū Hilāl al-ʿAskarī", "±395"),
    ("damaghani", "ad-Dāmaghānī", "478"),
    ("ibnjawzi", "Ibn al-Jawzī", "597"),
]
WORK_NAME = {w: n for w, n, _ in WORKS}
WORK_ORDER = {w: i for i, (w, *_rest) in enumerate(WORKS)}
CONFIDENCE = {"high": ("attestatie", "ok"), "medium": ("waarschijnlijk", "mid"),
              "low": ("kandidaat", "low")}
KIND = {"farsh": "farsh", "usul": "uṣūl", "notatie": "notatie",
        "uitgesloten": "uitgesloten", "onzeker": "onzeker"}
ROMAN = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII", "XIII",
         "XIV", "XV"]
RIWAYA_ORDER = ["hafs", "shouba", "warsh", "qaloon", "bazzi", "qumbul", "doori", "soosi"]

# A root's address. Buckwalter is the corpus' own spelling of a root, but it
# uses both cases (s and S are two letters), which a case-insensitive file
# system would fold together. So every letter gets a lowercase name, and the
# names are joined with hyphens: رحم -> r-hh-m, علم -> c-l-m.
BW_SLUG = {"A": "a", "b": "b", "t": "t", "v": "th", "j": "j", "H": "hh", "x": "kh",
           "d": "d", "*": "dh", "r": "r", "z": "z", "s": "s", "$": "sh", "S": "ss",
           "D": "dd", "T": "tt", "Z": "zz", "E": "c", "g": "gh", "f": "f", "q": "q",
           "k": "k", "l": "l", "m": "m", "n": "n", "h": "h", "w": "w", "y": "y"}


def root_slug(bw):
    return "-".join(BW_SLUG[c] for c in bw)


# A lemma's address: the consonants of its Buckwalter spelling, named as in a
# root's address, with every hamza as "e" and the vowels and signs left out;
# lemmas that come out the same are numbered by how often they occur, the most
# frequent bare: qaAla -> q-a-l, {ll~ah -> a-l-l-h.
LEMMA_EXTRA = {"'": "e", ">": "e", "<": "e", "&": "e", "}": "e", "{": "a", "|": "a",
               "Y": "y", "p": "t"}


def lemma_slugs(occ):
    slugs, taken = {}, Counter()
    for lem in sorted(occ, key=lambda k: (-len(occ[k]), k)):
        base = "-".join(BW_SLUG.get(c) or LEMMA_EXTRA[c] for c in lem
                        if c in BW_SLUG or c in LEMMA_EXTRA) or "x"
        taken[base] += 1
        slugs[lem] = base if taken[base] == 1 else f"{base}-{taken[base]}"
    return slugs


def lemma_link(p, data, x):
    """A lemma in Arabic, leading to its page: every verse it stands in."""
    return (f'<a href="{p}lemma/{data.lemma_slug[x["lemma"]]}/" lang="ar" dir="rtl" '
            f'title="alle verzen met dit lemma">{E(x["lemma_ar"])}</a>')


def spaced(root_ar):
    return " ".join(root_ar)


# The heading of the section in the sarf book that says why a root is written
# with ء; a root page whose corpus spelling has an alif links to it.
SARF_HAMZA = "Alif of hamza?"


def ar(text, cls="ar", tag="span"):
    return f'<{tag} class="{cls}" lang="ar" dir="rtl">{E(text)}</{tag}>'


def ref(s, a):
    return f"{s}:{a}"


# ── the data ────────────────────────────────────────────────────────────────
class Data:
    """Everything the pages need, read once."""

    def __init__(self, db):
        con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        con.row_factory = sqlite3.Row
        q = lambda sql, *a: con.execute(sql, a).fetchall()  # noqa: E731
        self.q = q

        self.surahs = {r["number"]: r for r in q("SELECT * FROM surahs ORDER BY number")}
        self.verses = {}
        self.juz_of = {}
        for r in q("SELECT surah, ayah, text_ar, text_normalized, word_count, juz, hizb "
                   "FROM verses ORDER BY surah, ayah"):
            self.verses[(r["surah"], r["ayah"])] = r
        self.ayahs = defaultdict(list)
        for s, a in self.verses:
            self.ayahs[s].append(a)

        # segments, grouped by verse and word
        self.segments = defaultdict(list)          # (s, a) -> rows
        self.seg_by_id = {}
        for r in q('SELECT id, surah, ayah, word, segment, form_ar, tag, segment_type, pos, '
                   'lemma, lemma_ar, root, root_ar, aspect, verb_form, voice, derivation, person, '
                   'gender, number, "case", mood, state, special, kalima_type, wazifa '
                   'FROM corpus ORDER BY surah, ayah, word, segment'):
            self.segments[(r["surah"], r["ayah"])].append(r)
            self.seg_by_id[r["id"]] = r
        self.words = {}                            # (s, a) -> [(word, form, segs)]
        for key, segs in self.segments.items():
            byw = defaultdict(list)
            for r in segs:
                byw[r["word"]].append(r)
            self.words[key] = [(w, repair_markers("".join(x["form_ar"] for x in byw[w])),
                                byw[w]) for w in sorted(byw)]
        self.gloss = {(r["surah"], r["ayah"], r["word"]): r["gloss_en"]
                      for r in q("SELECT * FROM word_glosses")}

        # the treebank
        self.syn_by_tid = {}
        self.syn_by_corpus = {}
        deps = defaultdict(list)
        for r in q("SELECT tid, sentence_id, surah, ayah, word, segment, corpus_id, token_ar, "
                   "pos, rel_label, rel_label_ar, head_tid, is_implicit FROM syntax"):
            self.syn_by_tid[r["tid"]] = r
            if r["corpus_id"] is not None:
                self.syn_by_corpus[r["corpus_id"]] = r
            if r["head_tid"] is not None:
                deps[r["head_tid"]].append(r["tid"])
        # A posited token stands at no written place. It is shown on the verse
        # of what it hangs on and of what hangs on it.
        self.implicit = defaultdict(list)          # (s, a) -> rows
        first_verse = {}
        for r in self.syn_by_tid.values():
            if r["surah"] is not None:
                first_verse.setdefault(r["sentence_id"], (r["surah"], r["ayah"]))
        for r in self.syn_by_tid.values():
            if not r["is_implicit"]:
                continue
            where = set()
            h = self.syn_by_tid.get(r["head_tid"])
            if h is not None and h["surah"] is not None:
                where.add((h["surah"], h["ayah"]))
            for d in deps[r["tid"]]:
                dr = self.syn_by_tid[d]
                if dr["surah"] is not None:
                    where.add((dr["surah"], dr["ayah"]))
            if not where and r["sentence_id"] in first_verse:
                where.add(first_verse[r["sentence_id"]])
            for v in where:
                self.implicit[v].append(r)

        self.wujuh = defaultdict(list)             # (s, a) -> rows
        self.wujuh_by_root = defaultdict(list)     # root_ar -> rows
        self.wujuh_rows = q("SELECT * FROM wujuh")
        self.wujuh_citation = defaultdict(list)    # one citation -> its rows
        for r in self.wujuh_rows:
            self.wujuh[(r["surah"], r["ayah"])].append(r)
            if r["root_ar"]:
                self.wujuh_by_root[r["root_ar"]].append(r)
            self.wujuh_citation[citation_key(r)].append(r)
        self.alignment = {(r["work"], r["headword"], r["sense_nr"], r["gloss"]): r
                          for r in q("SELECT * FROM sense_alignment")}
        self.agreement = [tuple(r) for r in q(
            "SELECT n_works, COUNT(DISTINCT canonical_id) FROM sense_alignment "
            "GROUP BY n_works ORDER BY n_works")]

        self.irab = defaultdict(list)
        for r in q("SELECT * FROM irab ORDER BY id"):
            self.irab[(r["surah"], r["ayah"])].append(r)

        self.riwayat = {r["code"]: r for r in q("SELECT * FROM riwayat")}
        self.riwaya_hafs = defaultdict(list)       # (s, a) -> rows against Hafs
        for r in q("SELECT * FROM riwaya_diff WHERE riwaya_a = 'hafs' ORDER BY id"):
            self.riwaya_hafs[(r["surah"], r["ayah_a"])].append(r)
        self.pairs = q("""
            SELECT riwaya_a, riwaya_b, pair_type, MAX(reviewed) AS reviewed,
                   COUNT(*) AS places,
                   SUM(kind = 'farsh') AS farsh, SUM(kind = 'usul') AS usul,
                   SUM(kind = 'notatie') AS notatie
            FROM riwaya_diff GROUP BY riwaya_a, riwaya_b""")

        # lemmas: every segment with a lemma, by the corpus' Buckwalter lemma
        # (one to one with lemma_ar), and the address of each lemma's page
        self.lemma_occ = defaultdict(list)         # lemma -> segment rows
        for segs in self.segments.values():
            for x in segs:
                if x["lemma"]:
                    self.lemma_occ[x["lemma"]].append(x)
        self.lemma_slug = lemma_slugs(self.lemma_occ)

        # roots: Buckwalter and Arabic are one to one in the corpus
        self.roots = {}
        for r in q("SELECT root, root_ar, COUNT(*) AS n, COUNT(DISTINCT lemma_ar) AS lemmas, "
                   "COUNT(DISTINCT surah) AS suras, COUNT(DISTINCT surah || ':' || ayah) AS verses "
                   "FROM corpus WHERE root IS NOT NULL GROUP BY root, root_ar"):
            self.roots[r["root_ar"]] = dict(r)
        slugs = {root_slug(v["root"]) for v in self.roots.values()}
        assert len(slugs) == len(self.roots), "two roots share an address"
        self.root_occ = defaultdict(list)          # root_ar -> stem segments
        for segs in self.segments.values():
            for r in segs:
                if r["root_ar"]:
                    self.root_occ[r["root_ar"]].append(r)

        # the most frequent gloss of each lemma, from the written words its
        # stems stand in. A word that is the stem alone, or the stem with the
        # article, speaks for the lemma; one that carries "and", "in" or
        # "your" only when the lemma never stands bare (رحمة: "mercy", not
        # "and mercy"; رب: "(the) Lord", not "your Lord").
        gl_plain, gl_all = defaultdict(Counter), defaultdict(Counter)
        for (s, a), words in self.words.items():
            for w, _form, segs in words:
                g = self.gloss.get((s, a, w))
                stems = [x for x in segs if x["segment_type"] == "STEM" and x["lemma_ar"]]
                if not g or not stems:
                    continue
                plain = len(stems) == 1 and all(
                    x["tag"] == "DET" for x in segs if x["segment_type"] != "STEM")
                for x in stems:
                    gl_all[x["lemma_ar"]][g] += 1
                    if plain:
                        gl_plain[x["lemma_ar"]][g] += 1
        self.lemma_gloss = {k: (gl_plain.get(k) or c).most_common(1)[0][0]
                            for k, c in gl_all.items()}

        # Lane's Lexicon: the articles on each root (lane_root_map), the entry
        # on each lemma (lane_lemma_map), and the text of those articles from
        # lane.db beside quran.db. parse_lane.py is an optional step, so
        # without these the pages are built without Lane.
        self.lane_articles = defaultdict(list)     # root_ar -> [article]
        self.lane_entry = {}                       # lane_entries.id -> row
        self.lane_lemma = {}                       # corpus.lemma -> (match, entry id)
        lane_db = Path(db).with_name("lane.db")
        tables = {r[0] for r in q("SELECT name FROM sqlite_master WHERE type = 'table'")}
        self.has_lane = lane_db.is_file() and {"lane_roots", "lane_root_map",
                                               "lane_lemma_map"} <= tables
        if self.has_lane:
            con.execute("ATTACH DATABASE ? AS lane", (f"file:{lane_db}?mode=ro",))
            arts = {r["lane_id"]: dict(r, entries=[]) for r in q(
                "SELECT lane_id, heading, supplement, page, page_end FROM lane_roots "
                "WHERE lane_id IN (SELECT lane_id FROM lane_root_map)")}
            for r in q("SELECT id, nodeid, lane_id, headword, itype, page, page_end, kind, text "
                       "FROM lane.lane_entries WHERE lane_id IN "
                       "(SELECT lane_id FROM main.lane_root_map) ORDER BY seq"):
                arts[r["lane_id"]]["entries"].append(r)
                self.lane_entry[r["id"]] = r
            for r in q("SELECT root_ar, lane_id FROM lane_root_map"):
                self.lane_articles[r["root_ar"]].append(arts[r["lane_id"]])
            for r in q("SELECT lemma, match, entry_id FROM lane_lemma_map"):
                self.lane_lemma[r["lemma"]] = (r["match"], r["entry_id"])

        self.counts = dict(
            surahs=len(self.surahs), verses=len(self.verses),
            words=sum(len(w) for w in self.words.values()),
            segments=len(self.seg_by_id), roots=len(self.roots),
            lemmas=q("SELECT COUNT(DISTINCT lemma) FROM corpus WHERE lemma IS NOT NULL")[0][0],
            wujuh=len(self.wujuh_rows),
            wujuh_high=sum(r["confidence"] == "high" for r in self.wujuh_rows),
            senses=len({(r["work"], r["headword"], r["sense_nr"]) for r in self.wujuh_rows}),
            canonical=q("SELECT COUNT(DISTINCT canonical_id) FROM sense_alignment")[0][0],
            syntax=len(self.syn_by_tid),
            implicit=sum(r["is_implicit"] for r in self.syn_by_tid.values()),
            irab=q("SELECT COUNT(DISTINCT passage) FROM irab")[0][0],
            irab_verses=len(self.irab),
            riwaya=sum(p["places"] for p in self.pairs), pairs=len(self.pairs),
            lane_lemmas=sum(e is not None for _m, e in self.lane_lemma.values()),
            rooted_lemmas=len(self.lane_lemma),
        )
        con.close()

    def valid(self, s, a):
        return (s, a) in self.verses


# ── markdown ────────────────────────────────────────────────────────────────
VERSE_REF = re.compile(r"(?<![\w:./])(\d{1,3}):(\d{1,3})(?:[-–](\d{1,3}))?(?![\w:])")


def gh_slug(text):
    """The id GitHub gives a heading, so that links to the files keep working."""
    out = []
    for ch in text.lower():
        if ch == " ":
            out.append("-")
        elif ch in "-_" or unicodedata.category(ch)[0] in "LMN":
            out.append(ch)
    return "".join(out)


def inline_text(tok):
    return "".join(c.content for c in (tok.children or [])
                   if c.type in ("text", "code_inline", "softbreak") or c.type.endswith("_inline"))


def make_markdown(data, repo_files):
    md = MarkdownIt("commonmark", {"html": True, "typographer": False})
    md.enable(["table", "strikethrough"])
    md.use(footnote_plugin)

    def headings(state):
        seen = Counter()
        for i, tok in enumerate(state.tokens):
            if tok.type != "heading_open":
                continue
            text = inline_text(state.tokens[i + 1]).strip()
            slug = gh_slug(text)
            if seen[slug]:
                slug = f"{slug}-{seen[slug]}"
            seen[gh_slug(text)] += 1
            tok.attrSet("id", slug)
            state.env.setdefault("headings", []).append((int(tok.tag[1]), text, slug))

    def link(href, children, title=None):
        o = Token("link_open", "a", 1)
        o.attrSet("href", href)
        if title:
            o.attrSet("title", title)
        return [o, *children, Token("link_close", "a", -1)]

    def text_tok(s):
        t = Token("text", "", 0)
        t.content = s
        return t

    def links(state):
        p = state.env["prefix"]
        for tok in state.tokens:
            if tok.type != "inline" or not tok.children:
                continue
            out, depth = [], 0
            for c in tok.children:
                if c.type == "link_open":
                    depth += 1
                elif c.type == "link_close":
                    depth -= 1
                if depth or c.type not in ("text", "code_inline"):
                    out.append(c)
                    continue
                if c.type == "code_inline":
                    name = c.content.strip()
                    if name in DOC_URL:
                        out.extend(link(p + DOC_URL[name], [c]))
                    elif name in repo_files:
                        out.extend(link(f"{REPO_URL}/blob/main/{repo_files[name]}", [c]))
                    else:
                        out.append(c)
                    continue
                pos, s = 0, c.content
                for m in VERSE_REF.finditer(s):
                    su, ay = int(m.group(1)), int(m.group(2))
                    if not data.valid(su, ay):
                        continue
                    if m.start() > pos:
                        out.append(text_tok(s[pos:m.start()]))
                    out.extend(link(f"{p}soera/{su}/{ay}/", [text_tok(m.group(0))]))
                    pos = m.end()
                if pos == 0:
                    out.append(c)
                elif pos < len(s):
                    out.append(text_tok(s[pos:]))
            tok.children = out

    def direction(state):
        toks = state.tokens
        for i, tok in enumerate(toks):
            if tok.type in ("td_open", "th_open", "paragraph_open") and i + 1 < len(toks):
                content = toks[i + 1].content if toks[i + 1].type == "inline" else ""
                if ARABIC_LETTER.search(content) and not LATIN_LETTER.search(content):
                    tok.attrSet("dir", "rtl")
                    tok.attrSet("lang", "ar")

    md.core.ruler.push("qa_headings", headings)
    md.core.ruler.push("qa_links", links)
    md.core.ruler.push("qa_direction", direction)

    def table_open(self, tokens, idx, options, env):
        return '<div class="table-wrap"><table>\n'

    def table_close(self, tokens, idx, options, env):
        return "</table></div>\n"

    md.add_render_rule("table_open", table_open)
    md.add_render_rule("table_close", table_close)
    return md


def toc_html(headings):
    items = []
    for level, text, slug in headings[1:]:
        if level <= 3:
            items.append(f'<li class="l{level}"><a href="#{E(slug)}">{E(text)}</a></li>')
    if not items:
        return ""
    return ('<nav class="toc" aria-label="Inhoud"><details open><summary>Inhoud</summary>'
            f'<ol>{"".join(items)}</ol></details></nav>')


# ── the page ────────────────────────────────────────────────────────────────
# The theme a reader picked (light or dark; site.js keeps it in localStorage),
# put on <html> before the stylesheet paints anything, so a page never flashes
# in the other theme first. Without a choice, or without script, the page
# follows the system. The Arabic typeface the reader picked goes on <html> the
# same way, so the Arabic never shows in Amiri Quran first. It is the one
# script inline: everything else waits for site.js.
#
# The Arabic typefaces of the menu in the header: key (data-arfont on <html>,
# and the value kept under qa-arfont), and the name the menu shows. The first
# is the default and needs no attribute; style.css has a rule for each of the
# others, which check_font_css() holds it to.
ARABIC_FONTS = [
    ("amiri-quran", "Amiri Quran"),
    ("kfgqpc-hafs", "KFGQPC Hafs"),
    ("amiri", "Amiri"),
    ("scheherazade", "Scheherazade New"),
    ("noto-naskh", "Noto Naskh Arabic"),
    ("system", "Lettertype van het systeem"),
]
_FONT_KEYS = ",".join(f'"{k}"' for k, _ in ARABIC_FONTS[1:])
THEME_SCRIPT = ('<script>try{var t=localStorage.getItem("qa-theme");'
                'if(t==="light"||t==="dark")document.documentElement.setAttribute("data-theme",t);'
                'var f=localStorage.getItem("qa-arfont");'
                f'if([{_FONT_KEYS}].indexOf(f)>=0)document.documentElement.setAttribute("data-arfont",f)}}'
                'catch(e){}</script>')
FONT_MENU = ('<label class="arfont" hidden><span class="arfont-label">Arabisch lettertype</span>'
             '<select id="font-switch" title="Arabisch lettertype">'
             + "".join(f'<option value="{k}">{E(label)}</option>' for k, label in ARABIC_FONTS)
             + '</select></label>')


def check_font_css():
    """Every typeface in the menu has its rule in style.css, and no rule is
    left over for one the menu no longer offers."""
    css = (HERE / "static" / "style.css").read_text(encoding="utf-8")
    ruled = set(re.findall(r':root\[data-arfont="([\w-]+)"\]', css))
    offered = {k for k, _ in ARABIC_FONTS[1:]}
    if ruled != offered:
        sys.exit("style.css: de regels voor de Arabische lettertypes passen niet bij het menu "
                 f"(menu zonder regel: {sorted(offered - ruled)}, regel zonder menu: {sorted(ruled - offered)})")


def check_theme_css():
    """style.css carries the dark colours twice, for a reader who picked dark
    and for a system that asks for it, and the two must stay the same."""
    css = (HERE / "static" / "style.css").read_text(encoding="utf-8")
    picked = re.search(r'@media screen \{\s*:root\[data-theme="dark"\] \{(.*?)\}', css, re.S)
    system = re.search(r'@media screen and \(prefers-color-scheme: dark\) \{\s*'
                       r':root:not\(\[data-theme="light"\]\) \{(.*?)\}', css, re.S)
    colours = [dict(re.findall(r"(--[\w-]+):\s*([^;]+);", m.group(1))) if m else {}
               for m in (picked, system)]
    if not colours[0] or colours[0] != colours[1]:
        sys.exit("style.css: de donkere kleuren voor wie donker kiest en voor een donker "
                 "systeem zijn niet meer gelijk")


class Site:
    def __init__(self, out, data, build_info):
        self.out = out
        self.data = data
        self.build_info = build_info
        self.pages = 0

    def write(self, path, title, body, *, active=None, description="", wide=False,
              lang="nl", head_extra=""):
        """path is the page's directory relative to the site root: '' or 'soera/2/'."""
        depth = path.count("/")
        p = "../" * depth
        nav = "".join(
            f'<a href="{p}{href}"{" aria-current=page" if key == active else ""}>{label}</a>'
            for href, label, key in NAV)
        full_title = f"{title} · Quran-analyse" if path else "Quran-analyse"
        lane = (" · woordenboek: Lane's Lexicon (Perseus, CC BY-SA 3.0 US; Lane's\nLexicon-project, "
                "GPL v3)" if self.data.has_lane else "")
        desc = f'<meta name="description" content="{E(description)}">' if description else ""
        doc = f"""<!doctype html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{E(full_title)}</title>
{desc}
{THEME_SCRIPT}
<link rel="stylesheet" href="{p}static/style.css">
<link rel="icon" href="{p}static/icon.svg" type="image/svg+xml">
<script defer src="{p}static/site.js"></script>
{head_extra}
</head>
<body data-root="{p}">
<a class="skip" href="#main">Naar de inhoud</a>
<header class="top"><div class="top-in">
<a class="brand" href="{p or './'}">Quran-analyse</a>
<nav class="nav" aria-label="Hoofdmenu">{nav}</nav>
<div class="prefs">{FONT_MENU}<div class="theme" id="theme-switch" role="group" aria-label="Thema" hidden></div></div>
</div></header>
<main id="main" class="{'wide' if wide else 'main'}">
{body}
</main>
<footer class="foot"><div class="foot-in">
<p>Tekst en morfologie: <a href="{CORPUS_URL}">Quranic Arabic Corpus</a> (Kais Dukes, GPL) ·
syntaxis: Extended Quranic Treebank (MIT) · wujuh en iʿrāb: <a href="https://openiti.org">OpenITI</a> ·
riwaayaat: King Fahd Complex{lane}. Herkomst en licenties: <a href="{p}over/bronnen/">bronnen</a>.</p>
<p>Gebouwd uit <a href="{REPO_URL}">de repository</a>{self.build_info}. Alle getallen zijn bij het bouwen uit <code>quran.db</code> geteld.</p>
</div></footer>
</body>
</html>
"""
        target = self.out / path / "index.html"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(doc, encoding="utf-8")
        self.pages += 1
        return p


def crumbs(p, *items):
    parts = [f'<a href="{p}{href}">{E(label)}</a>' if href is not None else E(label)
             for label, href in items]
    return f'<nav class="crumbs" aria-label="Kruimelpad">{" › ".join(parts)}</nav>'


def cards(p, items):
    out = []
    for href, title, text in items:
        out.append(f'<a class="card" href="{p}{href}"><h3>{E(title)}</h3><p>{E(text)}</p></a>')
    return f'<div class="cards">{"".join(out)}</div>'


def stat(n, label):
    return f'<div class="stat"><b>{nl(n)}</b><span>{E(label)}</span></div>'


def badge(text, cls=""):
    return f'<span class="badge {cls}">{E(text)}</span>'


def verse_link(p, s, a, text=None, cls=""):
    c = f' class="{cls}"' if cls else ""
    return f'<a{c} href="{p}soera/{s}/{a}/">{E(text or ref(s, a))}</a>'


def root_link(p, data, root_ar, text=None):
    r = data.roots.get(root_ar)
    if not r:
        return ar(hamza_root(root_ar)) if root_ar else ""
    return (f'<a class="root" href="{p}wortel/{root_slug(r["root"])}/" lang="ar" dir="rtl">'
            f'{E(text or spaced(hamza_root(root_ar)))}</a>')


# ── Lane's Lexicon ──────────────────────────────────────────────────────────
# How link_lane_lemmas.py found a lemma's entry, said the way a reader asks it.
LANE_MATCH = {
    "headword": "het kopwoord is het lemma", "vowels": "het kopwoord, op een klinkerteken na",
    "spelling": "het kopwoord, op de spelling na", "inflection": "het kopwoord, op de verbuiging na",
    "listed": "in de ingang genoemd", "derived_form": "de ingang van het werkwoord waarvan het komt",
    "text": "in de tekst van de ingang gevonden", "verb_form": "de ingang van zijn werkwoordsvorm",
    "verb_first": "de eerste ingang, die van het werkwoord", "review": "met de hand gekozen",
}
# Lane's text, from parse_lane.py: a major division of the senses is marked
# -A2-, a minor one -b2-; an arrow before a word says it has an entry of its
# own. An Arabic phrase is kept in one piece, arrows inside it included, and
# isolated, so that English around it cannot reorder its words.
LANE_AR = "[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]"
LANE_AR_RUN = re.compile("↓?%s+(?: +↓?%s+)*" % (LANE_AR, LANE_AR))
LANE_POINTER = re.compile(r"See (%s+)" % LANE_AR)


def lane_spans(text):
    out, last = [], 0
    for m in LANE_AR_RUN.finditer(text):
        out.append(E(text[last:m.start()]))
        out.append(f'<bdi lang="ar">{E(m.group())}</bdi>')
        last = m.end()
    out.append(E(text[last:]))
    return "".join(out)


def lane_text(text):
    """Lane's text as HTML: a paragraph per major division, a line per minor one."""
    paras = []
    for para in re.split(r"\s*-A\d+-\s*", text):
        lines = [lane_spans(x) for x in re.split(r"\s*-b\d+-\s*", para) if x.strip()]
        if lines:
            paras.append("<p>" + "<br><span class='lane-b'>—</span> ".join(lines) + "</p>")
    return "".join(paras)


def lane_form(itype):
    """Lane numbers the verb forms 1 to 15; Q. and R. Q. are his own labels for
    the quadriliteral forms."""
    if not itype:
        return ""
    if itype.isdigit():
        return "vorm " + ROMAN[int(itype) - 1]
    return "letter" if itype == "alphabetical letter" else itype


def lane_pages(row):
    a, b = row["page"], row["page_end"]
    return f"p. {a}" if not b or b == a else f"p. {a}–{b}"


def lane_link(p, data, x, on_root_page=False):
    """The cell that leads from a stem to the entry Lane gives its lemma, on
    the page of its root."""
    match, entry = data.lane_lemma.get(x["lemma"], (None, None))
    if match is None:
        return ""
    if match == "no_article":
        return "<span class='muted' title='Lane heeft geen artikel over deze wortel'>—</span>"
    href = "" if on_root_page else f'{p}wortel/{root_slug(data.roots[x["root_ar"]]["root"])}/'
    if entry is None:
        return (f'<a class="muted" href="{href}#lane" '
                f'title="geen eigen ingang gevonden; naar Lane\'s artikel over de wortel">—</a>')
    e = data.lane_entry[entry]
    return (f'<a href="{href}#lane-{e["nodeid"]}" lang="ar" dir="rtl" '
            f'title="Lane, {lane_pages(e)} · {LANE_MATCH.get(match, match)}">{E(e["headword"])}</a>')


# ── documents ───────────────────────────────────────────────────────────────
def build_docs(site, md):
    search = []
    for src, url, section, short, _text in DOCS:
        text = (ROOT / src).read_text(encoding="utf-8")
        p = "../" * url.count("/")
        env = {"prefix": p}
        body = md.render(text, env)
        heads = env.get("headings", [])
        title = heads[0][1] if heads else short
        section_label = {"boeken": "Boeken", "analyse": "Analyse", "over": "Over"}[section]
        lang = "en" if src in ("README.md", "SOURCES.md") else "nl"
        source = f'<a href="{REPO_URL}/blob/main/{src}">{E(src)}</a>'
        page = f"""{crumbs(p, (section_label, section + '/'), (short, None))}
<div class="doc">
{toc_html(heads)}
<article class="prose" lang="{lang}">
{body}
<p class="src">Bron: {source}. Deze pagina wordt bij elke build opnieuw uit dat bestand gemaakt.</p>
</article>
</div>"""
        site.write(url, title, page, active=section, wide=True, lang=lang,
                   description=_text)
        for level, htext, slug in heads:
            if level <= 3:
                search.append({"t": htext, "d": short, "u": f"{url}#{slug}"})
    return search


def build_sections(site, data):
    p = "../"
    boeken = [(url, short, text) for _src, url, sec, short, text in DOCS if sec == "boeken"]
    films = film_list()
    body = (crumbs(p, ("Boeken", None)) + "<h1>Boeken</h1>"
            "<p class='lead'>Twee leerboeken over het Arabisch van de Koran, in het Nederlands, "
            "met hun voorbeelden en tellingen uit deze database, en een achtergrondstuk.</p>"
            + cards(p, boeken
                    + [("film/", "Film: " + f[1], "De film bij het boek, in de browser.")
                       for f in films[:1]]))
    site.write("boeken/", "Boeken", body, active="boeken")

    analyse = [(url, short, text) for _src, url, sec, short, text in DOCS if sec == "analyse"]
    analyse += [
        ("analyse/wujuh/", "Wujuh: één woord, meer betekenissen",
         "De vier klassieke werken naast elkaar: per werk, per wortel, en waar ze het eens zijn."),
        ("analyse/riwayat/", "Riwaayaat: acht overleveringen",
         "De acht riwaayaat en hun achtentwintig paren, met wat er per paar verschilt."),
    ]
    body = (crumbs(p, ("Analyse", None)) + "<h1>Analyse</h1>"
            "<p class='lead'>Wat de data zegt, en hoe zeker dat is.</p>" + cards(p, analyse))
    site.write("analyse/", "Analyse", body, active="analyse")

    over = [(url, short, text) for _src, url, sec, short, text in DOCS if sec == "over"]
    body = (crumbs(p, ("Over", None)) + "<h1>Over deze site</h1>"
            "<p class='lead'>Deze site is een weergave van één repository: een SQLite-database "
            "die de Koran morfologisch, grammaticaal en semantisch doorzoekbaar maakt, en de "
            "documenten die erover geschreven zijn.</p>"
            + cards(p, over)
            + f"""<h2>Hoe de site gemaakt wordt</h2>
<p><code>site/build_site.py</code> leest <code>quran.db</code> en de documenten en schrijft
statische pagina's. Er draait geen server en er is geen database online: wat je ziet is bij het
bouwen uitgerekend. Opnieuw bouwen:</p>
<pre><code>pip install -r site/requirements.txt
python3 site/build_site.py --serve</code></pre>
<p>De broncode staat op <a href="{REPO_URL}">GitHub</a>.</p>""")
    site.write("over/", "Over", body, active="over")


# ── home ────────────────────────────────────────────────────────────────────
def build_home(site, data):
    c = data.counts
    p = ""
    lane_lead, lane_root, lane_caveat = "", "", ""
    if data.has_lane:
        lane_lead = "wat Lane's Lexicon over het woord schrijft, "
        lane_root = " en Lane's artikel"
        lane_caveat = (
            f"<li>Lane's Lexicon is een woordenboek uit de negentiende eeuw, geen uitleg van de "
            f"Koran. Welke ingang bij welk woord hoort is met regels bepaald, en waar die twijfelden "
            f"met de hand: van de {nl(c['rooted_lemmas'])} lemma's met een wortel hebben er "
            f"{nl(c['lane_lemmas'])} een eigen ingang gekregen.</li>")
    body = f"""<section class="hero">
<h1>Quran-analyse</h1>
<p class="lead">De Koran morfologisch, grammaticaal en semantisch doorzoekbaar vanuit één
plek: elk woord met zijn wortel, lemma en grammatica, de zinsbouw volgens de treebank,
de betekenissen die vier klassieke wujuh-werken een woord geven, {lane_lead}de iʿrāb van
an-Naḥḥās, en acht riwaayaat naast elkaar.</p>
<form class="hero-search" action="zoeken/" role="search">
<input name="q" type="search" placeholder="Zoek een vers (2:255), wortel (كتب), woord of Engels gloss" aria-label="Zoeken">
<button>Zoeken</button>
</form>
</section>
<section class="stats">
{stat(c['surahs'], "soera's")}{stat(c['verses'], 'verzen')}{stat(c['words'], 'geschreven woorden')}
{stat(c['segments'], 'segmenten (kalimāt)')}{stat(c['roots'], 'wortels')}{stat(c['lemmas'], "lemma's")}
{stat(c['wujuh'], 'wujuh-citaten')}{stat(c['syntax'], 'treebank-tokens')}{stat(c['riwaya'], 'riwaya-verschillen')}
</section>
<h2>Waar je begint</h2>
{cards(p, [
    ("soera/", "De Koran lezen", "Per soera de tekst met woord-voor-woord-glossen; per vers elke laag van de database."),
    ("wortel/", "Wortels", f"Alle {nl(c['roots'])} wortels: hun lemma's, waar ze staan, en wat de klassieke werken erover zeggen{lane_root}."),
    ("boeken/sarf/", "Ṣarf — de vormleer", "Het leerboek over de vorm van het woord, met de Koran als voorbeeldenboek."),
    ("boeken/nahw/", "Naḥw — de zinsleer", "Het leerboek over de zin, gebouwd op de treebank."),
    ("analyse/bevindingen/", "Bevindingen", "Wat de data bleek te zeggen, en met welke analyse elk cijfer te reproduceren is."),
    ("analyse/riwayat/", "Riwaayaat", f"Acht overleveringen, {c['pairs']} paren, {nl(c['riwaya'])} plaatsen waar twee teksten verschillen."),
    ("analyse/wujuh/", "Wujuh", f"{nl(c['senses'])} betekenissen uit vier werken, samengebracht tot {nl(c['canonical'])} gedeelde betekenissen."),
    ("film/", "Film", "Vijf stille minuten ṣarf, met elk getal uit de database."),
])}
<h2>Wat je moet weten voor je iets citeert</h2>
<ul class="caveats">
<li>De Engelse glossen zijn woord-voor-woord-hulp, geen vertaling van de Koran.</li>
<li>Van de wujuh-citaten zijn er {nl(c['wujuh_high'])} van {nl(c['wujuh'])} attestaties; de rest is waarschijnlijk of een kandidatenlijst. Elke rij draagt zijn zekerheid.</li>
<li>De treebank en an-Naḥḥās zijn analyses, geen feiten: een andere grammaticus leest sommige verzen anders.</li>
<li>Alleen het paar Hafs–Warsh is woord voor woord nagelezen; de andere riwaya-paren dragen alleen het oordeel van de regels.</li>
{lane_caveat}</ul>
<p>Meer hierover in <a href="over/database/#known-limitations">de bekende beperkingen</a> en <a href="over/bronnen/">de bronnen</a>.</p>"""
    site.write("", "Quran-analyse", body, active=None,
               description="De Koran morfologisch, grammaticaal en semantisch doorzoekbaar.")


# ── suras and verses ────────────────────────────────────────────────────────
def surah_title(r):
    return f"{r['number']}. {r['name_en']}"


def revelation(r):
    return "Mekkaans" if r["revelation_type"] == "meccan" else "Medinensisch"


def build_surah_index(site, data):
    p = "../"
    rows = []
    for n, r in data.surahs.items():
        ayahs = data.ayahs[n]
        words = sum(data.verses[(n, a)]["word_count"] for a in ayahs)
        juz = sorted({data.verses[(n, a)]["juz"] for a in ayahs})
        juz_txt = str(juz[0]) if len(juz) == 1 else f"{juz[0]}–{juz[-1]}"
        rows.append(f"<tr><td class='num'>{n}</td><td><a href='{n}/'>{E(r['name_en'])}</a></td>"
                    f"<td class='ar-cell' lang='ar' dir='rtl'><a href='{n}/'>{E(r['name_ar'])}</a></td>"
                    f"<td>{revelation(r)}</td><td class='num'>{r['revelation_order']}</td>"
                    f"<td class='num'>{len(ayahs)}</td><td class='num'>{nl(words)}</td>"
                    f"<td class='num'>{juz_txt}</td></tr>")
    body = f"""{crumbs(p, ("Koran", None))}
<h1>De soera's</h1>
<p class="lead">Elke soera met haar tekst en woord-voor-woord-glossen; elk vers met
zijn morfologie, zinsbouw, wujuh, riwaya-verschillen en iʿrāb.</p>
<p><input class="filter" type="search" data-filter="#surahs" placeholder="Filter op naam of nummer" aria-label="Filter"></p>
<div class="table-wrap"><table id="surahs" class="data">
<thead><tr><th>Nr</th><th>Naam</th><th class='ar-h'>Arabisch</th><th>Openbaring</th><th>Volgorde</th><th>Verzen</th><th>Woorden</th><th>Djoez</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table></div>"""
    site.write("soera/", "Soera's", body, active="soera",
               description="De 114 soera's van de Koran, met tekst en woord-voor-woord-glossen.")


def citation_key(r):
    return (r["work"], r["headword"], r["sense_nr"], r["quote"])


def word_here(r):
    """Whether the word a wujuh row is about can stand in the row's verse.
    'root_absent' says no word of the verse has the entry's root. The
    citation lands there all the same: the quote runs on into another verse
    (فبشر عباد الذين يستمعون القول: 39:17-18, al-qawl in 39:18), the author
    quotes the verse for what surrounds the word, the corpus gives the word
    another root than the work does (تصدى: صدي, not صدد), or the sense was
    parsed under the wrong entry. Rows without a trusted root (particles)
    cannot be checked and stay."""
    return r["word_status"] != "root_absent"


def word_verses(data, r):
    """For a row whose verse lacks the word: the verses of the same quote
    that hold it, when the quote runs across a verse boundary. For any other
    status the other verses are alternatives, not the rest of the quote."""
    if r["match_status"] not in ("cross_verse", "composite"):
        return []
    return sorted({(x["surah"], x["ayah"]) for x in data.wujuh_citation[citation_key(r)]
                   if word_here(x)})


def verse_badges(data, key):
    out = []
    w = [r for r in data.wujuh.get(key, []) if r["confidence"] != "low" and word_here(r)]
    if w:
        out.append(badge(f"wujuh {len(w)}", "b-wujuh"))
    farsh = sum(r["kind"] == "farsh" for r in data.riwaya_hafs.get(key, []))
    if farsh:
        out.append(badge(f"farsh {farsh}", "b-farsh"))
    if key in data.irab:
        out.append(badge("iʿrāb", "b-irab"))
    return "".join(out)


def build_surah(site, data, n):
    r = data.surahs[n]
    path = f"soera/{n}/"
    p = "../../"
    ayahs = data.ayahs[n]
    juz = sorted({data.verses[(n, a)]["juz"] for a in ayahs})
    verses = []
    for a in ayahs:
        key = (n, a)
        v = data.verses[key]
        wbw = "".join(
            f'<a class="w" href="{a}/#w{w}"><span class="w-ar" lang="ar" dir="rtl">{E(form)}</span>'
            f'<span class="w-gl">{E(data.gloss.get((n, a, w), ""))}</span></a>'
            for w, form, _segs in data.words[key])
        verses.append(
            f'<article class="verse" id="v{a}"><div class="vhead">'
            f'{verse_link(p, n, a, cls="vref")}{verse_badges(data, key)}</div>'
            f'<p class="ayah" lang="ar" dir="rtl">{E(v["text_ar"])} '
            f'<span class="vend">﴿{str(a).translate(AR_DIGITS)}﴾</span></p>'
            f'<div class="wbw" dir="rtl">{wbw}</div></article>')
    prev_l = (f'<a href="../{n - 1}/">← {E(surah_title(data.surahs[n - 1]))}</a>'
              if n > 1 else "<span></span>")
    next_l = (f'<a href="../{n + 1}/">{E(surah_title(data.surahs[n + 1]))} →</a>'
              if n < 114 else "<span></span>")
    juz_txt = f"djoez {juz[0]}" if len(juz) == 1 else f"djoez {juz[0]}–{juz[-1]}"
    body = f"""{crumbs(p, ("Koran", "soera/"), (surah_title(r), None))}
<header class="surah-head">
<h1>{E(surah_title(r))} <span class="ar title-ar" lang="ar" dir="rtl">{E(r['name_ar'])}</span></h1>
<p class="meta">{revelation(r)} · openbaringsvolgorde {r['revelation_order']} · {len(ayahs)} verzen · {juz_txt}</p>
<label class="toggle"><input type="checkbox" id="wbw-toggle" checked> woord voor woord</label>
</header>
{''.join(verses)}
<nav class="pager">{prev_l}{next_l}</nav>"""
    site.write(path, surah_title(r), body, active="soera", wide=False,
               description=f"Soera {n}, {r['name_en']}: tekst en woord-voor-woord-glossen.")


def rel_html(row):
    """A treebank relation: its Arabic name, then the English label. "root"
    and "NonRel" have no Arabic name; the treebank repeats the English one."""
    en, ar_ = row["rel_label"] or "", row["rel_label_ar"] or ""
    out = f'<span class="muted">{E(en)}</span>'
    return f"{ar(ar_)} {out}" if ar_ and ar_ != en else out


SPECIAL = {"<in~": "إنّ en zusters", "kaAn": "كان en zusters", "kaAd": "كاد en zusters"}


def features(r):
    out = []
    if r["aspect"]:
        out.append(ASPECT.get(r["aspect"], r["aspect"]))
    if r["pos"] == "V" or r["verb_form"]:
        out.append("vorm " + (r["verb_form"] or "I"))
    if r["voice"] == "PASS":
        out.append("majhūl")
    if r["derivation"] == "PCPL":
        out.append("ism al-mafʿūl" if r["voice"] == "PASS" else "deelwoord")
    elif r["derivation"] == "VN":
        out.append("maṣdar")
    pgn = (r["person"] or "") + (r["gender"] or "") + (r["number"] or "")
    if pgn:
        out.append(pgn)
    if r["case"]:
        out.append(CASE.get(r["case"], r["case"]))
    if r["mood"]:
        out.append(MOOD.get(r["mood"], r["mood"]))
    if r["state"] == "INDEF":
        out.append("onbepaald")
    if r["special"]:
        out.append(SPECIAL.get(r["special"], r["special"]))
    return " · ".join(out)


def head_of(data, p, s, a, syn):
    h = data.syn_by_tid.get(syn["head_tid"]) if syn else None
    if h is None:
        return ""
    form = ar(repair_markers(h["token_ar"] or ""))
    if h["is_implicit"]:
        return f"{form} <span class='muted'>(verondersteld)</span>"
    if (h["surah"], h["ayah"]) == (s, a):
        return f'<a href="#w{h["word"]}">{form}</a>'
    return f'{form} {verse_link(p, h["surah"], h["ayah"], cls="muted")}'


def build_verse(site, data, s, a):
    key = (s, a)
    v = data.verses[key]
    sr = data.surahs[s]
    path = f"soera/{s}/{a}/"
    p = "../../../"
    ayahs = data.ayahs[s]
    i = ayahs.index(a)

    # word for word, each word coloured by segment type
    words = []
    for w, form, segs in data.words[key]:
        parts = "".join(
            f'<span class="seg-{x["segment_type"].lower()}">{E(repair_markers(x["form_ar"]))}</span>'
            for x in segs)
        stem = next((x for x in segs if x["segment_type"] == "STEM"), segs[0])
        root = root_link(p, data, stem["root_ar"]) if stem["root_ar"] else ""
        words.append(
            f'<div class="w" id="w{w}"><span class="w-ar" lang="ar" dir="rtl">{parts}</span>'
            f'<span class="w-gl">{E(data.gloss.get((s, a, w), ""))}</span>'
            f'<span class="w-root">{root}</span></div>')

    # the morphology table, one row per segment
    rows = []
    for w, form, segs in data.words[key]:
        for x in segs:
            syn = data.syn_by_corpus.get(x["id"])
            rel = ""
            if syn and syn["rel_label"] and syn["rel_label"] != "NonRel":
                rel = rel_html(syn)
            lemma = lemma_link(p, data, x) if x["lemma"] else ""
            root = root_link(p, data, x["root_ar"]) if x["root_ar"] else ""
            role = E(KALIMA.get(x["kalima_type"], x["kalima_type"] or ""))
            if x["wazifa"]:
                name = E(x["wazifa"])
                # a waw from waw_review.tsv: the tag beside it says otherwise
                if x["wazifa"] != WAZIFA[x["tag"]]:
                    name = (f"<abbr title='nagelezen in vier iʿrāb-boeken; volgens het corpus "
                            f"{E(WAZIFA[x['tag']])}'>{name}</abbr>")
                role += f" · {name}"
            lane = (f"<td class='ar-cell'>{lane_link(p, data, x) if x['root_ar'] else ''}</td>"
                    if data.has_lane else "")
            rows.append(
                f"<tr><td class='num'>{w}.{x['segment']}</td>"
                f"<td class='ar-cell' lang='ar' dir='rtl'>{E(repair_markers(x['form_ar']))}</td>"
                f"<td><abbr title='{E(TAGS.get(x['tag'], x['tag']))}'>{E(x['tag'])}</abbr>"
                f" <span class='muted'>{SEGTYPE.get(x['segment_type'], '')}</span></td>"
                f"<td>{role}</td><td class='ar-cell'>{lemma}</td><td class='ar-cell'>{root}</td>"
                f"{lane}<td>{E(features(x))}</td><td>{rel}</td>"
                f"<td>{head_of(data, p, s, a, syn) if rel else ''}</td></tr>")
    implicit = data.implicit.get(key, [])
    imp_html = ""
    if implicit:
        items = "".join(
            f"<li>{ar(repair_markers(r['token_ar'] or ''))} <span class='muted'>{E(r['pos'] or '')}</span> — "
            f"{rel_html(r)}"
            f"{(' → ' + head_of(data, p, s, a, r)) if r['head_tid'] else ''}</li>"
            for r in implicit)
        imp_html = (f"<h3>Verondersteld, niet geschreven</h3><p class='muted'>Elementen die de "
                    f"treebank in de tekst leest maar die er niet staan, zoals de verborgen "
                    f"ḍamīr (mustatir).</p><ul class='implicit'>{items}</ul>")

    # wujuh: the table holds the rows whose word can stand in this verse; a
    # citation that lands here without the entry's root is named below it,
    # and a candidate verse without the root is no candidate at all
    wj = sorted(data.wujuh.get(key, []),
                key=lambda r: (WORK_ORDER[r["work"]], r["headword"], r["sense_nr"] or 0))
    wj_away = [r for r in wj if not word_here(r) and r["confidence"] != "low"]
    wj = [r for r in wj if word_here(r)]
    wj_html = ""
    if wj or wj_away:
        trs = []
        for r in wj:
            label, cls = CONFIDENCE[r["confidence"]]
            extra = (f" <span class='muted'>({r['candidate_count']} verzen)</span>"
                     if r["confidence"] == "low" and r["candidate_count"] else "")
            head = root_link(p, data, r["root_ar"], r["headword"]) if r["root_ar"] else ar(r["headword"])
            trs.append(
                f"<tr class='c-{cls}'><td>{E(WORK_NAME[r['work']])}</td><td class='ar-cell'>{head}</td>"
                f"<td class='num'>{r['sense_nr']}</td><td class='ar-cell'>{ar(r['gloss'] or '')}</td>"
                f"<td class='ar-cell'>{ar(r['form_ar'] or '')}</td>"
                f"<td>{badge(label, cls)}{extra}</td></tr>")
        table = (f"""<p class="muted">Welke betekenis de klassieke werken het woord in dit vers geven. Een kandidaat is
een vers uit een lijst van mogelijke verzen; alleen een attestatie is het vers dat de auteur bedoelde.</p>
<div class="table-wrap"><table class="data"><thead><tr><th>Werk</th><th class='ar-h'>Lemma</th><th>Nr</th><th class='ar-h'>Betekenis</th><th class='ar-h'>Woord</th><th>Zekerheid</th></tr></thead>
<tbody>{''.join(trs)}</tbody></table></div>""" if trs else "")
        away = ""
        if wj_away:
            items = []
            for r in wj_away:
                head = root_link(p, data, r["root_ar"], r["headword"])
                there = word_verses(data, r)
                where = (f" — het citaat loopt door in "
                         f"{', '.join(verse_link(p, s2, a2) for s2, a2 in there)}, waar het woord staat"
                         if there else "")
                items.append(f"<li>{E(WORK_NAME[r['work']])}: {head} <span class='muted'>#{r['sense_nr']}</span> "
                             f"{ar(r['gloss'] or '')}{where}</li>")
            away = (f"<h3>Geciteerd, maar zonder de wortel</h3><p class='muted'>Deze citaten vallen op dit vers, "
                    f"maar geen woord erin heeft volgens het corpus de wortel van hun lemma. Het citaat loopt dan "
                    f"door in een ander vers, het werk haalt het vers aan om wat eromheen staat, het corpus geeft "
                    f"het woord een andere wortel dan het werk, of de betekenis is bij het verkeerde lemma "
                    f"ingelezen.</p><ul class='wujuh-away'>{''.join(dict.fromkeys(items))}</ul>")
        wj_html = f"""<section><h2 id="wujuh">Wujuh</h2>
{table}{away}</section>"""

    # riwayat
    rw = data.riwaya_hafs.get(key, [])
    rw_html = ""
    if rw:
        rw = sorted(rw, key=lambda r: (RIWAYA_ORDER.index(r["riwaya_b"]), r["id"]))
        trs = "".join(
            f"<tr class='k-{r['kind']}'><td class='ar-cell' lang='ar' dir='rtl'>{E(r['form_a'] or '—')}</td>"
            f"<td>{E(data.riwayat[r['riwaya_b']]['riwaya_en'])}</td>"
            f"<td class='ar-cell' lang='ar' dir='rtl'>{E(r['form_b'] or '—')}</td>"
            f"<td>{badge(KIND.get(r['kind'], r['kind']), 'k-' + r['kind'])}</td>"
            f"<td class='muted'>{E(r['class'])}</td></tr>" for r in rw)
        rw_html = f"""<section><h2 id="riwayat">Riwaayaat</h2>
<p class="muted">Waar de zeven andere riwaayaat dit vers anders schrijven of lezen dan Hafs. Farsh is
een verschil in het woord zelf; uṣūl is een leesregel die overal geldt; notatie is dezelfde
recitatie met andere tekens. Alleen Hafs–Warsh is ook met de hand nagelezen.</p>
<div class="table-wrap"><table class="data"><thead><tr><th class='ar-h'>Hafs</th><th>Riwaya</th><th class='ar-h'>Daar</th><th>Soort</th><th>Regel</th></tr></thead>
<tbody>{trs}</tbody></table></div></section>"""

    # i'rab
    ir = data.irab.get(key, [])
    ir_html = ""
    if ir:
        parts = []
        for r in ir:
            note = ("<p class='muted'>Deze passage behandelt meer verzen tegelijk.</p>"
                    if r["is_range"] else "")
            paras = "".join(f"<p>{E(line)}</p>" for line in r["passage"].split("\n") if line.strip())
            parts.append(f"{note}<div class='irab' lang='ar' dir='rtl'>{paras}</div>")
        ir_html = f"""<section><h2 id="irab">Iʿrāb van an-Naḥḥās</h2>
<details><summary>Lees zijn bespreking van dit vers (st. 338 AH)</summary>{''.join(parts)}</details></section>"""

    prev_l = (verse_link(p, s, ayahs[i - 1], f"← {ref(s, ayahs[i - 1])}") if i > 0
              else (verse_link(p, s - 1, data.ayahs[s - 1][-1], f"← {ref(s - 1, data.ayahs[s - 1][-1])}")
                    if s > 1 else "<span></span>"))
    next_l = (verse_link(p, s, ayahs[i + 1], f"{ref(s, ayahs[i + 1])} →") if i + 1 < len(ayahs)
              else (verse_link(p, s + 1, 1, f"{ref(s + 1, 1)} →") if s < 114 else "<span></span>"))
    lane_th, lane_note = "", ""
    if data.has_lane:
        lane_th = "<th class='ar-h'>Lane</th>"
        lane_note = ("<p class='legend muted'>Lane: de ingang die Lane's Lexicon aan het lemma "
                     "wijdt, met regels gevonden; een klik opent hem op de pagina van de wortel. "
                     "Een streep: daar is geen eigen ingang voor het lemma gevonden, en de streep "
                     "leidt naar Lane's hele artikel; of Lane heeft geen artikel over de wortel.</p>")
    body = f"""{crumbs(p, ("Koran", "soera/"), (surah_title(sr), f"soera/{s}/"), (f"vers {a}", None))}
<header class="verse-head">
<h1>{ref(s, a)} <span class="muted">{E(sr['name_en'])}</span></h1>
<p class="meta">djoez {v['juz']} · ḥizb {v['hizb']} · {v['word_count']} woorden</p>
</header>
<p class="ayah big" lang="ar" dir="rtl">{E(v['text_ar'])} <span class="vend">﴿{str(a).translate(AR_DIGITS)}﴾</span></p>
<section><h2 id="woorden">Woord voor woord</h2>
<p class="legend muted"><span class="seg-prefix">voorvoegsel</span> · <span class="seg-stem">stam</span> · <span class="seg-suffix">achtervoegsel</span>; de glossen zijn hulp, geen vertaling.</p>
<div class="wbw big" dir="rtl">{''.join(words)}</div></section>
<section><h2 id="morfologie">Morfologie en zinsbouw</h2>
<div class="table-wrap"><table class="data morph"><thead><tr><th>#</th><th class='ar-h'>Segment</th><th>Tag</th><th>Kalima</th><th class='ar-h'>Lemma</th><th class='ar-h'>Wortel</th>{lane_th}<th>Kenmerken</th><th>Relatie (treebank)</th><th>Hangt aan</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table></div>
{lane_note}{imp_html}</section>
{wj_html}{rw_html}{ir_html}
<nav class="pager">{prev_l}{next_l}</nav>"""
    site.write(path, f"{ref(s, a)} {sr['name_en']}", body, active="soera", wide=True,
               description=f"Koran {ref(s, a)}: woord voor woord, morfologie, zinsbouw, wujuh, riwaayaat en iʿrāb.")


# ── roots ───────────────────────────────────────────────────────────────────
def build_root_index(site, data):
    p = "../"
    wujuh_works = defaultdict(set)
    for r in data.wujuh_rows:
        if r["root_ar"]:
            wujuh_works[r["root_ar"]].add(r["work"])
    lemma_counts = defaultdict(Counter)
    for root_ar, occ in data.root_occ.items():
        for x in occ:
            if x["lemma_ar"]:
                lemma_counts[root_ar][x["lemma_ar"]] += 1
    rows = []
    for root_ar, r in sorted(data.roots.items(), key=lambda kv: (-kv[1]["n"], kv[0])):
        top = lemma_counts[root_ar].most_common(1)
        top_html = ""
        if top:
            lem = top[0][0]
            top_html = f"{ar(lem)} <span class='muted'>{E(data.lemma_gloss.get(lem, ''))}</span>"
        nw = len(wujuh_works.get(root_ar, ()))
        rows.append(
            f"<tr><td class='ar-cell big-ar'>{root_link(p, data, root_ar)}</td>"
            f"<td class='muted'>{root_slug(r['root'])}</td><td class='num'>{nl(r['n'])}</td>"
            f"<td class='num'>{r['lemmas']}</td><td class='mix-cell'>{top_html}</td>"
            f"<td class='num'>{nw or ''}</td></tr>")
    body = f"""{crumbs(p, ("Wortels", None))}
<h1>Wortels</h1>
<p class="lead">Alle {nl(len(data.roots))} wortels van de Koran, van vaak naar zelden. Een wortel is
een reeks van meestal drie medeklinkers die een betekenisveld draagt; de lemma's zijn de
woorden die eruit gevormd worden.</p>
<p><input class="filter" type="search" data-filter="#roots" placeholder="Filter: كتب, k-t-b, book" aria-label="Filter"></p>
<div class="table-wrap"><table id="roots" class="data">
<thead><tr><th class='ar-h'>Wortel</th><th>Adres</th><th>Voorkomens</th><th>Lemma's</th><th>Meest voorkomend lemma</th><th>Wujuh-werken</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table></div>"""
    site.write("wortel/", "Wortels", body, active="wortel",
               description=f"Alle {nl(len(data.roots))} wortels van de Koran met lemma's en voorkomens.")


def build_root(site, data, root_ar):
    r = data.roots[root_ar]
    slug = root_slug(r["root"])
    path = f"wortel/{slug}/"
    p = "../../"
    occ = data.root_occ[root_ar]
    by_lemma = defaultdict(list)
    for x in occ:
        by_lemma[x["lemma_ar"] or "—"].append(x)
    lemma_rows, occ_html = [], []
    for lem, xs in sorted(by_lemma.items(), key=lambda kv: -len(kv[1])):
        tags = Counter(x["tag"] for x in xs).most_common()
        forms = sorted({x["verb_form"] or "I" for x in xs if x["pos"] == "V" or x["verb_form"]},
                       key=lambda f: ROMAN.index(f) if f in ROMAN else len(ROMAN))
        tag_txt = ", ".join(f"<abbr title='{E(TAGS.get(t, t))}'>{E(t)}</abbr>" for t, _n in tags)
        lane_td = (f"<td class='ar-cell'>{lane_link(p, data, xs[0], on_root_page=True)}</td>"
                   if data.has_lane else "")
        lemma_rows.append(
            f"<tr><td class='ar-cell big-ar'>{lemma_link(p, data, xs[0]) if xs[0]['lemma'] else ar(lem)}</td><td>{tag_txt}</td>"
            f"<td>{', '.join(forms)}</td><td class='num'>{nl(len(xs))}</td>"
            f"<td>{E(data.lemma_gloss.get(lem, ''))}</td>{lane_td}</tr>")
        chips = []
        seen = set()
        for x in xs:
            k = (x["surah"], x["ayah"], x["word"])
            if k in seen:
                continue
            seen.add(k)
            form = next(f for w, f, _ in data.words[(x["surah"], x["ayah"])] if w == x["word"])
            chips.append(f'<a class="chip" href="{p}soera/{x["surah"]}/{x["ayah"]}/#w{x["word"]}" '
                         f'title="{E(form)}">{x["surah"]}:{x["ayah"]}</a>')
        head = lemma_link(p, data, xs[0]) if xs[0]["lemma"] else ar(lem)
        occ_html.append(f"<h3>{head} <span class='muted'>{nl(len(xs))}×</span></h3>"
                        f"<div class='chips'>{''.join(chips)}</div>")

    # wujuh, grouped by the sense the works share
    rows = data.wujuh_by_root.get(root_ar, [])
    wj_html = ""
    if rows:
        senses = defaultdict(lambda: defaultdict(set))   # group -> (work, nr, gloss) -> verses
        away = defaultdict(set)     # (work, nr, gloss) -> cited verses without the root
        groups = {}
        for w in rows:
            al = data.alignment.get((w["work"], w["headword"], w["sense_nr"], w["gloss"]))
            g = al["canonical_id"] if al else ("los", w["work"], w["headword"], w["sense_nr"])
            groups[g] = al
            sk = (w["work"], w["headword"], w["sense_nr"], w["gloss"])
            senses[g].setdefault(sk, set())
            if w["confidence"] == "low":
                continue
            if word_here(w):
                senses[g][sk].add((w["surah"], w["ayah"]))
            else:
                away[sk].add((w["surah"], w["ayah"]))

        def order(g):
            al = groups[g]
            return (-(al["n_works"] if al else 1),
                    min(WORK_ORDER[k[0]] * 1000 + (k[2] or 0) for k in senses[g]))
        blocks = []
        for g in sorted(senses, key=order):
            al = groups[g]
            title = al["canonical_gloss"] if al else next(iter(senses[g]))[3]
            nworks = al["n_works"] if al else 1
            items = []
            for (work, head, nr, gloss), vs in sorted(senses[g].items(),
                                                       key=lambda kv: (WORK_ORDER[kv[0][0]], kv[0][2] or 0)):
                if vs:
                    vl = " ".join(verse_link(p, s, a, cls="chip") for s, a in sorted(vs))
                elif away[(work, head, nr, gloss)]:
                    vl = ("<span class='muted'>alleen verzen zonder deze wortel:</span> " +
                          ", ".join(verse_link(p, s, a) for s, a in sorted(away[(work, head, nr, gloss)])))
                else:
                    vl = "<span class='muted'>alleen kandidaten</span>"
                items.append(f"<li><b>{E(WORK_NAME[work])}</b> #{nr} {ar(gloss or '')} — {vl}</li>")
            dots = "●" * nworks + "○" * (4 - nworks)
            blocks.append(f"<div class='sense'><h3>{ar(title or '')} "
                          f"<span class='works' title='{nworks} van de 4 werken'>{dots}</span></h3>"
                          f"<ul>{''.join(items)}</ul></div>")
        wj_html = f"""<section><h2 id="wujuh">Wujuh: wat de klassieke werken erover zeggen</h2>
<p class="muted">Betekenissen die meer werken delen staan bovenaan (● per werk). De verzen zijn
attestaties en waarschijnlijke citaten waarin de wortel staat; kandidatenlijsten zijn weggelaten.</p>
{''.join(blocks)}</section>"""

    lane_html = build_lane_section(p, data, root_ar, by_lemma)
    lane_th = "<th class='ar-h'>Lane</th>" if data.has_lane else ""

    shown = hamza_root(root_ar)
    spelling = ""
    if shown != root_ar:
        spelling = (f'<p class="meta">De database schrijft deze wortel {ar(root_ar)}, zoals het '
                    f'corpus: met een alif voor de hamza. Een alif is nooit een wortelletter, dus '
                    f'staat hier ء. <a href="{p}boeken/sarf/#{gh_slug(SARF_HAMZA)}">Alif of '
                    f'hamza?</a></p>')
    body = f"""{crumbs(p, ("Wortels", "wortel/"), (spaced(shown), None))}
<header class="root-head">
<h1>{ar(spaced(shown), "ar title-ar")} <span class="muted">{slug}</span></h1>
<p class="meta">{nl(r['n'])} voorkomens · {r['lemmas']} lemma's · in {r['verses']} verzen van {r['suras']} soera's</p>
{spelling}</header>
<section><h2 id="lemmas">Lemma's</h2>
<div class="table-wrap"><table class="data"><thead><tr><th class='ar-h'>Lemma</th><th>Tag</th><th>Vorm</th><th>Voorkomens</th><th>Meest voorkomende gloss</th>{lane_th}</tr></thead>
<tbody>{''.join(lemma_rows)}</tbody></table></div></section>
{wj_html}{lane_html}
<section><h2 id="voorkomens">Waar de wortel staat</h2>{''.join(occ_html)}</section>"""
    site.write(path, f"Wortel {shown}", body, active="wortel", wide=True,
               description=f"De wortel {spaced(shown)} in de Koran: lemma's, voorkomens, "
                           f"wujuh{' en Lane' if lane_html else ''}.")


SEGROLE = {"PREFIX": "voorvoegsel", "SUFFIX": "achtervoegsel"}


def build_lemma(site, data, lemma):
    """One lemma: every verse it stands in, the words that carry it marked."""
    occ = data.lemma_occ[lemma]
    x0 = occ[0]
    slug = data.lemma_slug[lemma]
    path = f"lemma/{slug}/"
    p = "../../"
    marked = defaultdict(set)                  # (s, a) -> words with the lemma
    for x in occ:
        marked[(x["surah"], x["ayah"])].add(x["word"])
    rows = []
    for (s, a), ws in sorted(marked.items()):
        text = " ".join(f"<mark>{E(f)}</mark>" if w in ws else E(f)
                        for w, f, _segs in data.words[(s, a)])
        first = min(ws)
        rows.append(f'<tr><td class="num"><a href="{p}soera/{s}/{a}/#w{first}">{s}:{a}</a></td>'
                    f'<td class="hit-ayah" lang="ar" dir="rtl">{text}</td></tr>')
    root_ar = x0["root_ar"]
    gloss = data.lemma_gloss.get(x0["lemma_ar"], "")
    tags = Counter(x["tag"] for x in occ).most_common()
    tag_txt = ", ".join(f"<abbr title='{E(TAGS.get(t, t))}'>{E(t)}</abbr>" for t, _n in tags)
    role = Counter(x["segment_type"] for x in occ).most_common(1)[0][0]
    facts = [f"{nl(len(occ))} voorkomens", f"in {nl(len(marked))} verzen van "
             f"{nl(len({s for s, _a in marked}))} soera's", tag_txt]
    if role in SEGROLE:
        facts.append(SEGROLE[role])
    if root_ar:
        facts.append("wortel " + root_link(p, data, root_ar, spaced(hamza_root(root_ar))))
        lane = lane_link(p, data, x0) if data.has_lane else ""
        if lane:
            facts.append("Lane " + lane)
        trail = crumbs(p, ("Wortels", "wortel/"),
                       (spaced(hamza_root(root_ar)), f"wortel/{root_slug(data.roots[root_ar]['root'])}/"),
                       (x0["lemma_ar"], None))
    else:
        trail = crumbs(p, ("Koran", "soera/"), ("lemma " + x0["lemma_ar"], None))
    body = f"""{trail}
<header class="root-head lemma-head">
<h1>{ar(x0["lemma_ar"], "ar title-ar" + (" dagger" if "\u0670" in x0["lemma_ar"] else ""))} <span class="muted">{E(gloss)}</span></h1>
<p class="meta">{" · ".join(facts)}</p>
</header>
<p class="muted">Elk vers waarin dit lemma staat, met de woorden die het dragen gemarkeerd. Het
versnummer leidt naar het vers, naar het eerste van die woorden.</p>
<input class="filter" type="search" placeholder="Filter op vers (2:255) of woord…" data-filter="#hits"
 aria-label="Filter de verzen">
<div class="table-wrap"><table class="data hits" id="hits"><tbody>
{"".join(rows)}
</tbody></table></div>"""
    site.write(path, f"{x0['lemma_ar']} — lemma", body, active="wortel" if root_ar else "soera",
               description=f"Het lemma {x0['lemma_ar']} ({gloss}) in de Koran: alle "
                           f"{nl(len(marked))} verzen, het woord gemarkeerd.")


def build_lane_section(p, data, root_ar, by_lemma):
    """Lane's articles on a root: every entry folded, with the lemmas of the
    Quran that it treats beside its headword; an article that only says "See X"
    becomes a line that points to X."""
    arts = data.lane_articles.get(root_ar)
    if not arts:
        return ""
    quran = defaultdict(list)                       # entry id -> [(lemma_ar, n)]
    for lem, xs in by_lemma.items():
        _match, entry = data.lane_lemma.get(xs[0]["lemma"], (None, None))
        if entry is not None:
            quran[entry].append((lem, len(xs)))

    def pointer_only(a):
        return all(e["kind"] == "pointer" for e in a["entries"])

    anchor = {a["heading"]: f"lane-a{a['lane_id']}" for a in arts if not pointer_only(a)}

    def see(text):
        out, last = [], 0
        for m in LANE_POINTER.finditer(text):
            word = f'<bdi lang="ar">{E(m.group(1))}</bdi>'
            if m.group(1) in anchor:
                word = f'<a href="#{anchor[m.group(1)]}">{word}</a>'
            out += [lane_spans(text[last:m.start()]), "See ", word]
            last = m.end()
        return "".join(out) + lane_spans(text[last:])

    blocks, pointers = [], []
    for a in sorted(arts, key=lambda a: (pointer_only(a), a["supplement"], a["page"] or 0)):
        if pointer_only(a):
            for e in a["entries"]:
                pointers.append(
                    f'<p class="lane-ptr" id="lane-{e["nodeid"]}">Onder {ar(a["heading"])} '
                    f'({lane_pages(e)}) verwijst Lane alleen door: {see(e["text"])}</p>')
            continue
        items = []
        for e in a["entries"]:
            meta = " · ".join(x for x in (lane_form(e["itype"]), lane_pages(e)) if x)
            here = ", ".join(f'<bdi lang="ar">{E(lem)}</bdi> {nl(n)}×'
                             for lem, n in sorted(quran.get(e["id"], []), key=lambda t: -t[1]))
            if here:
                here = f' <span class="lane-q">Koran: {here}</span>'
            items.append(
                f'<details class="lane-e" id="lane-{e["nodeid"]}"><summary>'
                f'<bdi lang="ar" class="lane-hw">{E(e["headword"])}</bdi> '
                f'<span class="muted">{meta}</span>{here}</summary>'
                f'<div class="lane-text">{lane_text(e["text"])}</div></details>')
        n = len(a["entries"])
        where = "Supplement, " if a["supplement"] else ""
        blocks.append(
            f'<div class="lane-art" id="lane-a{a["lane_id"]}"><h3>{ar(a["heading"])} '
            f'<span class="muted">{where}{lane_pages(a)} · {n} {"ingang" if n == 1 else "ingangen"}'
            f'</span></h3>{"".join(items)}</div>')
    sources = gh_slug("8. Lane's Arabic–English Lexicon")
    # Lane's headings keep his edition's spelling, which is neither the corpus'
    # nor ours: say so where the three differ, on a root with a hamza.
    spelling = ""
    if hamza_root(root_ar) != root_ar:
        spelling = (" Lane's kopjes staan zoals zijn editie ze schrijft: een hamza vooraan in de "
                    "wortel als alif (<bdi lang=\"ar\">امن</bdi>), verderop als "
                    "<bdi lang=\"ar\">أ</bdi> (<bdi lang=\"ar\">سأل، قرأ</bdi>).")
    return f"""<section class="lane"><h2 id="lane">Lane's Lexicon</h2>
<p class="muted">Wat de klassieke Arabische woordenboeken over de wortel zeggen, in het Engels
samengebracht door Edward William Lane (1863–1893). Elke regel is een woord dat hij behandelt; klik
om de ingang te lezen. Bij een ingang staat <span class="lane-q">Koran</span> als hij die van een lemma
uit de tabel hierboven is: dat verband is met regels gelegd, en met de hand waar die twijfelden.
Een pijl ↓ voor een woord zegt dat het een eigen ingang heeft.{spelling}</p>
<p><button type="button" class="lane-all" hidden>Alles openen</button></p>
{''.join(blocks)}{''.join(pointers)}
<p class="src">Tekst: E. W. Lane, <i>An Arabic–English Lexicon</i> (1863–1893), publiek domein, in de
digitale editie van de Perseus Digital Library (CC BY-SA 3.0 US), verbeterd door het Lane's
Lexicon-project (GPL v3). Zie <a href="{p}over/bronnen/#{sources}">de bronnen</a>.</p></section>"""


# ── analysis overviews ──────────────────────────────────────────────────────
def build_wujuh_overview(site, data):
    p = "../../"
    per = {w: Counter() for w, *_ in WORKS}
    entries = defaultdict(set)
    senses = defaultdict(set)
    for r in data.wujuh_rows:
        per[r["work"]][r["confidence"]] += 1
        entries[r["work"]].add(r["headword"])
        senses[r["work"]].add((r["headword"], r["sense_nr"]))
    trs = "".join(
        f"<tr><td>{E(name)}</td><td class='num'>{died}</td><td class='num'>{nl(len(entries[w]))}</td>"
        f"<td class='num'>{nl(len(senses[w]))}</td><td class='num'>{nl(sum(per[w].values()))}</td>"
        f"<td class='num'>{nl(per[w]['high'])}</td><td class='num'>{nl(per[w]['medium'])}</td>"
        f"<td class='num'>{nl(per[w]['low'])}</td></tr>" for w, name, died in WORKS)
    agree_html = "".join(f"<tr><td class='num'>{n}</td><td class='num'>{nl(c)}</td></tr>"
                         for n, c in data.agreement)
    by_root = defaultdict(lambda: defaultdict(set))
    for r in data.wujuh_rows:
        if r["root_ar"]:
            by_root[r["root_ar"]][r["work"]].add((r["headword"], r["sense_nr"]))
    root_rows = []
    for root_ar, works in sorted(by_root.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        cells = "".join(f"<td class='num'>{len(works[w]) or ''}</td>" for w, *_ in WORKS)
        root_rows.append(f"<tr><td class='ar-cell big-ar'>{root_link(p, data, root_ar)}</td>"
                         f"<td class='num'>{len(works)}</td>{cells}</tr>")
    heads = "".join(f"<th>{E(n)}</th>" for _w, n, _d in WORKS)
    body = f"""{crumbs(p, ("Analyse", "analyse/"), ("Wujuh", None))}
<h1>Wujuh: één woord, meer betekenissen</h1>
<p class="lead">Een <i>wajh</i> is één van de betekenissen die een Koranisch woord op verschillende
plaatsen draagt. Vier klassieke werken, van 200 tot 597 AH, geven per woord hun lijst van
betekenissen en citeren verzen als bewijs. Hier staan ze naast elkaar.</p>
<p>Lees eerst <a href="{p}analyse/bevindingen/#7-wujuh-één-woord-meer-betekenissen-wujuh-wujuh-juz-amma">de bevindingen over wujuh</a>
en wat <a href="{p}over/database/#confidence--the-column-to-filter-on">de zekerheid van een rij</a> betekent.</p>
<h2>De vier werken</h2>
<div class="table-wrap"><table class="data"><thead><tr><th>Werk</th><th>Gestorven (AH)</th><th>Lemma's</th><th>Betekenissen</th><th>Citaten</th><th>Attestatie</th><th>Waarschijnlijk</th><th>Kandidaat</th></tr></thead>
<tbody>{trs}</tbody></table></div>
<h2>Waar ze het eens zijn</h2>
<p>Betekenissen die over de werken heen hetzelfde zijn, krijgen één gedeelde betekenis. Zo vaak
wordt een gedeelde betekenis door één, twee, drie of alle vier werken gedragen:</p>
<div class="table-wrap"><table class="data narrow"><thead><tr><th>Werken</th><th>Gedeelde betekenissen</th></tr></thead><tbody>{agree_html}</tbody></table></div>
<h2>Per wortel</h2>
<p><input class="filter" type="search" data-filter="#wroots" placeholder="Filter op wortel" aria-label="Filter"></p>
<div class="table-wrap"><table id="wroots" class="data"><thead><tr><th class='ar-h'>Wortel</th><th>Werken</th>{heads}</tr></thead>
<tbody>{''.join(root_rows)}</tbody></table></div>
<p class="muted">De getallen per werk zijn het aantal betekenissen dat het werk de wortel geeft.</p>"""
    site.write("analyse/wujuh/", "Wujuh", body, active="analyse", wide=True,
               description="De vier klassieke wujuh-werken naast elkaar.")


def build_riwayat_overview(site, data):
    p = "../../"
    rr = "".join(
        f"<tr><td>{E(r['riwaya_en'])}</td><td class='ar-cell' lang='ar' dir='rtl'>{E(r['riwaya_ar'])}</td>"
        f"<td class='num'>{r['riwaya_died_ah']}</td><td>{E(r['qari_en'])}</td>"
        f"<td class='num'>{r['qari_died_ah']}</td><td>{E(r['region'] or '')}</td></tr>"
        for r in sorted(data.riwayat.values(), key=lambda r: RIWAYA_ORDER.index(r["code"])))
    name = lambda c: data.riwayat[c]["riwaya_en"]  # noqa: E731
    pairs = sorted(data.pairs, key=lambda r: (r["pair_type"] != "binnen", r["farsh"]))
    pr = "".join(
        f"<tr><td>{E(name(r['riwaya_a']))} – {E(name(r['riwaya_b']))}</td>"
        f"<td>{'binnen één qirāʾa' if r['pair_type'] == 'binnen' else 'tussen twee qirāʾāt'}</td>"
        f"<td class='num'>{nl(r['places'])}</td><td class='num'><b>{nl(r['farsh'])}</b></td>"
        f"<td class='num'>{nl(r['usul'])}</td><td class='num'>{nl(r['notatie'])}</td>"
        f"<td>{'ja' if r['reviewed'] else ''}</td></tr>" for r in pairs)
    body = f"""{crumbs(p, ("Analyse", "analyse/"), ("Riwaayaat", None))}
<h1>Riwaayaat: acht overleveringen</h1>
<p class="lead">Een <i>qirāʾa</i> is de lezing van een qāriʾ; een <i>riwāya</i> is de overlevering
daarvan door één leerling. Hier staan acht riwaayaat van vier qurrāʾ, en elk paar is woord
voor woord vergeleken op wat er gereciteerd wordt, niet op hoe het gespeld is.</p>
<p>De uitleg, met de valkuilen, staat in <a href="{p}over/database/#tables-riwayat-and-riwaya_diff--eight-transmissions-compared">de documentatie</a>,
in <a href="{p}analyse/bevindingen/#11-riwaayaat-acht-overleveringen-achtentwintig-paren-riwayat-mushaf">de bevindingen</a> en in
<a href="{p}analyse/hafs-warsh/">Hafs tegenover Warsh</a>. Op elke verspagina staat wat de andere
zeven riwaayaat daar anders lezen dan Hafs.</p>
<h2>De acht</h2>
<div class="table-wrap"><table class="data"><thead><tr><th>Riwaya</th><th></th><th>Gest. (AH)</th><th>Van qāriʾ</th><th>Gest. (AH)</th><th>Waar gelezen</th></tr></thead>
<tbody>{rr}</tbody></table></div>
<h2>De {len(data.pairs)} paren</h2>
<p><i>Plaatsen</i> telt elk verschil, ook spelling en uṣūl. <i>Farsh</i> telt alleen wat geen regel
verklaart: het verschil in het woord zelf. Farsh hangt af van welke riwaya links staat, dus
vergelijk farsh alleen binnen een blok met dezelfde riwaya links. Alleen Hafs–Warsh is nagelezen;
de andere farsh-getallen zijn bovengrenzen.</p>
<div class="table-wrap"><table class="data"><thead><tr><th>Paar</th><th></th><th>Plaatsen</th><th>Farsh</th><th>Uṣūl</th><th>Notatie</th><th>Nagelezen</th></tr></thead>
<tbody>{pr}</tbody></table></div>"""
    site.write("analyse/riwayat/", "Riwaayaat", body, active="analyse", wide=True,
               description="Acht riwaayaat van de Koran en hun achtentwintig paren vergeleken.")


# ── films ───────────────────────────────────────────────────────────────────
def film_list():
    """Every film page in video/: (file name, title)."""
    out = []
    for f in sorted((ROOT / "video").glob("*.html")):
        m = re.search(r"<title>(.*?)</title>", f.read_text(encoding="utf-8"), re.S)
        out.append((f.name, html.unescape(m.group(1).strip()) if m else f.stem))
    return out


def build_film(site):
    films = film_list()
    dest = site.out / "film" / "speler"
    dest.mkdir(parents=True, exist_ok=True)
    for f in (ROOT / "video").iterdir():
        if f.suffix in (".html", ".js"):
            shutil.copy2(f, dest / f.name)
    p = "../"
    blocks = []
    for name, title in films:
        blocks.append(f"""<section class="film"><h2>{E(title)}</h2>
<div class="film-frame"><iframe src="speler/{name}" title="{E(title)}" loading="lazy" allowfullscreen></iframe></div>
<p><a href="speler/{name}">Open de film op het hele scherm</a>. Spatie of klik pauzeert, de pijltjes springen vijf seconden.</p></section>""")
    body = f"""{crumbs(p, ("Film", None))}
<h1>Film</h1>
<p class="lead">Stille films bij de boeken, getekend in de browser: elk getal en elk voorbeeld op het
scherm komt uit de database.</p>
{''.join(blocks) or '<p>Er staan nog geen films in <code>video/</code>.</p>'}"""
    site.write("film/", "Film", body, active="film")


# ── search ──────────────────────────────────────────────────────────────────
def build_search(site, data, doc_heads):
    idx = {
        "surahs": [[n, r["name_en"], r["name_ar"], len(data.ayahs[n])] for n, r in data.surahs.items()],
        "roots": [], "lemmas": [], "verses": [], "docs": doc_heads,
    }
    lemma_root = {}
    lemma_n = Counter()
    lemma_bw = {}
    for segs in data.segments.values():
        for x in segs:
            if x["lemma_ar"] and x["segment_type"] == "STEM":
                lemma_n[x["lemma_ar"]] += 1
                lemma_bw[x["lemma_ar"]] = x["lemma"]
                if x["root_ar"]:
                    lemma_root.setdefault(x["lemma_ar"], x["root_ar"])
    for root_ar, r in sorted(data.roots.items(), key=lambda kv: -kv[1]["n"]):
        idx["roots"].append([root_ar, root_slug(r["root"]), r["n"], hamza_root(root_ar)])
    for lem, n in lemma_n.most_common():
        root_ar = lemma_root.get(lem)
        slug = root_slug(data.roots[root_ar]["root"]) if root_ar in data.roots else ""
        idx["lemmas"].append([lem, normalize(lem), slug, n, data.lemma_gloss.get(lem, ""),
                              data.lemma_slug[lemma_bw[lem]]])
    for (s, a), v in data.verses.items():
        gl = " ".join(data.gloss.get((s, a, w), "") for w, _f, _x in data.words[(s, a)])
        idx["verses"].append([s, a, v["text_normalized"], gl])
    d = site.out / "zoeken"
    d.mkdir(parents=True, exist_ok=True)
    (d / "index.json").write_text(json.dumps(idx, ensure_ascii=False, separators=(",", ":")),
                                  encoding="utf-8")
    p = "../"
    body = f"""{crumbs(p, ("Zoeken", None))}
<h1>Zoeken</h1>
<form class="search-form" role="search" onsubmit="return false">
<input id="q" type="search" autofocus placeholder="2:255 · كتب · k-t-b · رحمة · mercy · hamza" aria-label="Zoekterm">
</form>
<p class="muted">Zoek op een vers (<code>2:255</code>), een soera (<code>Yasin</code>), een wortel in het
Arabisch of als adres (<code>كتب</code>, <code>k-t-b</code>), een woord in de Arabische tekst (zonder
tekens mag), een Engels gloss (<code>mercy</code>), of een onderwerp uit de boeken (<code>hamza</code>).</p>
<div id="results" aria-live="polite"></div>"""
    site.write("zoeken/", "Zoeken", body, active="zoeken", wide=False)


def build_404(site, base):
    body = """<h1>Niet gevonden</h1>
<p class="lead">Deze pagina bestaat niet (meer).</p>
<p>Probeer <a href="../">de beginpagina</a> of <a href="../zoeken/">zoeken</a>.</p>"""
    # GitHub Pages serves 404.html for a missing path at any depth, so its
    # links cannot be relative: they start from the path the site lives under.
    site.write("404-tmp/", "Niet gevonden", body)
    src = site.out / "404-tmp" / "index.html"
    text = src.read_text(encoding="utf-8")
    text = re.sub(r'(href|src|data-root)="\.\./', lambda m: f'{m.group(1)}="{base}', text)
    (site.out / "404.html").write_text(text, encoding="utf-8")
    shutil.rmtree(site.out / "404-tmp")
    site.pages -= 1


# ── the check ───────────────────────────────────────────────────────────────
# an attribute in either quotes: the pages use both
HREF = re.compile(r'''(?:href|src)=(?:"([^"]*)"|'([^']*)')''')
IDS = re.compile(r'''\bid=(?:"([^"]*)"|'([^']*)')''')


def attrs(pattern, text):
    return [html.unescape(a or b) for a, b in pattern.findall(text)]


def check_links(out):
    """Every internal link must reach a file, and every #anchor an id on it.

    Returns the broken links as (page, link). External links are not
    followed; 404.html is skipped, since its links start from the path the
    site is served under rather than from where the file stands.
    """
    ids, links = {}, []
    for f in out.rglob("*.html"):
        if f.name == "404.html":
            continue
        text = f.read_text(encoding="utf-8")
        ids[f] = set(attrs(IDS, text))
        links.extend((f, h) for h in attrs(HREF, text))
    broken = []
    for page, link in links:
        if re.match(r"[a-z]+:", link) or link.startswith("//"):
            continue
        path, _, anchor = link.partition("#")
        target = (page.parent / path).resolve() if path else page
        if target.is_dir():
            target = target / "index.html"
        if not target.exists():
            broken.append((page, link))
        elif anchor and target.suffix == ".html":
            if target not in ids:
                ids[target] = set(attrs(IDS, target.read_text(encoding="utf-8")))
            if anchor not in ids[target]:
                broken.append((page, link))
    return len(links), broken


# ── main ────────────────────────────────────────────────────────────────────
def repo_file_map():
    try:
        files = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True,
                               text=True, check=True).stdout.split("\0")[:-1]
    except (OSError, subprocess.CalledProcessError):
        files = [str(f.relative_to(ROOT)) for f in ROOT.rglob("*")
                 if f.is_file() and ".git" not in f.parts]
    out = {f: f for f in files}
    names = Counter(Path(f).name for f in files)
    out.update({Path(f).name: f for f in files if names[Path(f).name] == 1})
    return out


def build_info():
    try:
        h = subprocess.run(["git", "log", "-1", "--format=%h %cs"], cwd=ROOT,
                           capture_output=True, text=True, check=True).stdout.split()
        return f' (commit <a href="{REPO_URL}/commit/{h[0]}">{h[0]}</a>, {h[1]})'
    except (OSError, subprocess.CalledProcessError, IndexError):
        return f" ({date.today().isoformat()})"


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default=str(ROOT / "_site"), help="output directory (default: _site)")
    ap.add_argument("--db", default=str(ROOT / "quran.db"))
    ap.add_argument("--base", default="/",
                    help="the path the site is served under, for 404.html (GitHub Pages: /<repo>/)")
    ap.add_argument("--check", action="store_true",
                    help="after building, check every internal link and anchor; exit 1 on a broken one")
    ap.add_argument("--serve", action="store_true", help="serve the site on localhost after building")
    ap.add_argument("--port", type=int, default=8000)
    args = ap.parse_args()

    out = Path(args.out).resolve()
    if out == ROOT or ROOT.is_relative_to(out):
        sys.exit("--out mag niet de repository zelf zijn")
    if out.exists():
        # only an earlier build is wiped, never a folder that happens to be there
        if any(out.iterdir()) and not (out / "static" / "site.js").is_file():
            sys.exit(f"{out} bestaat en is geen eerder gebouwde site; kies een lege of nieuwe map")
        shutil.rmtree(out)
    out.mkdir(parents=True)

    data = Data(args.db)
    site = Site(out, data, build_info())
    md = make_markdown(data, repo_file_map())

    check_theme_css()
    check_font_css()
    shutil.copytree(HERE / "static", out / "static")
    build_home(site, data)
    doc_heads = build_docs(site, md)
    build_sections(site, data)
    build_surah_index(site, data)
    for n in data.surahs:
        build_surah(site, data, n)
    for s, a in data.verses:
        build_verse(site, data, s, a)
    build_root_index(site, data)
    for root_ar in data.roots:
        build_root(site, data, root_ar)
    for lemma in data.lemma_occ:
        build_lemma(site, data, lemma)
    build_wujuh_overview(site, data)
    build_riwayat_overview(site, data)
    build_film(site)
    build_search(site, data, doc_heads)
    build_404(site, args.base)
    (out / ".nojekyll").write_text("")

    size = sum(f.stat().st_size for f in out.rglob("*") if f.is_file())
    print(f"{site.pages} pagina's, {size / 1e6:.0f} MB, in {out}")

    if args.check:
        n, broken = check_links(out)
        for page, link in broken[:40]:
            print(f"  kapot: {page.relative_to(out)} -> {link}")
        print(f"links: {nl(n)} gecontroleerd, {len(broken)} kapot")
        if broken:
            sys.exit(1)

    if args.serve:
        handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(out))
        print(f"http://localhost:{args.port}/  (Ctrl+C stopt)")
        http.server.ThreadingHTTPServer(("127.0.0.1", args.port), handler).serve_forever()


if __name__ == "__main__":
    main()
