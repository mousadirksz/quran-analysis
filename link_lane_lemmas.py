#!/usr/bin/env python3
"""Link every lemma of the corpus to the entry of Lane's Lexicon that treats it.

lane_root_map (parse_lane.py) links a corpus root to the article Lane writes
on it, and an article is long: كتب has 50 entries. The reader of a verse wants
the one entry about the word in front of them. This script links each lemma
that has a root to that entry and writes the links into quran.db:

  lane_lemma_map   one row per lemma with a root: the entry (`entry_id`, an
                   id of lane.db's lane_entries), its article, and the rule
                   that linked them

Lane prints an article as the verb, form by form (`itype` is Lane's number for
the form: 1, 2, ... 10, and Q. 1 for a quadriliteral), and then the nouns, an
entry for each, in his own order. A rule compares the lemma as the corpus
spells it with Lane's headwords, or with the words he lists inside an entry.
For a noun the rules are tried in this order, and the first that finds wins:

  headword      the lemma is the entry's headword, spelled alike (below)
  vowels        the same letters, and every vowel that both write agrees:
                Lane prints many headwords half vocalized (أَمينٌ)
  spelling      the mushaf's open ta: حَسْرَت is Lane's حَسْرَةٌ
  inflection    a regular ending comes off and leaves the headword: a sound
                plural or a dual (قِسِّيسِين, قِسِّيسٌ), where the corpus marks
                none of the lemma's words singular; then, if no entry lists
                the lemma, the plural ات where none is singular and the
                feminine ة where the lemma is not plural throughout
  listed        an entry lists the lemma after "pl.", "fem.", "inf. n.", "n.
                un." and the like: آبَاء is the "pl. آبَآءٌ" under أَبٌ. This
                comes before cutting the less regular endings, because Lane
                knows better: حَفَدَة is the plural of حَافِد, not حَفَد with a
                ة. An adjective or participle is never taken for an
                infinitive noun, and a verbal noun of a derived form only
                counts in its own form's paragraph
  derived_form  a participle or verbal noun of a derived form (II to XII):
                its verb's paragraph for that form, تَفْجِير under فَجَّرَ
  text          the first entry whose text has the lemma in it at all, a
                noun's own entry before a verb's paragraph that quotes it in
                passing (a verbal noun the other way round). The weakest
                rule: the entry names the word, it need not explain it
  derived_form  a participle or verbal noun of form I that no entry names:
                its verb's paragraph

and for a verb:

  verb_form     the paragraph of its form; form I falls back on Q. 1, R. Q. 1
                and Q. Q. 1 for the quadriliterals. Where the corpus gives
                form I to a verb its spelling puts in another form, the
                spelling decides: تَفَعَّلَ is V, تَفَاعَلَ VI, فَعَّلَ II
                (the root not doubled), and أَفْعَلَ IV where every word is
                a perfect, since an imperfect أَفْعَلُ is the first person of
                form I (أَبْرَحَ). The corpus has تَعَٰلَىٰ as form I 20 times
  verb_first    form I where the edition left Lane's "1" off: the article
                opens with an unnumbered paragraph whose headword is the
                verb (رَأَى)

Then, for every lemma:

  review        decided by hand in lane_lemma_review.tsv, which goes over the
                rules: an entry, or none
  none          no entry names the lemma; the root's article is all there is.
                Most of these are in the parts after qaf, which Lane-Poole
                published from Lane's drafts and which leave out much
  no_article    the root has no article (see lane_root_map)

Where a rule finds more than one entry with equal right (جُند: two entries
whose headwords both fit), the lemma must have a row in lane_lemma_review.tsv,
and a review row the rules have since come to agree with is stale: both stop
the build, as lane_root_review.tsv does for the roots.

Spelled alike
-------------
The corpus writes the Uthmani spelling of the mushaf, Lane the lexicographers'
spelling, and before any comparison both are brought to one form, vowels kept:
every hamza seat becomes ء, a madda alif is written out (ءا), alif wasla is a
plain alif, the dagger alif is a long a (with its fatha: رَحْمٰن = رَحْمَان),
alif maqsura is ya, tanwin and the case vowel are dropped (but a noun in
final alif maqsura keeps the fatha of its tanwin: مُنْتَهًى is مُنْتَهَى, and
the passive مُنَادًى is not the active مُنَادِي), and the shadda a sun letter
takes after the article is no part of the word (الرَّحْمٰنُ is الرَّحْمَان). Lane's headword behind an article (اليَمِينُ) also counts without
it. The corpus writes a defective noun out (عَالِي), Lane with tanwin (عَالٍ),
and both count. A shadda always has to agree, because it is a doubled
consonant and not a vowel: قَوِىّ is not Lane's قَوِيًا.

Lane writes the madda as a combining sign (U+0653), which a word pattern
without it cuts in two; that once cost the listed rule every plural with a
madda in it (آبَآءٌ, أَهْوَآءٌ).

  python3 link_lane_lemmas.py
"""

