# Sources and provenance

Every row in `quran.db`, and in `lane.db` beside it, derives from one of the
sources below. This file records, for each of them, what it is, where it was
obtained, which edition it represents, under what terms it may be used, and
which script turns it into which table — so that any figure this project
reports can be traced back to a text someone else can obtain and check.

Nothing in the database is authored here. Where this project has made a judgment
of its own — a classification, an inferred root, a matched citation — that is
stated as such in the "Derived, not sourced" section at the end.

---

## 1. Quranic Arabic Corpus — morphology

The text layer and its grammatical annotation.

| | |
|---|---|
| **Work** | Quranic Arabic Corpus, morphological annotation |
| **Version** | 0.4 |
| **Author** | Kais Dukes |
| **Obtained from** | https://corpus.quran.com/download/ |
| **Files in this repo** | `quranic-corpus-morphology-0.4.txt` (as downloaded), `quranic-corpus-arabic.tsv` (same data, converted to TSV by `convert.py`) |
| **Licence** | GNU General Public License |
| **Loaded by** | `to_sqlite.py` → table `corpus`, views `words`, `ayat` |

Supplies: `surah`, `ayah`, `word`, `segment`, the Arabic and Buckwalter forms,
the POS tag, `lemma`, `root` and the morphological features (aspect, voice,
person, gender, number, case, mood, state). 128,219 segment rows.

The Uthmani text of the Quran itself reaches the database only through this
file, as the `form_ar` of each segment; `verses.text_ar` is those forms joined
back together by `add_metadata.py` and is therefore a reconstruction, not an
independently sourced mushaf text.

## 2. Quranic Arabic Corpus — word-by-word English glosses

| | |
|---|---|
| **Work** | Quranic Arabic Corpus, word-by-word English |
| **Author** | Kais Dukes |
| **Obtained from** | https://github.com/Abbas1997/QuranicMorphology, file `Components/wordtranslations.js`, which redistributes the corpus data with its keys unchanged |
| **File in this repo** | `sources/word_glosses_en.tsv` (normalised to TSV; keys and gloss text unaltered) |
| **Licence** | GNU General Public License, as the corpus |
| **Loaded by** | `add_translation.py` → table `word_glosses`, view `words_en` |

77,429 glosses for 77,429 written words. They align exactly because they come
from the same project as the morphology; `add_translation.py` refuses to write
the table if either side has an unmatched row.

**These are glosses, not a translation.** They are deliberately literal and
often bracketed ("(of) Allah", "All praises and thanks"), written to show what
each Arabic word contributes to the sentence. They read poorly as a translation
of the Quran and should not be presented as one. No translation of the Quran is
included in this database.

## 3. Wujuh wa-naza'ir — four classical works