import csv
import re
import sqlite3
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).parent
DB = HERE / "quran.db"
LANE_DB = HERE / "lane.db"
REVIEW = HERE / "lane_lemma_review.tsv"

MATCHES = ("headword", "vowels", "spelling", "inflection", "listed", "derived_form",
           "text", "verb_form", "verb_first", "review", "none", "no_article")

FATHA, DAMMA, KASRA, SUKUN, SHADDA = "\u064E", "\u064F", "\u0650", "\u0652", "\u0651"
FATHATAN, DAGGER = "\u064B", "\u0670"
VOWELS = {FATHA, DAMMA, KASRA, SUKUN}
MARK = re.compile("[\u064B-\u0652]")
HAMZAS = "ءأإؤئ"
# what is not part of an Arabic word in Lane's keys and the corpus' lemmas
JUNK = re.compile(r"[0-9@\[\],.A-Za-z\s↓↑]")
# the Quranic annotation signs (small high letters, pause marks)
QURANIC = re.compile("[\u06D6-\u06E0\u06E2-\u06ED]")
# an Arabic word in Lane's text, the combining madda and hamza included
AR_WORD = re.compile("[ء-\u0655\u0670ٱڤ]+")

# Lane's number for each form of the verb, as the corpus' verb_form writes it
FORM = {None: "1", "I": "1", "II": "2", "III": "3", "IV": "4", "V": "5", "VI": "6",
        "VII": "7", "VIII": "8", "IX": "9", "X": "10", "XI": "11", "XII": "12"}
QUADRILITERAL = ("Q. 1", "R. Q. 1", "Q. Q. 1")


# --------------------------------------------------------------------------
# spelling

def unassimilate(s):
    """Drop the shadda on a first letter: the corpus doubles it where the
    article or a tanwin before it assimilates (مُّدَّكِر, ذَّٰكِرِين), and so
    does Lane after his article (الرَّحْمٰنُ)."""
    if len(s) > 2 and SHADDA in s[1:3]:
        s = s[0] + s[1:3].replace(SHADDA, "") + s[3:]
    return s


def canon(s, noun=True):
    """One spelling for the corpus' lemmas and Lane's words, vowels kept.
    With `noun` the final case vowel goes; a final alif that carried tanwin
    stays, and variants() offers the form without it."""
    s = unicodedata.normalize("NFC", s or "")
    s = JUNK.sub("", s)
    s = s.replace("\u06E1", SUKUN)                # the Uthmani sukun
    s = QURANIC.sub("", s)
    # a hamza on a tatweel, its vowel in between: سَيِّـَٔات
    s = re.sub("ـ([\u064B-\u0652]*)\u0654", "ء\\1", s).replace("ـ", "")
    s = s.replace("\u0654", "ء").replace("\u0655", "ء")
    # a dagger alif between lam and ha is the long a of إِلٰه and اللّٰه, which
    # the corpus writes in one and Lane in neither (إِلهٌ, اللّهُ)
    s = re.sub("ل([\u064E\u0651]*)" + DAGGER + "ه", "ل\\1ه", s)
    # the dagger alif: nothing after alif maqsura, a plain alif after waw
    # (صَلَوٰة), elsewhere a long a with the fatha that goes with it
    s = s.replace("ى" + DAGGER, "ى").replace("و" + DAGGER, "ا")
    s = re.sub("([ء-ي])([\u064B-\u0652]*)" + DAGGER,
               lambda m: m.group(1) + m.group(2) + ("" if FATHA in m.group(2) else FATHA) + DAGGER, s)
    s = s.replace(DAGGER, "ا")
    s = s.replace("\u0653", "")                   # a madda on anything but alif
    out = []
    for i, ch in enumerate(s):
        if ch == "آ":
            rest = s[i + 1:]
            nxt = MARK.sub("", rest)[:1]
            if i > 0 and (nxt in HAMZAS or SHADDA in rest[1:3]):
                out.append("ا")         # a long a before a hamza or a doubled letter
            else:
                out.append("ءا")
        else:
            out.append(ch)
    s = "".join(out)
    s = re.sub("[أإؤئ]", "ء", s).replace("ٱ", "ا").replace("ى", "ي")
    # Lane now and then puts a sukun on a long vowel letter: عَاْلَمَ, نُبُوْءَةٌ
    s = s.replace("ا" + SUKUN, "ا")
    s = s.replace(DAMMA + "و" + SUKUN, DAMMA + "و").replace(KASRA + "ي" + SUKUN, KASRA + "ي")
    s = s.replace("ا" + FATHATAN, FATHATAN + "ا")
    s = re.sub("[\u064C\u064D]", "", s)      # tanwin damm and kasr
    if noun:
        s = re.sub("[\u064E-\u0650]+$", "", s)  # the case vowel
    return unassimilate(s)


def variants(c, corpus=False):
    """The forms a canonical spelling is looked up under. A tanwin fath is
    a case ending (كَلَالَةً) and comes off, but before a final ya or alif it
    is the noun's own fatha with the n of tanwin (مُنْتَهًى, عَصًا). Before
    the ya it becomes a fatha: dropped, it left the letter without a vowel,
    and the passive participle مُنَادًى passed for the active مُنَادِي.
    Before the alif the form with the fatha is added, beside the accusative
    without it. `corpus`: the corpus writes a defective noun out (عَالِي)
    where Lane has tanwin (عَالٍ); on Lane's side a final ي is a nisba or a
    suffix (وَرَائِى)."""
    if c.endswith(FATHATAN + "ي"):
        out = [c[:-2].replace(FATHATAN, "") + FATHA + "ي"]   # مُنْتَهًى, مُنْتَهَى
    else:
        out = [c.replace(FATHATAN, "")]
    if c.endswith(FATHATAN + "ا"):
        out.append(c[:-2])                             # أَبَدًا, أَبَد
        out.append(c[:-2].replace(FATHATAN, "") + FATHA + "ا")   # عَصًا, عَصَا
    if corpus and c.endswith(KASRA + "ي"):
        out.append(c[:-2])
    return out


def letters(c):
    """[(letter, its marks)] of a canonical spelling."""
    out = []
    for ch in c:
        if "\u064B" <= ch <= "\u0652":
            if out:
                out[-1][1].add(ch)
        else:
            out.append((ch, set()))
    return out


def compatible(a, b):
    """The same letters, no position where both write a vowel and the vowels
    differ, and a shadda in the same places (hamza and alif agree as a first
    letter)."""
    la, lb = letters(a), letters(b)
    if len(la) != len(lb):
        return False
    for i, ((x, mx), (y, my)) in enumerate(zip(la, lb)):
        if x != y and not (i == 0 and {x, y} <= {"ء", "ا"}):
            return False
        vx, vy = mx & VOWELS, my & VOWELS
        if vx and vy and vx != vy:
            return False
        if (SHADDA in mx) != (SHADDA in my):
            return False
    return True


def headword_keys(head, noun):
    """[(form, how)] a Lane headword is found under; how is "" for the word
    itself and "article" for the word behind an article (اليَمِينُ)."""
    c = canon(head, noun)
    keys = [(k, "") for k in variants(c)]
    if MARK.sub("", c).startswith("ال") and len(MARK.sub("", c)) > 4:
        rest = unassimilate(c[c.index("ل") + 1:].lstrip(SUKUN))
        keys += [(k, "article") for k in variants(rest)]
    return keys