The polysemy layer: which meanings the classical scholars assign to a word, and
at which verses. All four were obtained from the [OpenITI](https://openiti.org)
corpus, which republishes digitizations made by al-Maktaba al-Shamela.

Each entry below gives the OpenITI text identifier. The full path is
`data/<author>/<author>.<work>/<identifier>` inside the century repository named
in the table, e.g.
`https://github.com/OpenITI/0500ah` →
`data/0478IbnMuhammadDamghani/0478IbnMuhammadDamghani.QamusQuran/0478IbnMuhammadDamghani.QamusQuran.ShamAY0034085-ara1`.

| Author | Died | Work | OpenITI repo | Text identifier | File here |
|---|---|---|---|---|---|
| Yahya ibn Sallam al-Taymi | 200 AH | al-Tasarif li-tafsir al-Quran mimma ishtabahat asma'uhu wa-tasarrafat ma'anih | `0200AH` | `Shamela0011783-ara1` | `sources/tasarif.txt` |
| Abu Hilal al-Askari | ≈395 AH | al-Wujuh wa-l-naza'ir | `0400AH` | `Shamela0037586-ara1` | `sources/askari_wujuh_src.txt` |
| al-Husayn ibn Muhammad al-Damaghani | 478 AH | Qamus al-Quran, aw Islah al-wujuh wa-l-naza'ir fi l-Quran al-karim | `0500AH` | `ShamAY0034085-ara1` | `sources/damaghani_qamus.txt` |
| Ibn al-Jawzi | 597 AH | Nuzhat al-a'yun al-nawazir fi 'ilm al-wujuh wa-l-naza'ir | `0600AH` | `Shamela0006334-ara1` | `sources/ibnjawzi_nuzhat.txt` |
| Ibn al-Jawzi (second digitization) | 597 AH | as above, independently typed from a different printed edition | `0600AH` | `JK007134-ara1` | `sources/ibnjawzi_nuzhat_jk.txt` |

Printed editions, where the digitization records them: al-Damaghani is the third
edition, ed. Abd al-Aziz Sayyid al-Ahl, Dar al-Ilm li-l-Malayin, Beirut 1980.
The other files carry OpenITI metadata headers but no edition fields; the
Shamela library identifiers above are what identifies them.

**Parsed by** `parse_tasarif.py`, `parse_askari.py`, `parse_damaghani.py`,
`parse_ibnjawzi.py` → `sources/*_wujuh.json`, then `resolve_citations.py` and
`substantiate_jk.py` → `sources/resolved_citations.json`, then `add_wujuh.py` →
table `wujuh` and `align_senses.py` → table `sense_alignment`.

The second Ibn al-Jawzi digitization is used only by `substantiate_jk.py`: where
one edition's citation is corrupt the other is usually intact, and its verse
reference can be adopted (recorded as `match_status = 'edition_jk'`).

**Why these four and no more.** All 36 OpenITI century repositories (13,364 text
versions) were searched by title and by author for further Quranic wujuh works.
These four are what exists there. Al-Hiri / al-Nisaburi (d. 431 AH), Muqatil ibn
Sulayman's standalone *al-Wujuh wa-l-naza'ir* (d. 150 AH) and Ibn al-Jawzi's
abridgement *Muntakhab Qurrat uyun al-nawazir* are not in OpenITI in any form;
they exist elsewhere only as PDF scans or on sites this project has not drawn
from.

## 4. Icrab — al-Nahhas

The syntactic layer: which word is subject and which predicate, why a word
carries the ending it does, and where the grammarians disagreed.

| | |
|---|---|
| **Author** | Abu Ja'far al-Nahhas, Ahmad ibn Muhammad ibn Isma'il |
| **Died** | 338 AH |
| **Work** | I'rab al-Quran |
| **Obtained from** | OpenITI repo `0350AH`, text `Shamela0023587-ara1` |
| **File in this repo** | `sources/nahhas_irab.txt` |
| **Loaded by** | `parse_irab.py` → table `irab` |

Among the earliest works of the genre still extant, though not the first:
al-Zajjaj (d. 311 AH), under whom al-Nahhas studied, had already treated the
i'rab verse by verse in his *Ma'ani al-Quran wa-i'rabuh*. 4,535 distinct
passages in 5,114 rows -- a passage covering a run of verses is stored once per
verse of the run -- covering 5,108 of the 6,236 verses; al-Nahhas comments where a verse raises a syntactic
question, not on every verse. Each passage is stored whole against its verse:
the reference comes from the header of the passage itself, so no matching was
needed.

Two further i'rab works were located in OpenITI but are not loaded, because
their digitizations do not carry per-verse references: Makki ibn Abi Talib
al-Qaysi (d. 437 AH), *Mushkil i'rab al-Quran* (`0450AH`, `Shamela0005538-ara1`),
whose headers name only the sura; and al-Muntajib al-Hamadhani (d. 643 AH),
*al-Farid fi i'rab al-Quran* (`0650AH`, `Sham19Y0147312-ara1`), which is
organised thematically. Both are parseable with more work.

## 5. Extended Quranic Treebank — syntax

The syntactic layer at token level: which word is the faacil of which verb,
which the mafcul, which the khabar — the analysis the classical icrab works
argue out in prose, as a structure that can be queried.

| | |
|---|---|
| **Work** | Extended Quranic Treebank (EQTB) |
| **Published** | 5 August 2025, DOI [10.1016/j.dib.2025.111940](https://doi.org/10.1016/j.dib.2025.111940) |
| **Obtained from** | https://github.com/NoorBayan/Quranic, file `corpus/Quranic.rar` (also on [Mendeley Data](https://data.mendeley.com/datasets/rk96pn66m4/1)) |
| **File in this repo** | `sources/treebank_eqtb.tsv.gz` |
| **Licence** | MIT |
| **Loaded by** | `parse_treebank.py` → table `syntax` |

The published file holds 51 columns; 14 are kept here — the token identity
needed to join, the relation labels, the head reference and the constituent
label. The morphological columns are deliberately **not** loaded: lemma, root,
POS and features come from the same Quranic Arabic Corpus lineage as section 1,
and loading them again would put two morphology layers in one database. What is
taken is what this database lacks. Values are unaltered; the file was converted
from UTF-16 to UTF-8 and gzipped.

Every one of the 128,219 tokens that corresponds to written text joins a corpus
segment, with nothing unmatched on either side — the treebank uses the corpus'
own (surah:ayah:word:segment) addressing. Beside those it posits 11,157
elements that the grammarians read into the text but which are not written,
6,674 of them the damir mustatir: the implied "you" that is the faacil of *qul*
in 112:1, and so on. Those carry `is_implicit = 1` and no location, since
counting kalimat with and without them gives two different and defensible
totals.

## 6. Reference data with no external source

`add_metadata.py` builds `surahs`, `juz_boundaries`, `hizb_boundaries` and
`verses`. The ayah counts and the verse text are derived from `corpus`. The sura
names, revelation type and revelation order, and the juz and hizb boundaries,
are the standard Hafs values, carried in the script as constants; the ayah
counts derived from the corpus are checked against an independent Hafs reference
list in the same script, and agree exactly.

## 7. Eight riwayat — King Fahd Glorious Quran Printing Complex

The text of eight transmissions, for the comparisons in `riwaya_diff`.

| | |
|---|---|
| **Work** | KFGQPC Uthmanic Data packages: Hafs v0.18 (2021-10-25), Warsh v0.10 (2021-08-05), Qaaloon v0.10, al-Bazzi v0.07, Qunbul v0.07, al-Doori v0.09, al-Soosi v0.09, Shu'ba v0.08 |
| **Publisher** | King Fahd Glorious Quran Printing Complex, al-Madinah al-Munawwarah |
| **Published at** | https://qurancomplex.gov.sa/en/techquran/dev/ |
| **Obtained from** | https://github.com/thetruetruth/quran-data-kfgqpc, a verbatim republication of the complex's own packages |
| **Files in this repo** | `sources/riwaya_hafs.csv`, `riwaya_warsh.csv`, `riwaya_qaloon.csv`, `riwaya_bazzi.csv`, `riwaya_qumbul.csv`, `riwaya_doori.csv`, `riwaya_soosi.csv`, `riwaya_shouba.csv` (as distributed), `sources/riwaya_kfgqpc_release_notes.txt` (the complex's own release notes for Hafs and Warsh, verbatim) |
| **Licence** | none stated for the data — see below |
| **Loaded by** | `compare_riwayat.py` → tables `riwayat`, `riwaya_diff` |

**That the mirror is the genuine package** can be checked without trusting the
mirror. Each narration folder carries the complex's own release note, naming
the version, the date, the changelog and the column specification; the data
files are titled `KFGQPC Uthmanic Hafs v18 Data` and `KFGQPC Uthmanic Warsh
v10 Data` internally. Both notes are reproduced here.

**That the Hafs text is the standard one** was checked against a source this
project already had. Stripping both to their consonantal skeleton and ignoring
word boundaries, the KFGQPC Hafs text and the Quranic Arabic Corpus text of
section 1 agree on 6,234 of 6,236 verses. The two exceptions, 12:39 and 12:41,
are the spelling of صاحبي — dagger alif against written alif, an orthographic
choice of the corpus, not a difference of text.

**On the licence.** The GitHub repository carries no licence file. The data
files carry no copyright or terms notice of any kind. The only explicit
statement the complex attaches to this material is embedded in the *fonts*
that ship beside the data, in the `name` table of the TTF:

> ELECTRONIC END-USER LICENSE AGREEMENT … Copyright (c) 2010 by King Fahd
> Glorious Quran Printing Complex (KFGQPC), AlMadinah AlMunawarrah, Kingdom of
> Saudi Arabia. All Rights Reserved. … Permission is hereby granted, Free of
> Cost, to any person obtaining a copy of this Font accompanying this license,
> the rights to Use, Copy, Distribute, subject to the following conditions:
> 1. The Font Software cannot be Sold, Modified, Altered, Translated, Reverse
> Engineered, Decompiled, Disassembled, Reproduced or Attempted to discover
> the Source Code of this Font in no means. …

(Hafs font: ISBN 978-603-8010-15-0, accession 1430/7278. Warsh font: ISBN
978-603-8010-07-5, accession 1430/7270, copyright 2008.) That agreement says
*Font* throughout; it governs the typeface software, not the text files. The
complex's own terms page for the developer data could not be retrieved when
this was written, so **no licence is claimed for the two CSV files here** — they
are redistributed unmodified, with their origin named, and the release notes
alongside them. Anyone republishing them further should check the complex's
current terms.

The Quranic text itself is not an authored work of the complex. What an edition
can carry is the editorial layer: the orthographic choices, and above all the
`page`, `line_start` and `line_end` columns and the transliterated sura names.
Nothing in `riwaya_diff` uses those columns.

**All eight are here**, in the same format from the same source. Note that the
complex's release notes file al-Bazzi and Qunbul under Abu Amr al-Basri; they
transmit from Ibn Kathir al-Makki, and the `riwayat` table records the
corrected relation.

**What is compared and what is claimed.** All 28 pairs of the eight riwayat
are aligned word by word and classified into usul, notation and farsh by the
same rules; only Hafs-Warsh has also been read by hand, so the other 27 farsh
figures are upper bounds. What blocked the classification at first was not the
rules but the transliteration: the four Maghribi packages write the wasl alif
as a plain alif where Hafs writes the letter alef wasla, and al-Soosi's idghaam
kabir is a systematic feature the rules did not know. Both are modelled now --
al-Doori, the same qiraa from the same qari without that rule, serves as the
control for the idghaam.

One caveat belongs with the farsh column: it depends on which riwaya is on the
left, because the usul rules name a direction and are written with Hafs as the
side looked out from. Hafs-Warsh is 523 farsh one way round and 1,611 the
other. The figure is therefore comparable down a block with the same riwaya on
the left and not outside it; `compare_riwayat.py --reverse` prints the same
table with the sides swapped, and README works the consequences out.

What still sets Hafs-Warsh apart is that its farsh list has also been *read*,
word pair by word pair, with the verdicts in `farsh_review.tsv`. The other nine
carry the rule verdict alone, so their farsh figure is an upper bound. And the
figures are directional: the rules are written with Hafs as the side looked out
from, so putting the other riwaya on the left changes the classification (not
which places differ). See README.md.

## 8. Lane's Arabic–English Lexicon

The lexicon layer: what the classical Arabic lexicographers say a word means,
in Lane's English, under the root it belongs to.

| | |
|---|---|
| **Work** | *An Arabic–English Lexicon, derived from the best and the most copious Eastern sources*, Book I (Book II was never published) |
| **Author** | Edward William Lane (d. 1876); parts 6–8 edited by Stanley Lane-Poole |
| **Edition** | London and Edinburgh: Williams and Norgate, 1863–1893, eight parts paged continuously, 3,064 pages; part 8 ends with the "Supplement to parts VII. and VIII." (pp. 2981–3064) |
| **Digitization** | Perseus Digital Library, Tufts University: TEI XML, licensed Creative Commons Attribution-ShareAlike 3.0 United States |
| **Edition used here** | the Lane's Lexicon project's corrected database, `lexicon.sqlite` of LexiconDatabase **v1.0.9**, its internal metadata reading `xmlversion v1.0-8-ge077468-359` |
| **Obtained from** | https://github.com/laneslexicon/LexiconDatabase, tag `v1.0.9`, file `lexicon.sqlite.zip` (SHA-256 `eff9e0528572a1d2d4bc7097da78d938d6db444b0e99e8f1ef4f010c8ab15463`), which unzips to `lexicon.sqlite` (SHA-256 `a16651d5381bbeccf5e26a58a3be77f36e5225374404117835abef90b791ef49`) |
| **Files in this repo** | `sources/lane_roots.tsv` (its `root` table) and `sources/lane_entries.jsonl.gz` (its `entry` table), both written by `extract_lane.py`, values unaltered |
| **Licence** | the printed work is in the public domain; the Perseus digitization is CC BY-SA 3.0 US; the project's database is distributed under the GNU General Public License v3 |
| **Loaded by** | `parse_lane.py` → `lane.db` (`lane_entries`, `lane_meta`), and `lane_roots`, `lane_root_map` in `quran.db`; `link_lane_lemmas.py` → `lane_lemma_map` in `quran.db` |

**Why this edition and not the Perseus TEI itself.** The Perseus site
disallows automated fetching, and Perseus' own GitHub repository of lexica
holds only the Greek and Latin ones. The TEI is available
twice over: republished by the Alpheios project
(https://github.com/alpheios-project/lan, Perseus' XML with Alpheios'
corrections, CC BY-SA 3.0 US) and corrected and restructured by the Lane's
Lexicon project. The two were compared once, entry by entry on Perseus' node
ids, and the second is the better text:

- *Roots.* Leaving aside combined headings ("فغو and فغى"), the Lane's Lexicon
  edition files 920 entries under a different root than the Perseus TEI does,
  643 of them in the Supplement, where the TEI's root headings run out of step
  with the entries. Read in a sample of thirty, and six more picked out as
  suspicious, the edition was right every time: يَافُوخٌ under يفخ, قَاتِلٌ
  under قتل, قَالَ under قول where the TEI has قوم.
- *Entries without an id.* The TEI has 3,327 entries without a node id, most
  of them one-line verb forms ("see 1"). The edition gives 3,020 entries the
  id of the entry before them with a suffix (`n17368-1`), and drops the
  "See Supplement" pointers (below).

**What was left out of the extract.** The `entry` table's `perseusxml` (59 MB,
each entry in Perseus' original Buckwalter-style transliteration, where `xml`
has Arabic script) and `datasource` (1 on every row);
the `root` table's `xml`, which holds only the name of the Perseus file a root
came from, and its `datasource`; and the tables `xref` (an index of every
Arabic word in the text), `links` (the project's resolution of
cross-references), `pos`, `alternate`, `itype` and `lexicon`, the last a
single row of version metadata recorded in the table above.

**What was checked, and what it showed.**

- *Pages.* The start page that `parse_lane.py` derives from the page breaks
  agrees with the page breaks of the Perseus TEI for 44,445 of the 45,098
  entries that could be compared (98.6%). The other 653 are one to five pages
  early, never late: they sit in runs where the edition lost a page break. The
  edition's own root pages agree with the TEI for 2,878 roots and disagree for
  2,167, which is why `lane_roots.page` is taken from the entries instead.
- *"See Supplement".* In the Perseus TEI, 199 main-text headings, from qaf on,
  say nothing but "See Supplement", many of them for a run of roots at once
  ("قوع قوف قول قوم قوى"). The edition drops these pointers. A root in such a
  run links to its Supplement article where the Supplement has one; 12 of the
  17 corpus roots without an article are in such a run and not in the
  Supplement, and `lane_root_review.tsv` names the run for each.
- *Word order in rebuilt phrases.* Where Lane marks a word inside an Arabic
  phrase with an arrow, the edition replaced the arrow with a link and
  reordered the phrase: Perseus has the rest of the phrase first and the
  arrowed part after it, which is the order of the printed line in some places
  and reading order in others. `python3 analyses.py lane` counts these and
  checks the ones that quote the Quran against the mushaf, on the consonantal
  skeleton.

The figures in the first three items come from a one-off comparison with the
Alpheios TEI, which is not in this repository; the fourth is reproduced by
`analyses.py` from the files that are.

## 9. Four books of i'rab — the function of the waw

Read, not loaded. The database holds no text of these books, only the function
each of them gives to the waws in `waw_review.tsv`, one column per book.

| Column | Work | Author | Edition |
|---|---|---|---|
| `safi` | *al-Jadwal fi i'rab al-Quran wa-sarfihi wa-bayanih* | Mahmud Safi | Damascus: Dar al-Rashid, and Beirut: Mu'assasat al-Iman, 3rd ed., 1416 AH / 1995, 16 vols |
| `darwish` | *I'rab al-Quran wa-bayanuh* | Muhyi al-Din al-Darwish (d. 1403 AH) | Homs: Dar al-Irshad, 4th ed., 1415 AH, 10 vols |
| `daas` | *I'rab al-Quran al-karim* | Ahmad 'Ubayd al-Da''as, Ahmad Muhammad Humaydan and Isma'il Mahmud al-Qasim | Damascus: Dar al-Munir and Dar al-Farabi, 1st ed., 1425 AH |
| `muyassar` | *al-I'rab al-muyassar* | not named where the text was obtained | not named there |

| | |
|---|---|
| **Obtained from** | the JSON files of https://github.com/spa5k/tafsir_api, commit `311a038`, directories `al-jadwal-fi-i-rab-al-quran`, `i-rab-al-quran-li-al-darwish`, `alrab-al-quran-li-da-as` and `al-i-rab-al-muyassar`, which take them from Tarteel's Quranic Universal Library |
| **Editions according to** | al-Maktaba al-Shamila: https://shamela.ws/book/22916, https://shamela.ws/book/2163 and https://shamela.ws/book/23584 |
| **File in this repo** | `waw_review.tsv`, written while reading |
| **Loaded by** | `add_wazifa.py` → `corpus.wazifa` |

Why these four: they parse every verse, where the older works comment on the
verses that raise a question. They are modern, and they are not four independent
opinions. *Al-I'rab al-muyassar* repeats al-Darwish in many verses nearly word
for word, so a majority of three can be two.

The column `reden` names older works where they were looked up. It also marks the
places where the corpus stands against the count of the four. Named are al-Naḥḥās (the
table `irab`), al-Zamakhsharī (d. 538 AH), *al-Kashshaf*; al-ʿUkbarī (d. 616 AH),
*al-Tibyan fi i'rab al-Quran*; al-Samīn al-Ḥalabī (d. 756 AH), *al-Durr
al-masun*; al-Ālūsī (d. 1270 AH), *Ruh al-ma'ani*; and Ibn ʿĀshūr (d. 1393 AH),
*al-Tahrir wa-l-tanwir*. The numbers are volume and page of the printed editions
that the OpenITI texts follow (`Shamela0023627`, `Shamela0022928`,
`Shamela0009057`, `Shamela0022835` and `Shamela0009776`).

The rules come from Ibn Hisham (d. 761 AH), *Mughni al-labib* (ed. Mazin
al-Mubarak and Muhammad 'Ali Hamd Allah, Damascus: Dar al-Fikr, 6th ed., 1985):
the waw after a question hamza is 'atf for Sibawayhi and most grammarians
(p. 22); before a noun, the waw of accompaniment is certain nowhere in the Quran
(p. 471); a waw that follows an oath is 'atf, not an oath of its own, and the
redundant waw is upheld by the Kufans, al-Akhfash and others (p. 473).

---

## Licences

The Quranic Arabic Corpus is GPL-licensed, which covers both the morphology and
the word glosses. Lane's Lexicon comes as a GPL v3 database built on a CC BY-SA
3.0 US digitization of a public-domain book; Perseus asks, beyond the licence,
that modifications to its XML be offered back to it. The OpenITI corpus is openly licensed for scholarly use and
its texts are digitizations of printed editions of works long in the public
domain. The four books of section 9 are modern: this repository holds the
functions they give, and none of their text. This repository redistributes the source texts unmodified under
`sources/`, except where a file is noted above as normalised, in which case the
normalisation is described and the keys and content are unaltered.

The website in `site/` ships five third-party typefaces, for the menu that
picks the Arabic typeface, all in `site/static/fonts/` with their terms beside
them:

| Typeface | File | Obtained from | Licence |
|---|---|---|---|
| Amiri Quran (default) | `amiri-quran-arabic-400-normal.woff2` | Fontsource 5.3.1 (`@fontsource/amiri-quran`), Arabic subset | SIL OFL 1.1, `OFL-Amiri.txt` |
| Amiri | `amiri-arabic-400-normal.woff2` | Fontsource 5.3.1 (`@fontsource/amiri`), Arabic subset | SIL OFL 1.1, `OFL-Amiri.txt` (the same text, same authors) |
| Scheherazade New | `scheherazade-new-arabic-400-normal.woff2` | Fontsource 5.3.1 (`@fontsource/scheherazade-new`), Arabic subset | SIL OFL 1.1, `OFL-Scheherazade-New.txt` |
| Noto Naskh Arabic | `noto-naskh-arabic-arabic-400-normal.woff2` | Fontsource 5.3.1 (`@fontsource/noto-naskh-arabic`), Arabic subset | SIL OFL 1.1, `OFL-Noto-Naskh-Arabic.txt` |
| KFGQPC HAFS Uthmanic Script v0.18 | `kfgqpc-hafs.18.ttf` | `hafs/font/hafs.18.ttf` of the mirror named in section 7 (commit `281dbbe`), SHA-256 `a0636e68…cbec3a` | the complex's own end-user agreement, `KFGQPC-Hafs-LICENSE.txt` |

The KFGQPC agreement (quoted in section 7) allows use, copying and
distribution free of cost, but not modification. So that file is shipped
exactly as the complex distributes it: a TrueType file, not subset and not
converted to WOFF2, which makes it the largest of the five (237 KB). A
browser only downloads it for a reader who picks it.

## Derived, not sourced

The following exist in the database because this project computed them, not
because a source states them. Each is reproducible from the scripts named.

| What | How | Where |
|---|---|---|
| `corpus.kalima_type` | the corpus POS tag mapped to the classical ism / fi'l / harf classes, with interrogative and conditional words reclassified as asma' per (lemma, tag) | `add_kalima_type.py` |
| `corpus.wazifa` | the classical function name for each POS tag (37 mappings); for the waws in `waw_review.tsv`, the function most of the four books of section 9 give | `add_wazifa.py`, `waw_review.tsv` |
| pronoun `lemma` values | the corpus leaves the dama'ir unlemmatised; each is assigned the canonical detached pronoun of its person-gender-number cell | `add_damair_lemmas.py` |
| `wujuh.surah` / `ayah` | the works cite a fragment and often a sura name; the verse is found by matching the fragment against the corpus text through several tiers, each recorded in `match_status` | `resolve_citations.py` |
| `wujuh.root_ar` | inferred from the verses an entry cites: the root occurring in most of them whose letters match the headword, stored only when that test is passed | `add_wujuh.py` |
| `wujuh.word` / `corpus_id` | the token within the cited verse that carries the entry's root and falls inside the quoted span | `add_wujuh.py` |
| `wujuh.confidence` | derived from `match_status` and the number of candidate verses for that citation | `add_wujuh.py` |
| `sense_alignment.canonical_id` | senses of one root clustered across works on gloss similarity and shared cited verses | `align_senses.py` |
| `riwaya_diff.translit_a` / `translit_b` | a phonemic transliteration of each word, so that two mushaf orthographies can be compared on what they say rather than on how they spell it | `riwaya_translit.py` |
| `riwaya_diff.class` / `kind` | which rule of recitation or of notation explains a difference, and therefore whether it is usul, notation or farsh; no source states this classification | `compare_riwayat.py` |
| `riwayat.qari_*` | which reader each transmitter transmits from, and the death dates; standard reference data, corrected against the complex's own release notes | `compare_riwayat.py` |
| `lane_root_map` | which Lane article treats which corpus root: four spelling rules, a rule that follows an article saying only "See X" to X, and a reviewed list for the roots they leave over, with `match` recording which | `parse_lane.py`, `lane_root_review.tsv` |
| `lane_lemma_map` | which entry of an article treats which corpus lemma: rules that compare the corpus' spelling with Lane's headwords and with the words he lists in an entry, the verb's form for a verb, and a reviewed list where two entries fit or a rule was found wrong, with `match` recording which | `link_lane_lemmas.py`, `lane_lemma_review.tsv` |
| `lane_roots.page`, `page_end`; `lane_entries.page`, `page_end` | the pages of the print, from the page breaks inside the entries; the source's own page columns are not used for this | `parse_lane.py` |
| `lane_entries.text` | the TEI of each entry rendered as plain text: the arrow restored before a cross-referenced word, the aorist vowel written as Lane prints it, verse lines joined with ` / `, the digitizers' notes in braces | `parse_lane.py` |
| `lane_entries.seq`, `rebuilt_phrases` | the order of the print, and the count of phrases the edition rebuilt around an arrowed word | `parse_lane.py` |

Two consequences worth stating plainly. First, a `wujuh` row asserts that a
named scholar assigned a meaning and cited a verse; that a given verse is the
one cited is this project's matching, not the scholar's statement, which is why
every row carries its evidence tier. Second, the wujuh layer covers the verses
the authors themselves cite — about 17% of the occurrences of the roots
concerned — and says nothing about the rest.