def vocalized(head):
    """Does the headword as printed carry any vowel sign? An unvocalized one
    (غمرة) agrees with every reading and is no evidence for `vowels`."""
    return bool(re.search("[\u064B-\u0652آ\u0670]", head or ""))


def text_words(text):
    """Every word of an entry's text, in its variants. A case vowel comes off,
    a final fatha does not: أَحْكَمَ the verb is not أَحْكَم the noun."""
    out = set()
    for w in AR_WORD.findall(text or ""):
        c = re.sub("[\u064F\u0650]$", "", canon(w, noun=False))
        out.update(variants(c))
    return out


# --------------------------------------------------------------------------
# what an entry lists

MARKER = re.compile(r"(pl\. pl\.|pl\. of pauc\.|pl\. of mult\.|pl\.|dual|inf\. ns?\.|fem\.|dim\.|"
                    r"n\. un\.|act\. part\. n\.|pass\. part\. n\.|coll\. gen\. n\.|quasi-pl\. n\.)")
TOKEN = re.compile(r"\s*(?:(?P<ar>[ء-\u0655\u0670ٱڤ]+)|(?P<open>[(\[])|(?P<join>,|↓|\*)"
                   r"|(?P<stop>[.;:](?=\s|$)|-[A-Za-z]\d+-|\d)|(?P<en>[A-Za-z][A-Za-z'.-]*))")
# English words that keep a list going ("the pl. is", "of the latter"); any
# other word ends it, and so does a capital: the definition begins
JOINERS = {"and", "or", "also", "as", "is", "are", "the", "of", "former", "latter", "both",
           "pl.", "pauc.", "mult.", "dual", "fem.", "masc.", "sing.", "a", "an", "irreg."}


def listed(text):
    """[(marker, word)] for every Arabic word Lane lists after a grammatical
    marker. He writes the lists as prose: 'pl. أَصْحَابٌ and صُحْبَانٌ, (S,) and
    صِحَابٌ', 'the pl. (of درهم, S) is دَرَاهِمُ', 'the pl. [of pauc.] of the
    latter (Mgh) is أَحْمَالٌ'. Sources and notes in brackets are skipped; the
    list ends at the end of a clause, at a capital (the definition: 'غَفْرٌ,
    (S,) He covered'), and at a word that leaves it ('like سِنُونَ')."""
    out = []
    text = text or ""
    for m in MARKER.finditer(text):
        pos, steps = m.end(), 0
        while pos < len(text) and steps < 40:
            steps += 1
            t = TOKEN.match(text, pos)
            if not t:
                break
            if t.group("ar"):
                out.append((m.group(1), t.group("ar")))
            elif t.group("open"):
                depth, i = 0, t.start("open")
                while i < len(text):
                    if text[i] in "([":
                        depth += 1
                    elif text[i] in ")]":
                        depth -= 1
                        if depth == 0:
                            break
                    i += 1
                pos = i + 1
                continue
            elif t.group("en"):
                w = t.group("en")
                if w[0].isupper() or w.lower() not in JOINERS:
                    break
            elif not t.group("join"):
                break
            pos = t.end()
    return out


# --------------------------------------------------------------------------
# the rules

def read_articles(cur):
    """{root_ar: [entry]} with the entries of every article of the root, in
    the order of the print. `cur` is on quran.db with lane.db attached."""
    arts = defaultdict(list)
    for root_ar, eid, nodeid, lane_id, head, itype, kind, sup, text in cur.execute("""
            SELECT m.root_ar, e.id, e.nodeid, e.lane_id, e.headword, e.itype, e.kind,
                   e.supplement, e.text
            FROM lane_root_map m JOIN lane.lane_entries e ON e.lane_id = m.lane_id
            ORDER BY m.root_ar, e.seq"""):
        noun = itype is None
        arts[root_ar].append(dict(
            id=eid, nodeid=nodeid, lane_id=lane_id, head=head, itype=itype, kind=kind,
            sup=sup, keys=headword_keys(head, noun), voc=vocalized(head),
            words=text_words(text),
            listed=[(mk, set(variants(canon(w)))) for mk, w in listed(text)]))
    return arts


def read_lemmas(cur):
    """The corpus lemmas that have a root, with what the rules need to know:
    whether every word is a verb, the derivation and verb form, whether any
    word is singular or every word plural, whether most are adjectives, and
    whether every word is a perfect."""
    return cur.execute("""
        SELECT lemma, MIN(lemma_ar), MIN(root_ar), COUNT(*),
               SUM(pos = 'V') = COUNT(*),
               MAX(derivation), MAX(verb_form),
               IFNULL(SUM(number IN ('P', 'D')), 0) = COUNT(*),
               IFNULL(SUM(number = 'S'), 0) > 0,
               SUM(pos = 'ADJ') * 2 > COUNT(*),
               IFNULL(SUM(aspect = 'PERF'), 0) = COUNT(*)
        FROM corpus
        WHERE root_ar IS NOT NULL AND root_ar <> '' AND lemma IS NOT NULL
        GROUP BY lemma ORDER BY lemma""").fetchall()


def spelled_form(lemma_ar, root_ar, perfect):
    """The derived form a verb's spelling shows, for a verb the corpus gives
    form I (see verb_form above), or None. The patterns are the perfect's,
    and the prefix of an imperfect hides them (يُكَذِّبُ), except where the
    imperfect has lost one of its two ta's (تَلَظَّىٰ for تَتَلَظَّى), which
    is form V all the same, and in أَفْعَلُ, the first person of form I:
    hence IV only where every word is a perfect."""
    if len(root_ar) != 3:
        return None
    r1, r2, r3 = root_ar
    s = unicodedata.normalize("NFC", lemma_ar)
    s = re.sub("[ٱأإ]", "ا", s)
    if r2 != r3 and re.match("ت" + FATHA + r1 + FATHA + r2 + FATHA + "?" + SHADDA, s):
        return "V"
    if re.match("ت" + FATHA + r1 + FATHA + "[ا" + DAGGER + "]" + r2, s):
        return "VI"
    if r2 != r3 and re.match(r1 + FATHA + r2 + FATHA + "?" + SHADDA, s):
        return "II"
    if perfect and r1 != "ا" and re.match("ا" + FATHA + r1 + SUKUN + r2, s):
        return "IV"
    return None


def link_verb(es, lemma_ar, vform):
    want = FORM.get(vform)
    cand = [e for e in es if e["itype"] == want]
    if not cand and want == "1":
        cand = [e for e in es if e["itype"] in QUADRILITERAL]
    if cand:
        return ([e for e in cand if not e["sup"]] or cand)[0], "verb_form"
    if want == "1" and es and es[0]["itype"] is None:
        # the edition left Lane's "1" off: رَأَى opens its article unnumbered
        first = canon(es[0]["head"], noun=False).replace("ا", "ي")
        if compatible(first, canon(lemma_ar, noun=False).replace("ا", "ي")):
            return es[0], "verb_first"
    return None, "none"


def link_noun(es, lemma_ar, deriv, vform, allp, sing, adjectival):
    c = canon(lemma_ar)
    nouns = [e for e in es if e["itype"] is None]

    def look(tries):
        """The first try that finds: an exact form (the word itself before
        the word behind an article, an entry before a pointer, the main text
        before the Supplement), else the one compatible headword; two or more
        compatible headwords make the lemma ambiguous."""
        for how, v in tries:
            exact = [(e, min(t for k, t in e["keys"] if k == v))
                     for e in nouns if any(k == v for k, _ in e["keys"])]
            if exact:
                exact.sort(key=lambda et: (et[1] != "", et[0]["kind"] != "entry", bool(et[0]["sup"])))
                return exact[0][0], how
            fits = [e for e in nouns if e["voc"] and any(compatible(k, v) for k, _ in e["keys"])]
            if len(fits) == 1:
                return fits[0], "vowels" if how == "headword" else how
            if len(fits) > 1:
                return None, "ambiguous"
        return None, None

    def cut(pairs):
        return [("inflection", v) for suffix, put in pairs
                if c.endswith(suffix) and len(letters(c)) > len(letters(suffix)) + 2
                for v in variants(c[: -len(suffix)] + put, corpus=True)]

    # Lane heads and lists a sound plural or a dual in the nominative:
    # خَمْسِين is his خَمْسُونَ, ٱثْنَيْن his اِثْنَانِ
    forms = variants(c, corpus=True)
    if not sing and c.endswith(KASRA + "ين"):
        forms.append(c[:-3] + DAMMA + "ون")
    if not sing and c.endswith(FATHA + "ي" + SUKUN + "ن"):
        forms.append(c[:-4] + FATHA + "ان")
    tries = [("headword", v) for v in forms]
    if c.endswith(FATHA + "ت"):
        tries.append(("spelling", c[:-1] + "ة"))
    if not sing:
        tries += cut(((KASRA + "ين", ""), (DAMMA + "ون", ""), (FATHA + "ات", FATHA + "ة"),
                      (FATHA + "ان", ""), (FATHA + "ي" + SUKUN + "ن", ""),
                      (FATHA + "ت" + FATHA + "ان", FATHA + "ة"),
                      (FATHA + "ت" + FATHA + "ي" + SUKUN + "ن", FATHA + "ة")))
    hit, how = look(tries)
    if hit or how:
        return hit, how

    wanted = set(forms)
    names = [(e, mk) for e in es for mk, ws in e["listed"] if ws & wanted
             and not (adjectival and mk.startswith("inf."))
             and (e["itype"] is None or vform is None or e["itype"] == FORM.get(vform))]
    if names:
        return names[0][0], "listed"
    late = (((FATHA + "ات", ""),) if not sing else ()) + \
           (((FATHA + "ة", ""), (KASRA + "ي" + FATHA + SHADDA + "ة", KASRA + "ي" + SHADDA))
            if not allp else ())
    hit, how = look(cut(late))
    if hit or how:
        return hit, how

    def derived():
        cand = [e for e in es if e["itype"] == FORM.get(vform)]
        cand = [e for e in cand if not e["sup"]] or cand
        return (cand[0], "derived_form") if cand else (None, None)

    if deriv in ("PCPL", "VN") and vform:
        hit, how = derived()
        if hit:
            return hit, how
    quoted = [e for e in es if e["words"] & wanted]
    quoted.sort(key=lambda e: (e["itype"] is None) == (deriv == "VN"))
    if quoted:
        return quoted[0], "text"
    if deriv in ("PCPL", "VN") and not vform:
        hit, how = derived()
        if hit:
            return hit, how
    return None, "none"


def read_review():
    if not REVIEW.exists():
        return []
    with REVIEW.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))
    dup = sorted(l for l, n in Counter(r["lemma"] for r in rows).items() if n > 1)
    if dup:
        sys.exit("%s: lemma twee keer beoordeeld: %s" % (REVIEW.name, ", ".join(dup)))
    return rows


def link_one(arts, row):
    """(entry, match) the rules give one row of read_lemmas, before the
    review file: entry is None for none, no_article and ambiguous."""
    (lemma, lemma_ar, root_ar, n, verb, deriv, vform, allp, sing, adjmaj, perfect) = row
    es = arts.get(root_ar, [])
    if not es:
        return None, "no_article"
    if verb:
        if FORM.get(vform) == "1":
            vform = spelled_form(lemma_ar, root_ar, perfect) or vform
        return link_verb(es, lemma_ar, vform)
    return link_noun(es, lemma_ar, deriv, vform, bool(allp), bool(sing),
                     deriv == "PCPL" or bool(adjmaj))


def link_lemmas(cur, review):
    """{lemma: (lemma_ar, root_ar, entry_id, lane_id, match)} for every corpus
    lemma with a root. `cur` is on quran.db with lane.db attached as `lane`.
    Exits with every problem in the review file at once."""
    arts = read_articles(cur)
    links = {}
    for row in read_lemmas(cur):
        lemma, lemma_ar, root_ar = row[:3]
        hit, how = link_one(arts, row)
        links[lemma] = [lemma_ar, root_ar, hit["id"] if hit else None,
                        hit["lane_id"] if hit else None, how]

    by_node = {nodeid: (eid, lane_id, head) for eid, nodeid, lane_id, head in cur.execute(
        "SELECT id, nodeid, lane_id, headword FROM lane.lane_entries")}
    problems, stale = [], []
    for row in review:
        lemma = row["lemma"]
        if lemma not in links:
            problems.append("%s is geen lemma met een wortel in het corpus" % lemma)
            continue
        if (row["lemma_ar"], row["wortel"]) != tuple(links[lemma][:2]):
            problems.append("%s: in het corpus %s onder %s, niet %s onder %s"
                            % (lemma, links[lemma][0], links[lemma][1], row["lemma_ar"], row["wortel"]))
            continue
        if row["ingang"]:
            if row["ingang"] not in by_node:
                problems.append("%s: ingang %s staat niet in lane.db" % (lemma, row["ingang"]))
                continue
            eid, lane_id, head = by_node[row["ingang"]]
            if head != row["kop"]:
                problems.append("%s: ingang %s heeft kop %s, niet %s"
                                % (lemma, row["ingang"], head, row["kop"]))
                continue
        else:
            eid = lane_id = None
        if links[lemma][2] == eid and links[lemma][4] != "ambiguous":
            stale.append(lemma)
            continue
        links[lemma][2:] = [eid, lane_id, "review"]
    if stale:
        problems.append("de regels geven al wat de beoordeling zegt, die is verouderd: %s"
                        % ", ".join(sorted(stale)))
    undecided = sorted(l for l, v in links.items() if v[4] == "ambiguous")
    if undecided:
        problems.append("meer dan één ingang past en er is geen oordeel: %s"
                        % ", ".join("%s (%s)" % (l, links[l][0]) for l in undecided))
    if problems:
        sys.exit("%s klopt niet met de data:\n  %s" % (REVIEW.name, "\n  ".join(problems)))
    return {k: tuple(v) for k, v in links.items()}


def main():
    for path in (DB, LANE_DB):
        if not path.exists():
            sys.exit("ontbreekt: %s" % path)
    q = sqlite3.connect(DB)
    q.execute("ATTACH DATABASE ? AS lane", (str(LANE_DB),))
    have = {r for (r,) in q.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    if "lane_root_map" not in have:
        sys.exit("lane_root_map ontbreekt: draai eerst parse_lane.py")
    links = link_lemmas(q, read_review())

    cur = q.cursor()
    cur.execute("BEGIN")
    cur.execute("DROP TABLE IF EXISTS lane_lemma_map")
    cur.execute("""CREATE TABLE lane_lemma_map (
        lemma TEXT PRIMARY KEY,
        lemma_ar TEXT NOT NULL,
        root_ar TEXT NOT NULL,
        entry_id INTEGER,
        lane_id INTEGER REFERENCES lane_roots(lane_id),
        match TEXT NOT NULL)""")
    cur.executemany("INSERT INTO lane_lemma_map VALUES (?,?,?,?,?,?)",
                    sorted((k,) + v for k, v in links.items()))
    cur.execute("CREATE INDEX idx_lane_lemma_map_entry ON lane_lemma_map(entry_id)")
    q.commit()

    words = dict(q.execute("SELECT lemma, COUNT(*) FROM corpus WHERE lemma IN"
                           " (SELECT lemma FROM lane_lemma_map) GROUP BY lemma"))
    by_match, by_words = Counter(), Counter()
    for lemma, (_, _, _, _, match) in links.items():
        by_match[match] += 1
        by_words[match] += words[lemma]
    total, total_words = len(links), sum(words.values())
    linked = sum(1 for v in links.values() if v[2] is not None)
    linked_words = sum(words[l] for l, v in links.items() if v[2] is not None)
    q.close()
    print("lane_lemma_map: %s van %s lemma's met een wortel hebben een ingang (%s van %s woorden, %.1f%%)"
          % (format(linked, ","), format(total, ","), format(linked_words, ","),
             format(total_words, ","), 100 * linked_words / total_words))
    for m in MATCHES:
        if by_match[m]:
            print("  %-13s %5s lemma's %7s woorden" % (m, format(by_match[m], ","), format(by_words[m], ",")))


if __name__ == "__main__":
    main()
