# Quran analysis database

A SQLite database for querying the Quran morphologically, grammatically and
semantically from one place.

It combines four layers:

1. **The Quranic Arabic Corpus** (morphology v0.4): one row per morphological
   segment of the Quran — 128,219 segments, 77,429 written words, 6,236 verses,
   114 suras, 1,642 roots, 4,844 lemmas.
2. **Classical grammar annotation** (*nahw*): two derived columns that restate the
   corpus tags in the categories classical Arabic grammar actually uses —
   `kalima_type` (ism / fiil / harf) and `wazifa` (the function name of a
   particle or of a noun in a functional role).
3. **A wujuh layer** (polysemy): 12,344 rows linking numbered senses from four
   classical *wujuh wa-naza'ir* works — spanning four centuries, from 200 to
   597 AH — to the verses their authors cite as evidence for each sense, and,
   where it can be established, to the individual word in that verse.
4. **A sense alignment**: 5,043 of those senses grouped into 3,306 canonical
   senses that run across the works, so "which reading does the whole tradition
   carry, and which belongs to one author" becomes a query.

Alongside them sit reference tables for suras, verses, ajza' and ahzab.

Beside `quran.db` sits a second database, `lane.db`: the whole of Lane's
*Arabic–English Lexicon*, 47,919 entries under 5,160 root articles, with
three small tables in `quran.db` saying which article belongs to which corpus
root, and which entry to which lemma.
It is a file of its own only because the two together would pass GitHub's
limit of 100 MiB per file; see *Lane's Lexicon* under Schema.

Everything the pipeline runs is plain Python 3 (standard library only) and
SQLite: `quran.db`, and `lane.db` beside it. Two files at the root are
outside that:
`quran_analysis.ipynb`, an exploratory notebook from before the schema
settled, which needs pandas/numpy/matplotlib and is in no pipeline step;
and `unrar-0.4-py3-none-any.whl`, a third-party wheel nothing in the repo
references. Neither is needed to build or query the database. The film in
`video/` is drawn with node, playwright and ffmpeg; the part of
`sarf_video.py` that reads the database is standard library like the rest.
The website in `site/` needs one package more, a Markdown renderer, and only
for the site (see *The website* below).

## Quick start

`quran.db` is committed, so no build is needed to query it:

```sh
python3 query.py "SELECT text_ar FROM verses WHERE surah = 1"
```

`query.py` is a thin wrapper that prints results with right-to-left marks so
Arabic renders correctly in a terminal. Any SQLite client works equally well.

`lane.db` is committed as well. `query.py` attaches it as `lane`, so its
tables read as `lane.lane_entries` and `lane.lane_meta`; in another client,
run `ATTACH 'lane.db' AS lane;` first.

### Example queries

Every query below was run against the committed `quran.db`; the output is what
it returns.

**1. The most frequent roots, with how many distinct lemmas each spawns.**

```sql
SELECT root_ar, COUNT(*) AS segments, COUNT(DISTINCT lemma) AS lemmas
FROM corpus
WHERE root_ar IS NOT NULL
GROUP BY root_ar
ORDER BY segments DESC
LIMIT 5;
```

```
اله   2851   3
قول   1722   6
كون   1390   3
ربب    980   4
امن    879  17
```

`اله` and `امن` are ء-ل-ه and ء-م-ن: the corpus writes a hamza that is a root
letter as alif, and the database keeps that spelling (see *The hamza in
`root` and `root_ar`* under the `corpus` table).

**2. One written form, seven different words.** `maa` (مَا) is spelled the same
everywhere; `kalima_type` + `wazifa` separate the relative pronoun from the
negator, the *masdariyya*, the redundant *maa*, and so on.

```sql
SELECT kalima_type, wazifa, COUNT(*) AS n
FROM corpus
WHERE lemma_ar = 'مَا'
GROUP BY kalima_type, wazifa
ORDER BY n DESC;
```

```
ism    mawsulah        1476
harf   nafiyah          705
harf   kaffah           162
ism    istifhamiyyah     95
harf   masdariyyah       83
ism    shartiyyah        23
harf   zaidah            21
```

**3. Which senses the classical authors give a root, and how many cited verses
attest each.** Filtering on `confidence = 'high'` keeps only the citations whose
words were actually found, in exactly one verse.

```sql
SELECT work, sense_nr, gloss, COUNT(DISTINCT surah || ':' || ayah) AS verses
FROM wujuh
WHERE root_ar = 'هدي' AND confidence = 'high'
GROUP BY work, sense_nr, gloss
ORDER BY work, sense_nr
LIMIT 6;
```

```
askari   1   البيان     2      (explanation)
askari   2   الطريق     1      (the road)
askari   3   اللطف      1      (divine kindness)
askari   4   الإيمان    1      (faith)
askari   5   الهادي     3      (the guide)
askari   6   الدعاء     4      (calling, summoning)
```

**4. Read the cited verses, and see which word of the verse the sense is
about.** `form_ar` is the written word the wajh attaches to; `verses.text_ar`
holds the repaired verse text.

```sql
SELECT DISTINCT w.sense_nr, w.gloss, w.form_ar, w.surah, w.ayah, v.text_ar
FROM wujuh w
JOIN verses v ON v.surah = w.surah AND v.ayah = w.ayah
WHERE w.work = 'ibnsallam' AND w.root_ar = 'هدي'
  AND w.confidence = 'high' AND w.corpus_id IS NOT NULL
ORDER BY w.sense_nr, w.surah, w.ayah
LIMIT 4;
```

```
1  بيانا  يَهْدِ         7:100   أَوَلَمْ يَهْدِ لِلَّذِينَ يَرِثُونَ ٱلْأَرْضَ …
1  بيانا  يَهْدِ        20:128   أَفَلَمْ يَهْدِ لَهُمْ كَمْ أَهْلَكْنَا قَبْلَهُم …
1  بيانا  هُدًى         31:5    أُو۟لَٰٓئِكَ عَلَىٰ هُدًى مِّن رَّبِّهِمْ …
1  بيانا  فَهَدَيْنَٰهُمْ  41:17   وَأَمَّا ثَمُودُ فَهَدَيْنَٰهُمْ فَٱسْتَحَبُّوا۟ ٱلْعَمَىٰ …
```

**5. The same wajh across four centuries.** `sense_alignment` gives senses that
match across works one `canonical_id`, so the sense numbering of the individual
authors no longer hides the agreement.

```sql
SELECT canonical_id, canonical_gloss, n_works,
       GROUP_CONCAT(work || ' #' || sense_nr, ', ') AS per_work
FROM sense_alignment
WHERE root_ar = 'هدي' AND n_works = 4
GROUP BY canonical_id, canonical_gloss, n_works
ORDER BY canonical_id
LIMIT 5;
```

```
3070  البيان                             4  ibnsallam #1, damaghani #1, ibnjawzi #1, askari #1
3071  الهدى دين الإسلام                  4  ibnsallam #2, damaghani #2, ibnjawzi #2, askari #9
3072  الإيمان                            4  ibnsallam #3, damaghani #3, ibnjawzi #3, askari #4
3075  الهدى أمر محمد صلى الله عليه وسلم  4  ibnsallam #6, damaghani #8, ibnjawzi #7, askari #8
3083  الإلهام                            4  ibnsallam #17, damaghani #16, ibnjawzi #12, askari #12
```

**6. How much of the wujuh layer is evidence and how much is a candidate list.**

```sql
SELECT confidence, COUNT(*) AS rows,
       COUNT(DISTINCT work || '/' || headword || '/' || sense_nr) AS senses,
       COUNT(DISTINCT surah || ':' || ayah) AS verses
FROM wujuh
GROUP BY confidence
ORDER BY rows DESC;
```

```
high      9242   4729   3008
low       2622    483   1404
medium     480    323    367
```

**7. Join the corpus to the sura metadata.**

```sql
SELECT s.number, s.name_en, s.revelation_type, COUNT(*) AS segments
FROM corpus c
JOIN surahs s ON s.number = c.surah
WHERE c.root_ar = 'صبر'
GROUP BY s.number
ORDER BY segments DESC
LIMIT 5;
```

```
 2  Al-Baqara    medinan   9
18  Al-Kahf      meccan    8
 3  Aal-Imran    medinan   8
16  An-Nahl      meccan    7
 8  Al-Anfal     medinan   5
```

**8. Verses and words per juz.**

```sql
SELECT juz, COUNT(*) AS verses, SUM(word_count) AS words
FROM verses
GROUP BY juz
ORDER BY juz
LIMIT 3;
```

```
1  148  2522
2  111  2578
3  125  2607
```

**9. What Lane says under a root, and on which page of the print to find it.**
`lane_root_map` names the article for a corpus root; `lane.lane_entries` holds
its entries in the order Lane prints them, verbs first by conjugation.

```sql
SELECT e.page, e.itype, e.headword, substr(e.text, 1, 46) AS text
FROM lane_root_map m
JOIN lane.lane_entries e ON e.lane_id = m.lane_id
WHERE m.root_ar = 'زبر'
ORDER BY e.seq
LIMIT 4;
```

```
1210  1  زَبَرَ   (A, TA,) [aor. ـُ, and perhaps ـِ also,] inf.
1210  2  زَبَّرَ  see 1, in two places.
1210  4  ازبر    He (a man, TA) was, or became, large in body.
1210  5  تزبّر   He (a man) quaked, or trembled, by reason of a
```

**10. Every root of a sura, and where Lane treats it.** `match` is the rule
that linked the corpus root to Lane's heading. Two of these articles stand in
the Supplement, because for قول and كون Lane's main text says only "See
Supplement".

```sql
SELECT c.ayah, c.word, c.root_ar, r.heading, r.page, m.match
FROM corpus c
JOIN lane_root_map m ON m.root_ar = c.root_ar
JOIN lane_roots r ON r.lane_id = m.lane_id
WHERE c.surah = 112
ORDER BY c.ayah, c.word;
```

```
1  1  قول  قول  2994  exact
1  3  اله  اله    82  exact
1  4  احد  احد    26  exact
2  1  اله  اله    82  exact
2  2  صمد  صمد  1726  exact
3  2  ولد  ولد  2966  exact
3  4  ولد  ولد  2966  exact
4  2  كون  كون  3004  exact
4  4  كفا  كفأ  2617  exact
4  5  احد  احد    26  exact
```

**11. The entry Lane writes on each word of a verse.** `lane_lemma_map` goes
one step below the root: it names the entry of the article that treats the
word's lemma, and `match` says how it was found. كُفُو is Hafs' كُفُوًا, with
a waw for the hamza of كُفُؤًا, which no rule can match with Lane's spelling;
`lane_lemma_review.tsv` links it by hand.

```sql
SELECT c.ayah, c.word, m.lemma_ar, e.headword, e.page, m.match
FROM corpus c
JOIN lane_lemma_map m ON m.lemma = c.lemma
JOIN lane.lane_entries e ON e.id = m.entry_id
WHERE c.surah = 112
ORDER BY c.ayah, c.word;
```

```
1  1  قَالَ   قَالَ   2994  verb_form
1  3  ٱللَّه  اللّٰهُ    83  vowels
1  4  أَحَد   أَحَدٌ     27  headword
2  1  ٱللَّه  اللّٰهُ    83  vowels
2  2  صَّمَد   صَمَدٌ   1727  headword
3  2  وَلَدَ   وَلَدَتْ  2966  verb_form
3  4  وَلَدَ   وَلَدَتْ  2966  verb_form
4  2  كَانَ   كَانَ   3004  verb_form
4  4  كُفُو   كَفَآءٌ  2618  review
4  5  أَحَد   أَحَدٌ     27  headword
```

### Building the database

`build.py` is the canonical runner: it executes every step in order, stops at
the first failure, and never leaves you without a database — the existing
`quran.db` is parked as `quran.db.tmp` for the duration of a full rebuild and
restored if anything goes wrong, with the half-built file kept as
`quran.db.bak`.

```sh
python3 build.py                       # full rebuild from the corpus TSV
python3 build.py --keep                # keep quran.db, re-run the migrations
python3 build.py --from add_wujuh.py   # restart at a step (the parsers are slow)
python3 build.py --list                # print the pipeline order and exit
```

A full run takes about six minutes, and one step is nearly all of it:
`compare_riwayat.py` aligns 28 pairs word by word and takes 4.9 of the 6.1.
Nothing else costs more than twenty seconds. Every step except `to_sqlite.py`
is idempotent, which is what `--keep` exploits. The last step is `validate.py`,
which runs its checks over the finished database (see *Data quality* below) and
can also be run on its own:

```sh
python3 validate.py                    # validate ./quran.db
python3 validate.py --sample 0         # spot check every citation, not a sample
```

That the pipeline actually runs is not taken on trust. A full rebuild from the
TSV was run on 18 September 2026 and reproduces the committed `quran.db`
exactly: all twelve tables identical row for row, compared on a hash of every
column of every row in sorted order. It had to be fixed first —
`add_damair_lemmas.py` ended in a `NameError` and stopped the pipeline at step
3 of 20, so the seventeen steps after it were unreachable from a clean build.

`convert.py` regenerates `quranic-corpus-arabic.tsv` from the raw corpus file
(`quranic-corpus-morphology-0.4.txt`); both files are committed, so this is only
needed if you change the conversion. `app.py` is an optional Streamlit dashboard
and needs `streamlit` and `pandas`.

### The website

`site/build_site.py` turns the repository into a static website, in Dutch
like the books: every document in it — the books, the findings, this README —
and a page for every sura, verse, root and lemma. A verse page holds every layer the
database has for that verse: the words with their glosses, the morphology and
the treebank relations, the entry Lane's Lexicon gives each word's lemma, the
wujuh citations, the riwaya differences against Hafs and al-Nahhas' i'rab. Its
wujuh table holds the citations whose root a word of the verse carries; one
that lands on the verse without it (`root_absent`) is named below the table,
with the verse its word stands in when the quote runs on into it, and a
candidate verse without the root is left out. A
root page holds the root's lemmas, where they stand, its wujuh, and Lane's
article on it, each entry folded under an anchor of its own: `#lane-` and the
Perseus node id, so `wortel/ss-m-d/#lane-n24896` is the entry صَمَدٌ, which
the verse pages link to. A lemma page lists every verse the lemma stands
in, with the words that carry it marked, and a filter on verse or word; the
lemmas on the verse and root pages, and in the search, lead to it. Its address
is the lemma's consonants, named as in a root's (`lemma/q-a-l/` is قَالَ), with
a number when two lemmas share them.

It reads `quran.db` and `lane.db` read-only (without
`lane.db` it builds the site without Lane) and writes about 12,900 pages to
`_site/`, which is not committed. Search runs in the browser, on an index the
build writes alongside. A switch in the header picks the theme, light, dark or
the system's, and the browser keeps the choice; without script a page follows
the system. A menu beside it picks the Arabic typeface: Amiri Quran (the
default), KFGQPC Hafs, Amiri, Scheherazade New, Noto Naskh Arabic, or whatever
the device has. That choice is kept the same way, and a page only downloads the
face it shows.

```sh
pip install -r site/requirements.txt   # markdown-it-py, for the site only
python3 site/build_site.py --serve     # build, then serve on localhost:8000
python3 site/build_site.py --check     # build, then check every link and anchor
```

A build takes about ten seconds, the check another fifteen. The workflow
`.github/workflows/site.yml` builds and checks the site on every pull
request and publishes it on GitHub Pages from `main`.

## Concepts, for readers without Arabic

**Root vs lemma vs segment.** A *root* is an abstract sequence of (usually three)
consonants carrying a semantic field: ك-ت-ب has to do with writing. A *lemma* is a
concrete dictionary word formed from that root (kitab "book", kataba "he wrote").
A *segment* is the smallest grammatical unit: Arabic writes prefixes and suffixes
attached to the stem, so the single written word لَهُمْ is two segments — the
preposition لَ and the pronoun هُمْ. Classical grammar calls such a unit a
*kalima*, which is why the corpus segment, not the written word, is the row here.

**Ism, fiil, harf.** Classical grammar divides every kalima into exactly three
classes: *ism* (noun-like: nouns, adjectives, pronouns, demonstratives,
adverbs of time and place), *fiil* (verb), *harf* (particle — anything that has
meaning only in combination, like prepositions and conjunctions). The corpus'
finer part-of-speech tags map onto this three-way split, with a few corrections
where the corpus tags an interrogative or conditional word as a particle while
classical grammar counts it as an ism.

**Wazifa.** The "job" a word does in the sentence: the same written particle can
be a negator (*nafiyah*), a subordinator (*masdariyyah*), or redundant
(*zaidah*). A word in the classical sense is uniquely identified by
(lemma, kalima_type, wazifa), not by spelling.

**Wujuh wa-naza'ir.** A classical genre of Quranic lexicography: a *wajh*
(plural *wujuh*) is one of the distinct meanings a single Quranic word carries in
different places, and each is documented by quoting verses in which the word
carries that meaning. Ibn Sallam lists *huda* as *bayan* "explanation" in one
verse, as *din al-islam* "the religion of Islam" in another, as *al-Qur'an* in a
third, and so on through seventeen senses. The `wujuh` table turns those lists
into rows: sense number, gloss, the quoted fragment, and the verse (and where
possible the word) it points at.

## Schema

### Table `corpus` — 128,219 rows, one per morphological segment

| Column | Meaning |
|---|---|
| `id` | surrogate key |
| `surah`, `ayah`, `word`, `segment` | position: sura, verse, written word, segment within the word |
| `form_bw`, `form_ar` | the segment as written, in Buckwalter transliteration and in Arabic script |
| `tag` | corpus part-of-speech tag, present on every segment (45 values: `N`, `PRON`, `V`, `P`, `CONJ`, `DET`, …) |
| `segment_type` | `PREFIX` (28,670), `STEM` (77,915), `SUFFIX` (21,634) |
| `pos` | part of speech; filled on stems only, NULL on prefixes and suffixes |
| `lemma`, `lemma_ar` | dictionary form, Buckwalter and Arabic. `lemma_ar` carries the same unmapped markers as `form_ar` in 156 rows (35 lemmas), and the corpus' homograph index digit besides — `EalaY~2` stays `عَلَى2`, so grouping on `lemma_ar` splits that lemma in two |
| `root`, `root_ar` | root, Buckwalter and Arabic; NULL where the corpus gives none — every particle, and the loan names it treats as unanalysable |
| `aspect` | `PERF`, `IMPF`, `IMPV` |
| `verb_form` | derived verb form `II`–`XII`; NULL for form I |
| `voice` | `ACT`, `PASS` (marked only where the corpus disambiguates) |
| `derivation` | `PCPL` (participle), `VN` (verbal noun) |
| `person`, `gender`, `number` | `1`/`2`/`3`, `M`/`F`, `S`/`D`/`P` |
| `case` | `NOM`, `ACC`, `GEN` (quoted in SQL: `"case"`) |
| `mood` | `SUBJ`, `JUS` |
| `state` | `INDEF` |
| `prefix` | raw corpus prefix string, e.g. `Al+`, `w:CONJ+`, `bi+` |
| `suffix_pron` | person-gender-number of an attached pronoun, e.g. `3MS`, `2MP` |
| `special` | corpus `SP:` value: `<in~`, `kaAn`, `kaAd` |
| `kalima_type` | **added**: classical word class (below) |
| `wazifa` | **added**: classical function name (below) |

`add_damair_lemmas.py` also fills `lemma`/`lemma_ar` for personal pronouns, which
the corpus leaves empty: all 24,685 pronoun segments — detached, possessive
suffix or verbal subject suffix — are lemmatized to the canonical detached
pronoun of their person-gender-number cell, the way English "him"/"his"
lemmatize to "he".

**The hamza in `root` and `root_ar`.** The corpus writes a hamza that is a
root letter as an alif — `A` in Buckwalter, ا in Arabic — so the root of
أَمِنَ is `امن`, of سَأَلَ `سال`, of قَرَأَ `قرا`. That holds for 134 roots; one
more, `هات` (هَاتُوا, "bring"), has an alif that really is the long ā of the
word. Both columns keep the corpus spelling, because `wujuh.root_ar` and
`lane_root_map` join on it and the website names its root pages after `root`
(`wortel/a-m-n/`), so a query asks for `root_ar = 'امن'`. Everything that shows
a root to a reader writes the hamza as ء instead — ءمن, سءل, قرء: the books,
`BEVINDINGEN.md` and `OBSERVATIES.md`, the tables the scripts print for them,
and the website, whose search finds a root typed either way. All of them go
through `hamza_root()` in `root_letters.py`, and `validate.py` checks that no
document writes a hamza root with an alif outside code.

Proper names are *not* generally rootless: of the 3,911 `PN` segments, 3,016
(77%) carry a root, because most of them are ordinary Arabic words used as names
(`صبر`, `حمد`). It is the *lemma* inventory where they thin out — only 30 of the
107 distinct PN lemmas have a root, the other 77 being the frequent non-Arabic
names (مُوسَىٰ, إِبْرَاهِيم, فِرْعَوْن).

#### `kalima_type`

| Value | Count | Meaning |
|---|---|---|
| `ism` | 62,747 | noun-like: `N`, `PN`, `ADJ`, `IMPN`, `PRON`, `DEM`, `REL`, `T`, `LOC`, plus interrogative/conditional words that the corpus tags as particles |
| `harf` | 46,086 | particle: everything not ism, fiil or muqatta'at |
| `fiil` | 19,356 | verb (`V`) |
| `muqattaat` | 30 | the disconnected sura-initial letters (`INL`), which fit none of the three classes |

The corrections are made per (lemma, tag) pair and move 583 segments from harf
to ism: 346 tagged `INTG` (interrogative) and 237 tagged `COND` (conditional).

#### `wazifa`

NULL on content words (nouns, verbs, adjectives, pronouns, proper names,
demonstratives, muqatta'at) — 76,140 segments. The other 37 values follow the
corpus tag one-to-one, which the corpus annotators assigned in context, so the
label reflects the actual use in that verse. Only the waw has been read again in
other books, see below the list:

`jarr` (preposition, 13,012) · `atf` (coordinating conjunction, 9,492) ·
`tarif` (definite article, 8,377) · `mawsulah` (relative, 3,575) ·
`istinafiyyah` (resumptive, 2,921) · `nafiyah` (negation, 2,688) ·
`nasikhah` (inna and its sisters, 2,283) · `tawkid` (emphatic, 1,244) ·
`zarf_zaman` / `zarf_makan` (adverb of time / place, 1,166 / 669) ·
`shartiyyah` (conditional, 1,049) · `istifhamiyyah` (interrogative, 946) ·
`masdariyyah` (subordinating, 684) · `hasr` (restrictive, 558) ·
`tahqiq` (certainty *qad*, 414) · `nida` (vocative, 376) ·
`jawab_shart` (apodosis *fa*, 350) · `nahiyah` (prohibitive, 332) ·
`taliliyyah` (purpose *lam*, 319) · `haliyyah` (circumstantial *waw*, 307) ·
`zaidah` (redundant, 177) · `kaffah` (preventive *maa*, 162) ·
`istiqbal` (future marker, 161) · `idrab` (retraction *bal*, 122) ·
`istithnaiyyah` (exceptive *illa*, 104) · `ibtidaiyyah` (inceptive, 90) ·
`sababiyyah` (causal *fa*, 88) · `amr` (imperative *lam*, 78) ·
`tafsiliyyah` (detailing *amma*, 66) · `istidrak` (amendment *lakin*, 65) ·
`mufassirah` (explicative *an*, 47) · `jawab` (answer particle, 40) ·
`tahdid` (exhortation, 40) · `fujaiyyah` (surprise *idha*, 35) ·
`zajr` (aversion *kalla*, 33) · `taswiyah` (equalizing hamza, 6) ·
`maiyyah` (*waw* of accompaniment, 3).

**The function of the waw.** وَ couples (`atf`), opens a new sentence
(`istinafiyyah`) or a clause of circumstance (`haliyyah`), opens an oath
(`jarr`), stands for "together with" (`maiyyah`), or adds emphasis without
coupling anything (`zaidah`). Which of these it is, the grammarians discuss verse
by verse, and in places the corpus stands alone.
`waw_review.tsv` holds the 130 waws that were read one by one in four complete
books of i'rab (`SOURCES.md`, section 9): a row has the function each book
gives, the verdict, and where needed the reason. The function most of the books
give wins, if at least two do; a second possibility in a book counts for less
than its first, and a parenthetical waw (*i'tirad*) counts as `istinafiyyah`.
Where the books do not settle it, the corpus' own label stays. At three places it
stays although the count goes the other way, because older grammarians weigh
against the four; the file says so and why. `wazifa` differs from the tag's at 99 of them,
and `tag` keeps what the corpus says:

| Corpus tag | `wazifa` now | Places |
|---|---|--:|
| `SUP`, redundant | `atf` 53, `haliyyah` 5, `istinafiyyah` 1 | 59 |
| `CONJ`, coordinating | `istinafiyyah` 11, `jarr` (an oath) 6, `haliyyah` 4, `maiyyah` 1, `zaidah` 1 | 23 |
| `REM`, resumptive | `atf` 11, `haliyyah` 5 | 16 |
| `COM`, accompaniment | `atf` 1 | 1 |

What was covered: every waw of sura 1 and suras 78–114, and in the whole text
every waw tagged `SUP`, `P` or `COM` and every waw that two of the books would
call an oath with a noun behind it, a waw of accompaniment or a redundant one.
The rest has not been read, and there the books disagree with the corpus at
several hundred places more; `OPENSTAAND.md` has the measurement. So take the
totals of `atf`, `istinafiyyah` and `haliyyah` for the waw as an estimate, and
the other three (34 oaths, 3 `maiyyah`, 1 `zaidah`) as counted.

None of the four books chooses `zaidah` for one of the 59 `SUP` waws, most of which
follow a question hamza (أَوَلَمْ); Sibawayhi and most grammarians call that waw
`atf`. The one waw that is `zaidah` now stands in 25:60, قَالُوا۟ وَمَا ٱلرَّحْمَٰنُ, where
three of the four books say so. The Kufans find it at more places, 39:73 وَفُتِحَتْ
for instance, where the corpus and three of the four books have `atf`.

### Table `wujuh` — 12,344 rows, one per (citation, verse) pair

1,083 entries (work + headword) across the four works, 4,951 distinct senses,
450 roots, pointing at 3,635 different verses. 9,899 rows also name the
individual word of the verse.

| Column | Meaning |
|---|---|
| `id` | surrogate key |
| `work` | `ibnsallam` (2,571 rows), `askari` (2,584), `damaghani` (4,319), `ibnjawzi` (2,870) |
| `headword` | the entry heading as printed: al-Damaghani writes spaced root letters (`ر ي ب`), the other three whole words (`الريب`) |
| `root_ar` | root inferred from the data: among the roots of the entry's cited verses, the one whose letters are compatible with the headword. NULL on 848 rows: where no root could be established, where the inferred one is not corroborated by the headword, and on every entry about a particle |
| `sense_nr` | the author's own sense number within the entry (the *wajh*) |
| `gloss` | the author's short paraphrase of that sense, as parsed; NULL on 224 rows |
| `quote` | the quoted fragment as it appears in the source text |
| `surah`, `ayah` | the verse the quote resolves to |
| `word` | the number of the written word within that verse that the wajh is about; NULL when it could not be established |
| `corpus_id` | `corpus.id` of that word's STEM segment; NULL likewise |
| `form_ar` | that word in full, all its segments concatenated |
| `match_status` | fine-grained provenance: how the resolver found the verse (below) |
| `candidate_count` | how many verses the resolver returned for this one citation, i.e. how many rows of this table it produced |
| `confidence` | `high` / `medium` / `low` — how much weight the row may carry (below) |
| `word_status` | how (or why not) the word-level link was made (below) |

#### `confidence` — the column to filter on

`confidence` combines the provenance with the breadth of the citation:

| Value | Rows | Meaning |
|---|---|---|
| `high` | 9,242 | the quoted words were found in the mushaf, and in exactly one verse. Attestation. |
| `medium` | 480 | the verse is likely but not settled: either the wording had to be approximated, or the citation left two or three verses standing |
| `low` | 2,622 | candidate list, not attestation: the phrase occurs in four or more verses and the work does not say which one is meant |

A status ceiling and a breadth cap produce this. The ceiling is per
`match_status`: `unique`, `hint_resolved`, `prefix`, `cross_verse` are *located*
(the quoted words themselves were found) and may reach `high`; `fuzzy`,
`short_hint`, `edition_jk` are *reconstructed* (approximated) and stop at
`medium`; `ambiguous` is *listed* and stays `low`. The cap then lowers anything
whose citation left several verses standing: 2–3 candidates cap at `medium`,
4 or more at `low`. `cross_verse` is exempt from the cap, because its several
verses are the consecutive parts of one quote rather than alternatives.

#### `match_status` — the provenance underneath

`add_wujuh.py` accepts nine statuses; eight of them occur in the current data.
The ninth, `composite` (a citation split into parts that were resolved
separately), is defined and would reach `high`, but no citation currently
resolves that way.

| Value | Rows | Confidence reached | Meaning |
|---|---|---|---|
| `unique` | 8,582 | high | the normalized quote occurs in exactly one verse |
| `ambiguous` | 2,588 | low | the quote occurs in several verses and the author gave no usable sura hint; every matching verse is stored as its own row |
| `hint_resolved` | 702 | high / medium / low | several verses matched and the author's sura name narrowed it down — to one verse (431 rows), to two or three (237), or to more (34) |
| `fuzzy` | 199 | medium | no literal match; accepted on consonantal word overlap with a clear best candidate |
| `cross_verse` | 182 | high | the quote runs across a verse boundary; matched against the concatenated sura text and mapped back to the verses it spans |
| `prefix` | 67 | high / medium | only the longest leading part of the quote matched a verse — the tail is the author's own commentary, fused into the quotation by the digitizer |
| `short_hint` | 15 | medium | a quote of one or two words, located through the sura hint |
| `edition_jk` | 9 | medium | 7 citations rescued with the help of the second, independently typed digitization of Ibn al-Jawzi, which supplies correctly typed counterparts of garbled quotes. The seven happen to belong to al-Damaghani (5), Ibn Sallam (1) and al-Askari (1) — a quote is matched against the JK text whatever work it comes from |

#### `word_status` — the word-level link

| Value | Rows | Meaning |
|---|---|---|
| `root_unique` | 8,868 | exactly one word in the verse carries the entry's root |
| `quote_span` | 1,031 | several did; exactly one falls inside the cited span |
| `root_absent` | 908 | the entry's root does not occur in this verse, yet the citation lands here: the quote runs on across a verse boundary and the word stands in the other verse, the author quotes the verse for what surrounds the word, the corpus files the word under another root than the work does, or the sense was parsed under the wrong entry |
| `multi_in_span` | 580 | several candidates inside the cited span |
| `root_unverified` | 552 | the inferred root is not corroborated by the headword, which must hold its letters in their order and its hamza, or the entry is on a particle (a function word without a root in the corpus, such as من or حتى), where any root is an artefact |
| `entry_root_unknown` | 296 | no root could be inferred for the entry |
| `root_outside_quote` | 105 | candidates exist, but none inside the cited span |
| `span_unknown` | 4 | several candidates, and the quote could not be located in the verse |

Only the first two fill `word`, `corpus_id` and `form_ar`; the other six leave
them NULL rather than guess. For `entry_root_unknown` and `root_unverified`,
`root_ar` is NULL as well: a stored root reads as a claim about the entry and
would be counted as one.

### Table `sense_alignment` — 5,043 rows

Canonical sense ids laid across the works: 5,043 aligned senses grouped into
3,306 canonical senses, of which 442 are carried by three or more works and 142
by all four. Primary key `(work, headword, sense_nr, gloss)` — the gloss is part
of the key because a headword is not unique within a work (al-Damaghani has 26
headwords heading two to four separate entries).

| Column | Meaning |
|---|---|
| `canonical_id` | the cluster this sense belongs to |
| `root_ar`, `canonical_gloss` | root and representative gloss of the cluster |
| `n_works`, `n_senses` | how many works and how many senses the cluster holds |
| `work`, `headword`, `sense_nr`, `gloss` | the individual sense, joinable back to `wujuh` |
| `confidence` | `strong` (2,572), `single` (2,161 — a cluster of one), `weak` (310) |
| `evidence` | why the sense was aligned, e.g. `gloss 1.00, shared verses 2` |

Two signals decide, and both must be earned: overlap in the cited verses
(counting only high/medium confidence citations, since `low` rows are candidate
lists) and gloss similarity. Verse overlap is never accepted without lexical
affinity, because two wujuh of one root regularly cite the same verse precisely
*because* the authors disagree about which wajh it belongs to. Complete linkage:
a cluster is only extended by a sense alignable with every sense already in it.

### Table `syntax` — 139,376 rows, the Extended Quranic Treebank

One row per token of the parse: 128,219 that correspond to written text and
11,157 the grammarians posit. This is the table the nahw book is built on.

| Column | Meaning |
|---|---|
| `tid` | surrogate key, and what `head_tid` points at |
| `sentence_id`, `token_id` | the treebank's own addressing: which sentence, which token within it |
| `surah`, `ayah`, `word`, `segment` | the corpus' addressing; NULL on a posited token, which stands at no written place |
| `corpus_id` | the `corpus` row this token is, or NULL when the token is posited |
| `token_ar` | the token as the treebank writes it |
| `pos` | the treebank's part of speech, which is its own vocabulary and not the corpus' `tag` |
| `rel_label`, `rel_label_ar` | the relation to its head, in the treebank's English labels and in Arabic (`Subj` / فاعل). A nasikh is named in the label itself: `subj <<kan>>` |
| `head_token_id`, `head_tid` | what it hangs on, in the treebank's numbering and as a `tid`. NULL on the root of a sentence — and 19 sentences have no root, see the `syntax head structure` check |
| `constituent_label` | the phrase it belongs to, where the treebank gives one |
| `is_implicit` | 1 for a posited token (the damir mustatir and the rest), 0 for a written one |

### Table `irab` — 5,114 rows from al-Nahhas

| Column | Meaning |
|---|---|
| `id` | surrogate key |
| `work` | always `nahhas`; the column is there for a second work |
| `surah`, `ayah` | the verse the passage is filed under |
| `passage` | his prose on that verse |
| `is_range` | 1 where the passage covers a run of verses. It is then stored once per verse of the run, which is why 5,114 rows are 4,535 distinct passages |

### Reference tables

| Table | Rows | Content |
|---|---|---|
| `word_glosses` | 77,429 | `surah`, `ayah`, `word`, `gloss_en` — the corpus' word-by-word English gloss, one per written word |
| `surahs` | 114 | `number`, `name_ar`, `name_en`, `revelation_type` (`meccan`/`medinan`), `revelation_order`, `ayah_count`. The ayah counts are derived from the corpus itself and only *checked* against the standard reference list |
| `verses` | 6,236 | `surah`, `ayah`, `text_ar` (the joined verse text, with the corpus' leftover Buckwalter markers repaired), `text_normalized` (the form used for citation matching), `word_count`, `juz`, `hizb` |
| `juz_boundaries` | 30 | `juz`, `start_surah`, `start_ayah`, `end_surah`, `end_ayah`; the ends are derived from the next juz' start |
| `hizb_boundaries` | 60 | the same for the 60 ahzab: `hizb`, `juz`, `start_surah`, `start_ayah`, `end_surah`, `end_ayah` |

Three views sit on top of these. `words` gives one row per written word
(`surah`, `ayah`, `word`, `word_ar`, `word_bw`), assembled from the segments;
`words_en` is the same with `gloss_en` joined on; and `ayat` gives one row per
verse (`surah`, `ayah`, `verse_ar`). All three read `corpus.form_ar`, so all
three carry the corpus' unmapped markers, not only `ayat` — for clean text read
`verses.text_ar`, which has them repaired. The `leftover Buckwalter markers`
check prints how many rows of each are affected and fails if the repair in
`verses` ever stops being complete.

### Tables `riwayat` and `riwaya_diff` — eight transmissions compared

A *qiraa* is the reading of a qari; a *riwaya* is one pupil's transmission of
it. Hafs and Warsh are riwayat, and they belong to two different qiraa'at:
Hafs from Aasim al-Kufi (d. 127), Warsh from Naafi' al-Madani (d. 169). The
comparison here is therefore between qiraa'at, not within one.

Both are the Quran, and the tables below are symmetric: `riwaya_a` and
`riwaya_b` are two transmissions of one text, not a text and its variants.
Where this repository can say more about the Hafs side than the Warsh side —
the corpus annotates Hafs only — that is a property of the available data and
carries no claim about the two readings.

`riwayat` — 8 rows, the transmissions King Fahd Glorious Quran Printing
Complex publishes, two per qari; all eight are in `sources/` and all eight are
compared:

| Column | Meaning |
|---|---|
| `code` | `hafs`, `warsh`, `qaloon`, `bazzi`, `qumbul`, `doori`, `soosi`, `shouba` |
| `riwaya_ar`, `riwaya_en`, `riwaya_died_ah` | the transmitter |
| `qari_ar`, `qari_en`, `qari_died_ah` | the reader he transmits from |
| `region` | where the riwaya is read today |
| `kfgqpc_version`, `source_date` | the version of the complex's data package; all eight are loaded, but only two of the releases carry a date |
| `in_database` | 1 for all eight; their text is in `sources/riwaya_*.csv` |

`riwaya_diff` — 216,985 rows over **all 28 pairs** of the eight riwayat, one
per place where two texts diverge. Because the mushaf traditions write the same
sound with different signs, the comparison is not a text diff: each word is
transliterated first (`riwaya_translit.py`) and the transliterations are
compared, which measures the recitation rather than the orthography.

Every riwaya is compared with every other, which is what makes a question like
*do Warsh and al-Doori sit closer together than Warsh and Qunbul?* answerable at
all. Seven of the 28 pairs have Hafs on the left; four put two riwayat of one
and the same qari side by side. Which side is on the left matters, and the last
paragraph of this section says how much.

| Column | Meaning |
|---|---|
| `riwaya_a`, `riwaya_b` | both are `riwayat.code` |
| `pair_type` | `binnen` when both transmit from the same qari, `tussen` otherwise |
| `reviewed` | 1 only for Hafs–Warsh, the one pair also read word by word after the rules ran |
| `surah` | sura, shared |
| `ayah_a`, `ayah_b` | the verse number in each riwaya's own division — sura 5 runs to 120 in Hafs and 122 in the Qaaloon package, so both are kept |
| `form_a`, `form_b` | the word as each mushaf writes it; empty on one side where a word is absent |
| `translit_a`, `translit_b` | the comparison keys the classification ran on |
| `class` | the rule that explains the difference, or `farsh_candidate` where none does |
| `kind` | `usul`, `notatie`, `farsh`, `uitgesloten` or `onzeker` |

**All 28 pairs are classified; one has also been read.** What differs between
the packages is how they spell things, and that belongs in the transliteration.
There are two conventions for hamzat al-wasl, not three: Hafs and Shu'ba (Kufa)
and al-Bazzi and Qunbul (Mecca) write the alef wasla letter, while the four
Maghribi packages write a plain alif with a sign over it. Within that second
group Qaaloon and Warsh mark practically all of theirs; al-Doori and al-Soosi
leave some two thousand unmarked, which have to be inferred from position —
that is what the `plain_wasl` flag does, and `test_translit.py` pins how many
words it moves in each package. Telling the transliteration which convention a
file follows removes several thousand false differences per pair on its own.

The features that belong to some riwayat and not others each have a class of
their own. al-Soosi's idghaam kabir takes the final vowel of a word into the
next; al-Doori — the same qiraa from the same qari, without that rule — is the
control for it, because a vowel that simply goes can as easily be a jazm, and
at 2:284 `fa-yaghfiru` / `fa-yaghfir` it is. Over the whole Quran that splits
1,152 to 5. Imaala and taqliil are read off the marks the mushaf writes, which
separate from the iqlaab and wasl markers by what they sit on. And `huwa` and
`hiya` lose their vowel after a prefix in Qaaloon, al-Doori and al-Soosi and
nowhere else, which is what the counts say: 233, 232, 228, and zero for the
other five.

Only Hafs–Warsh has had its farsh list read word by word afterwards. That pass
struck 108 rows the rules had wrongly called farsh and left 10 undecided against
523 that stood — 17% of what the rules proposed was not farsh — with a reason
per word pair in `farsh_review.tsv`. The 27 other pairs carry the rule verdict
alone, so their farsh figure is an upper bound and `reviewed` is 0.

For six of them part of that margin can be pointed at, and it is a limit of the
classifier rather than of the data: it assigns one class per row, so where two
usul features meet in the same word neither rule fires. `لaكuمU` against
`للaكuم` — one side joins the mim, the other carries a shadda from the word
before — is the whole shape:

| left | right | farsh | of which two features stacked |
|---|---|--:|--:|
| al-Bazzi | al-Soosi | 874 | 222 |
| Qunbul | al-Soosi | 889 | 221 |
| al-Bazzi | al-Doori | 564 | 86 |
| Qunbul | al-Doori | 577 | 85 |
| Warsh | al-Soosi | 1,756 | 29 |
| Warsh | al-Doori | 1,654 | 7 |

The shape does not occur at all in the original ten pairs, so none of the
earlier figures moved. Whether the right answer is one row with two classes or
two rows is a modelling question, and it is in `OPENSTAAND.md`.

| Pair | | Places | farsh | usul | notation | read |
|---|---|--:|--:|--:|--:|:-:|
| al-Doori – al-Soosi | **within one qiraa** | 3,662 | **25** | 2,503 | 1,090 | — |
| al-Bazzi – Qunbul | **within one qiraa** | 184 | **34** | 73 | 73 | — |
| Qaaloon – Warsh | **within one qiraa** | 5,206 | **369** | 4,506 | 239 | — |
| Hafs – Shu'ba | **within one qiraa** | 592 | **397** | 76 | 73 | — |
| Hafs – Warsh | between two qiraa'at | 8,277 | **523** | 4,903 | 2,672 | yes |
| Shu'ba – al-Bazzi | between two qiraa'at | 9,114 | **550** | 7,540 | 972 | — |
| al-Bazzi – al-Doori | between two qiraa'at | 9,736 | **564** | 8,088 | 1,061 | — |
| Shu'ba – Qunbul | between two qiraa'at | 9,080 | **569** | 7,474 | 986 | — |
| Qunbul – al-Doori | between two qiraa'at | 9,808 | **577** | 8,138 | 1,070 | — |
| Shu'ba – Qaaloon | between two qiraa'at | 4,214 | **614** | 731 | 2,796 | — |
| Shu'ba – al-Doori | between two qiraa'at | 2,281 | **624** | 1,205 | 391 | — |
| Hafs – al-Doori | between two qiraa'at | 2,342 | **637** | 1,221 | 407 | — |
| Hafs – Qaaloon | between two qiraa'at | 4,281 | **637** | 726 | 2,843 | — |
| Qaaloon – al-Bazzi | between two qiraa'at | 11,756 | **647** | 7,482 | 3,578 | — |
| Hafs – al-Bazzi | between two qiraa'at | 9,226 | **657** | 7,562 | 952 | — |
| Hafs – Qunbul | between two qiraa'at | 9,184 | **664** | 7,498 | 968 | — |
| Qaaloon – Qunbul | between two qiraa'at | 11,824 | **670** | 7,518 | 3,588 | — |
| Qaaloon – al-Doori | between two qiraa'at | 4,622 | **676** | 939 | 2,936 | — |
| Shu'ba – al-Soosi | between two qiraa'at | 5,776 | **682** | 3,617 | 1,389 | — |
| Shu'ba – Warsh | between two qiraa'at | 8,285 | **699** | 4,890 | 2,639 | — |
| Hafs – al-Soosi | between two qiraa'at | 5,834 | **702** | 3,635 | 1,398 | — |
| Qaaloon – al-Soosi | between two qiraa'at | 7,977 | **743** | 3,321 | 3,821 | — |
| al-Bazzi – al-Soosi | between two qiraa'at | 12,899 | **874** | 10,068 | 1,898 | — |
| Qunbul – al-Soosi | between two qiraa'at | 12,973 | **889** | 10,117 | 1,908 | — |
| Warsh – al-Bazzi | between two qiraa'at | 14,073 | **1,575** | 8,565 | 3,671 | — |
| Warsh – Qunbul | between two qiraa'at | 13,993 | **1,588** | 8,526 | 3,619 | — |
| Warsh – al-Doori | between two qiraa'at | 9,091 | **1,654** | 4,169 | 2,997 | — |
| Warsh – al-Soosi | between two qiraa'at | 10,695 | **1,756** | 4,708 | 3,929 | — |

The three kind columns do not add up to Places, and are not meant to: the
remainder is `uitgesloten` and `onzeker` — a moved word boundary, an alignment
artefact, the disconnected letters, and for Hafs–Warsh the rows a reading
struck. It runs from 4 rows (al-Bazzi–Qunbul) to 302 (Warsh–al-Soosi).

**Two columns, two questions.** *Places* counts every difference, spelling and
usul included, and does not depend on which side is on the left: turn any of
the 28 pairs around and the same places come back, row for row. That holds
since the alignment ignores notation. While it still compared doubled letters
and the hamza inside a word, 14 of the pairs counted 2 or 7 places more or
fewer the other way round, and at لِلَّذِينَ against لِلذِينَ the aligner made three
rows with Hafs on the left, one of them a farsh candidate, where Qaaloon on the
left gave a single `article_lam` row. So it is the measure that compares
across all 28 rows. But it does not measure how far apart two readings are:
al-Bazzi and Qunbul apply silat al-mim throughout, which alone is 6,150 and
6,142 rows, and Qaaloon–Warsh reaches 5,206 places while sitting *within* one
qiraa because Warsh applies naql and softens the hamza where Qaaloon does not.

*farsh* asks the sharper question — where do the readings differ in the word
itself — but it does depend on direction, so it compares down a block with the
same riwaya on the left, and not outside it. The usul rules have a direction:
naql puts the vowel of a following hamza on the last letter, the sila of the
haa adds a long vowel, idghaam kabiir takes the final vowel away, and they are
written with Hafs as the side looked out from. Put the side that applies the
feature on the left and the rule no longer recognises it, so it falls through
to farsh.

Measured over all 28 pairs in both directions, that is worth a factor of three
wherever Warsh is involved, and a factor of five for al-Soosi's idghaam kabiir:

| left | right | farsh | with the sides swapped |
|---|---|--:|--:|
| Hafs | Warsh | 523 | **1,611** |
| Qaaloon | Warsh | 369 | **1,293** |
| al-Doori | al-Soosi | 25 | **124** |
| Hafs | Shu'ba | 397 | 400 |
| al-Bazzi | Qunbul | 34 | 30 |

The last two are the control: where neither side applies usul the other lacks,
the direction hardly matters. And no ordering puts every riwaya on its better
side — al-Soosi wants to be to the right of al-Doori and to the left of
al-Bazzi — so the four rows with Warsh on the left carry farsh figures of
1,575 to 1,756 that say more about the rules' viewpoint than about Warsh.

Farsh is the comparable measure, and it says what the transmission history
predicts. Two transmissions of one qari's reading differ in 34 words
(al-Bazzi–Qunbul) or 25 (al-Doori–al-Soosi); two readings differ in 523 to
702. The two within-qiraa pairs that do not fit — Hafs–Shu'ba at 397 and
Qaaloon–Warsh at 369 — are, by an order of magnitude, the two where the pupils
of one reader part company most; the manuals bear that out for both, listing
Hafs against Shu'ba and Qaaloon against Warsh word by word where they say
nothing of the kind for the other two pairs. That is a claim about which pairs
stand out here, not a count taken from any manual.

For Hafs–Warsh, the one pair also read afterwards, the 8,277 places fall out
like this:

| `kind` | Rows | What it is |
|---|--:|---|
| `usul` | 4,903 | a rule of recitation that applies wherever its condition occurs: the sila of the mim, naql, the treatment of the hamza, imaala, the ya of idafa. Real differences, but not word-specific |
| `notatie` | 2,672 | the same recitation written with different signs: dagger alif against alif, the shadda on the article's lam, the mark for the wasl alif |
| `farsh` | 523 | *farsh al-huruf*: what no rule explains — the word-by-word differences |
| `uitgesloten` | 169 | set aside: a moved word boundary, an alignment artefact, the disconnected letters, and the 108 rows a reading of every pair found to be notation |
| `onzeker` | 10 | read and not settled: allaatie / allatie, where Warsh omits the dagger alif |

Differences of vowel length and of short vowels are deliberately never folded
away, which is why `maalik` / `malik` at 1:4 is `farsh` and not notation.
Every distinct word pair the rules left in that list has been read one by one,
and the verdicts live in `farsh_review.tsv` — one line per pair, with a reason.
108 rows (17% of the 641 the rules produced) were notation or usul after all and
are now `uitgesloten`; 10 more are `onzeker`, all of them the same word. The
largest group among them is the hamz of `an-nabii'` and `an-nubuu'a`, which
Naafi' applies at every place that word occurs and which is
therefore a rule and not a word-by-word choice.

### Lane's Lexicon — `lane_roots`, `lane_root_map`, `lane_lemma_map` and `lane.db`

E. W. Lane's *An Arabic–English Lexicon* (London, 1863–1893; eight parts,
3,064 pages) is the reference dictionary of classical Arabic in English. Lane
did not define words from his own knowledge: he translated the classical Arabic
lexicons, above all the *Taj al-'Arus*, and names the source of every
signification in parentheses — (S) al-Jawhari's *Sihah*, (K) the *Qamus*,
(TA) the *Taj al-'Arus*. He died in 1876 while working on the article قد;
everything before it was ready for the printer. Stanley Lane-Poole published
the rest from his drafts, thinner as the alphabet goes on, and closed the work
with a Supplement to its last two parts (pages 2981–3064) for articles the
main text had to leave out. Where the main text says only "See Supplement",
the Supplement is where the article is.

The text here is the Perseus Digital Library's digitization as corrected by the
Lane's Lexicon project; `SOURCES.md` says which edition and what was checked.
It is split over two files because of its size: the text, 28 MB rendered, goes
into `lane.db`, and `quran.db`, at 96 MB, keeps only the three tables that say
which root has which article and which lemma which entry. GitHub refuses any file over 100 MiB, so the
text could not have gone into `quran.db`, and the next large layer cannot
either.

#### Table `lane_roots` — 5,160 rows, one per root article

| Column | Meaning |
|---|---|
| `lane_id` | the article's id in the source; what `lane_root_map` and `lane.lane_entries` point at |
| `heading` | the root as Lane heads the article: hamza on its seat (`سأل`), a final ya as alif maqsura (`هدى`), a doubled root with two letters (`رب`). Unaltered, including the eight headings the edition writes with vowel marks |
| `letter` | the letter section the article stands in, as the source writes it (ya as alif maqsura) |
| `supplement` | 1 for an article in the Supplement (701 of them), 0 for the main text |
| `quasi` | 1 where Lane heads the article "Quasi": letters under which he files a word without taking them for its root, usually with a pointer to the root he does (`دكر`: see ذكر). 0 for the rest, and 2 once, as the source has it |
| `page`, `page_end` | the pages the article runs over: those of its first and last entry (see `lane_entries.page`). The source's own root page disagrees with the page breaks for two roots in five and is used only for the 12 articles that have no entry of their own |
| `n_entries` | how many entries `lane.db` holds for the article |

#### Table `lane_root_map` — 1,666 rows, corpus root to article

| Column | Meaning |
|---|---|
| `root_ar` | a root of `corpus`, in the corpus' spelling |
| `lane_id` | an article in `lane_roots` that treats it |
| `match` | the rule that linked the two (below) |

Primary key `(root_ar, lane_id)`: a root can have two articles, one in the main
text and one in the Supplement, and one article can serve two corpus roots — Lane
treats `زلزل` under `زل`, which is also the article for `زلل`.

| `match` | Links | Roots | Meaning |
|---|--:|--:|---|
| `exact` | 1,468 | 1,445 | the heading, vowel marks stripped and spelled the corpus' way (every hamza as alif, alif maqsura as ya), is the corpus root |
| `doubled` | 157 | 153 | a two-letter heading is a doubled root: `رب` for `ربب` |
| `reduplicated` | 15 | 15 | the reduplicated quadriliteral, which Lane treats under the doubled root: `زل` for `زلزل` |
| `weak_final` | 6 | 6 | a corpus root in final waw that nothing above links, served by Lane's heading in alif maqsura: `قسى` for `قسو` |
| `pointer` | 14 | 14 | a root linked above to articles that all say only "See X" is linked to X as well. They are all roots in final ya that Lane treats with their twin in final waw: `سعى` says "See سعو", so `سعي` has both |
| `review` | 6 | 6 | read and decided by hand in `lane_root_review.tsv`, with the reason: `ثوب` for `ثيب`, where Lane files the word |

Of the 1,642 roots in `corpus`, 1,625 have an article. The other 17 have a
row in `lane_root_review.tsv` saying why not — for most, the main text sends
the reader to the Supplement and the Supplement has no such heading — and
`parse_lane.py` refuses to build while any root is linked by no rule and
decided by nobody. A root that a rule links later makes its review row
stale, which stops the build too.

#### Table `lane_lemma_map` — 4,657 rows, corpus lemma to entry

An article is long — كتب has 50 entries — and the reader of a verse wants the
one about the word in front of them. `link_lane_lemmas.py` links every lemma
of `corpus` that has a root to that entry.

| Column | Meaning |
|---|---|
| `lemma` | a lemma of `corpus` that has a root, as `corpus.lemma` writes it; the primary key |
| `lemma_ar` | the same lemma in Arabic script, as in `corpus.lemma_ar` |
| `root_ar` | its root, as in `corpus.root_ar` |
| `entry_id` | the entry that treats the lemma: an `id` of `lane.lane_entries`. NULL where none does |
| `lane_id` | the article that entry stands in, as in `lane_roots`; NULL with `entry_id` |
| `match` | the rule that made the link (below) |

The rules compare the lemma as the corpus spells it with Lane's headwords and
with the words Lane lists inside an entry. The corpus writes the Uthmani
spelling of the mushaf and Lane the spelling of the lexicographers, so both
are first brought to one form, vowels kept: the seats of hamza, the madda,
alif wasla, the dagger alif and alif maqsura are written one way, and tanwin
and the case ending come off. A shadda always has to agree, because it is a
doubled consonant. A verb goes to the paragraph of its form; for a noun the
rules are tried in the order of the table, and the first that finds wins.

| `match` | Lemmas | Stems | Meaning |
|---|--:|--:|---|
| `headword` | 1,945 | 22,600 | the lemma is the entry's headword: `مَائِدَةٌ` for مَآئِدَة |
| `vowels` | 65 | 3,904 | the same letters, and every vowel both write agrees: Lane prints many headwords half vocalized (`أَمينٌ` for أَمِين) |
| `spelling` | 21 | 38 | the mushaf's open ta: `حَسْرَةٌ` for حَسْرَت |
| `inflection` | 299 | 1,096 | a regular ending comes off and leaves a headword: a sound plural or a dual (`كَارِهٌ` for كَٰرِهُون), and, where no entry lists the lemma, a plural in ات or a feminine in ة |
| `listed` | 312 | 984 | an entry lists the lemma after "pl.", "fem.", "inf. n." and the like: آبَاء, a plural listed under `أَبٌ` |
| `derived_form` | 266 | 674 | a participle or verbal noun goes to the paragraph of its verb's form: تَفْجِير to `فجّرهُ`, form II |
| `text` | 56 | 381 | the first entry whose text has the lemma in it at all: the weakest rule, and every link it makes was read by hand |
| `verb_form` | 1,405 | 18,753 | a verb goes to the paragraph of its form; form I falls back on the quadriliteral `Q. 1` |
| `verb_first` | 1 | 271 | form I where the edition left Lane's "1" off: the article opens with the verb unnumbered (`رَأَى` for رَءَا) |
| `review` | 34 | 271 | decided by hand in `lane_lemma_review.tsv`, with the reason: an entry, or none |
| `none` | 231 | 958 | no entry names the lemma; the root's article is all there is |
| `no_article` | 22 | 38 | the root has no article (see `lane_root_map`) |

Lane numbers a verb's paragraphs by form, and the corpus gives each verb its
form, but not always rightly: it has تَعَٰلَىٰ as form I twenty times. Where it
says form I and the spelling says otherwise — تَفَعَّلَ is form V, تَفَاعَلَ form
VI, فَعَّلَ form II, and أَفْعَلَ form IV where every word of the lemma is a
perfect — the spelling decides. Where two entries fit equally
(`جُنْدٌ` has two), and where the rules were found to link a wrong one,
`lane_lemma_review.tsv` decides, with the reason; `link_lane_lemmas.py`
refuses to build while a lemma is ambiguous and undecided, or while a verdict
says what the rules already say.

`none` is mostly the thin part of Lane: 186 of those 231 lemmas are under
roots from qaf on, which Lane-Poole published from Lane's drafts. A link
names the entry, not the sense: where an entry gives a word five meanings,
which one a verse uses is a reading, as it is for the article.

#### `lane.db`: table `lane_entries` — 47,919 rows, one per entry

| Column | Meaning |
|---|---|
| `id` | the entry's id in the source |
| `nodeid` | Perseus' node id (`n17374`), which other editions of this digitization share (the Alpheios TEI has the same ids). Ids with a suffix (`n17368-1`) are entries the edition split off; ids starting with `j` are its pointer entries |
| `seq` | the order of the print: page, then Perseus' node order |
| `lane_id` | the article it stands in: `lane_roots.lane_id` in `quran.db` |
| `root_heading` | that article's heading, repeated so `lane.db` reads on its own |
| `key` | the entry as Lane heads it, which can be a phrase: `زَبَرَ البِئْرَ` |
| `headword` | the word the entry is about: `زَبَرَ` |
| `bareword` | `key` without its vowel marks, for looking a word up |
| `itype` | for a verb, Lane's conjugation number: `1` to `13`, and `Q. 1`, `R. Q. 1`, `Q. Q. 1` and the like for the quadriliteral and quasi-quadriliteral verbs, spaced as the source spaces them; `alphabetical letter` for the 31 articles on a letter; NULL for a noun |
| `page`, `page_end` | the page of the print the entry begins and ends on, from the page breaks inside it |
| `supplement` | 1 for an entry in the Supplement |
| `kind` | `entry`, or `pointer` for the 78 entries the edition made out of headings that only refer elsewhere ("See دبو") |
| `rebuilt_phrases` | how many Arabic phrases in this entry the edition rebuilt around an arrowed word, where word order is unreliable (see *Known limitations*) |
| `text` | the entry as plain text: Lane's English and the Arabic he quotes, his source sigla in parentheses, sense markers as the digitization writes them (`-A2-`, `-b3-`). A word Lane marks with an arrow, meaning it has its own entry, carries the arrow (`↓زَبُورٌ`); the aorist vowel is written as Lane prints it (`aor. ـُ`); the lines of a verse of poetry are joined with ` / `; the digitizers' own notes stand in braces. The headword is not repeated: it is in `key` |

#### `lane.db`: table `lane_meta`

| Column | Meaning |
|---|---|
| `key` | what is recorded: the edition, the number of entries, and for each of the three inputs `source <file>` |
| `value` | its value; for a source file, its SHA-256 — the `Lane's Lexicon: roots and entries` check fails when the file on disk no longer has it |

### Views

| View | Content |
|---|---|
| `ayat` | one row per verse: `surah`, `ayah`, `verse_ar` (words joined with spaces), reconstructed on the fly from `corpus`, so it carries the unmapped markers — for clean text read `verses.text_ar` |
| `words` | one row per written word: `surah`, `ayah`, `word`, `word_ar`, `word_bw` (segments concatenated in segment order); `word_ar` carries the same markers |

Prefer the `verses` table over the `ayat` view for reading text: `ayat` passes
the corpus' extended-Buckwalter markers (`@`, `,`, `.`, `[`) through unmapped,
so 3,386 of its rows contain characters that are not Arabic script, where
`verses.text_ar` has them repaired to the Quranic annotation signs they stand
for. (2,240 of those carry `@`, the commonest of the four; the figure used to
name only that one.)

## Coverage — what the database knows about a given verse

Each layer covers a different part of the mushaf, and the differences are
large. Absence from a layer means this database has nothing to say, not that
there is nothing to say. `python3 analyses.py dekking` prints this table from
the database itself.

| Layer | Verses | Coverage | What falls outside |
|---|--:|--:|---|
| `word_glosses` | 6,236 | 100% | nothing — every written word has a gloss |
| `syntax` (EQTB) | 6,236 | 100% | nothing, but it is one analysis, not a fact: another grammarian would parse some verses differently |
| `irab` (al-Nahhas) | 5,108 | 82% | the 1,128 verses he passes over, because they raise no question he treats |
| `wujuh` | 3,635 | 58% | verses none of the four works quotes — and within a covered verse, only the word quoted |
| `riwaya_diff`, `kind='farsh'` | 451 | 7% | the verses where Hafs and Warsh read alike; the 27 other pairs are classified by the same rules but not read by hand |

Within the `corpus` table itself: 27,947 of 77,915 stems carry no root (36%) —
the particles, the pronouns, and the names the corpus leaves unanalysed. There
are 1,642 distinct roots, of which 450 (27%) have an entry in a wujuh work.

Lane's Lexicon is ordered by root, not by verse, so its coverage is first a
count of roots: 1,625 of the 1,642 roots have an article (`lane_root_map`), and
those roots carry 49,930 of the 49,968 stems that have a root at all. Within
the articles, 4,403 of the 4,657 lemmas that have a root have an entry of
their own (`lane_lemma_map`), carrying 48,971 of those stems; the others have
their root's article and no more. Which sense of an entry a verse uses is a
reading, not something a join can tell.

**Layers that do not exist here at all**, and would have to come from elsewhere:

- a translation of the Quran — the glosses are word-by-word help, deliberately literal, and read poorly as running text
- tafsir of any kind
- a sense label per occurrence: the wujuh works cite example verses, they do not annotate exhaustively, and mining al-Tabari for the rest was measured at ~35% precision and rejected
- the three readers of the seven whose riwayat are not here (Ibn 'Amir, Hamza, al-Kisa'i), and any reading outside the canonical seven
- the counts that differ per riwaya — verse numbering, the ahzab — which are the Hafs values throughout

## Data quality

`validate.py` runs its checks over the finished database and is the last step of
`build.py`. On the committed database, 38 pass and 2 warn — the two warnings are
about the wujuh layer and are described below. It checks the corpus totals and
the two annotation layers, the referential integrity of `wujuh` against
`corpus`, *freshness* (the parsed JSONs, `resolved_citations.json` and the
`wujuh` table must all still agree with each other), *shape* (does a
`match_status` pile its rows onto one verse, or produce several verses per
citation), a per-status spot check of the citations, and the reference tables.

GitHub Actions runs `validate.py` and every `test_*.py` on each pull request and
each push to `main`; the site is only published when they pass.

### Testing the transliteration, not just the database

`validate.py` checks the *database*. `test_translit.py` checks the *function
that fills it* — the phonemic key in `riwaya_translit.py` that decides whether
two riwayat are saying the same thing. The distinction is not academic: three
real bugs in that key were found by hand, after they were already in the data.

| bug | what it cost |
|---|---|
| U+065C, Shu'ba's imala dot, missing from `VOWELS` | 79 words lost their only vowel |
| the zero width joiner and the dotless beh as hamza seats | words failed to match |
| alef madda written as a bare alif with a dagger | 177 false differences |

344 differences that were not differences. Each is one line in the test table
now, and removing any of the three fixes makes the suite fail — checked in both
directions.

```sh
python3 test_translit.py        # 20 tests, one line per failure
python3 test_translit.py -v     # also print the passing cases and why they exist
```

`test_classify.py` does the same for the next layer: `classify()` takes two
transliterations and returns the class name that decides whether a place lands
in the database as usul, notation or farsh: one case per
class, what the al-Doori control buys, the reverse-pass rescue, and the guard
that keeps 2:284 farsh. Not one Arabic word appears in that file: a case names
a row by `(pair, sura, ayah, which row of that pair in that verse)` and fetches
the forms from `quran.db`, so the position is the key and the class is the
expectation.

Two of its checks are worth naming because they reconstruct a claim quoted in
four files rather than repeating it. The al-Doori control splits the places
where al-Soosi drops a final vowel **1,152 to 5**, and the five are recomputed
and named: 2:284 twice, 4:81, 19:6, 27:66. And `naql` must stay out of
`SYMMETRIC` — the reverse pass calls 2:284 a naql in every pair it appears in,
so adding it there would turn the most argued farsh place in the Quran into
usul without a word of warning.

Seven mutations were tried against it; six fail the suite. The one that
survives is documented in the file: pointing `IDGHAAM_KABIR` at another riwaya
changes nothing until the database is rebuilt, because the cases read the
stored rows.

A case names its word by `(package, sura, ayah, word)` and cuts it from
`sources/riwaya_*.csv` at run time instead of quoting it inline. That is
deliberate: hand-typed Arabic has gone wrong repeatedly in this repository and
cut Arabic never has. It also means a case that stops matching its source
fails, which is what you want. Note that the packages do not number their ayat
identically — the Maghribi editions do not count the basmala as a verse in
al-Fatiha — so a reference holds *within* one package and never across two.

Four kinds of case: pinned keys, pairs that must collapse to the same key
(different orthography, same recitation), pairs that must **not** (a real farsh
difference), and what the `plain_wasl` flag does per package, counted over the
whole text. That last one is the least obvious and says the most — see the
comment on `test_vlag`.

### What a citation match really guarantees

The classical authors quote from memory and in the orthography of their own
time, not from the mushaf rasm, and the digitizations add their own typos. The
spot check therefore verifies each quote in cumulative tiers and reports all of
them side by side, because any one of them alone misleads. For `unique` — the
largest and strictest status — on a sample of 750 rows:

| Tier | `unique` | `ambiguous` | `hint_resolved` | `cross_verse` |
|---|---|---|---|---|
| literal: the normalized quote occurs verbatim in the verse | 58.0% | 61.1% | 52.3% | 36.5% |
| with the author's framing word dropped | 71.5% | 76.3% | 70.6% | 41.7% |
| on the consonantal skeleton | 100% | 100% | 100% | 100% |

So `unique` does **not** mean "the quote occurs literally in exactly one verse".
It means the quote was located in exactly one verse *at the level the matcher
worked on*; literally it holds for about 58%, and on the consonantal skeleton
for all of them. The tolerant tiers overstate in the other direction: they say
the words are in that verse, not that it is the verse the author meant. This is
why the clustering and rows-per-citation checks sit next to the spot check
rather than under it.

The two weak statuses are visible here too: on the weakest tier (bare word
overlap) `prefix` verifies for 71.6% and `edition_jk` for 77.8%, both below the
90% warning threshold. Together they are 76 rows.

### Layers that were measured and rebuilt

An adversarial review measured each inference layer separately, and two of them
did not survive it:

- **`substantiate_jk`** (rescuing failed quotes from a second digitization) used
  to adopt any counterpart with 0.6 bag-of-words overlap and no verification.
  That produced 82 rows of which about 91% named a verse the quote does not
  occur in, 44% of them collapsing onto 17:69 alone because the editorial word
  *wa-fiha* happened to overlap. It now demands locating information, a
  skeleton-level resemblance, verification against the verse text itself, and
  uniqueness among surviving candidates. Result: 9 rows for 7 citations, each
  checked by hand.
- **`short_hint`** (very short quotes placed by a sura hint) was about 50%
  wrong at 162 rows. It is now 15 rows, all 15 literally verifiable.
- **`fuzzy`**, which had been assumed to be the weak one, measured 96% correct
  and was left as it is. It is capped at `medium` because a word-overlap match
  cannot prove which verse the author meant, not because it is unreliable.
- **`ambiguous`** rows are candidate lists, not attestations: 2,588 rows for 584
  citations, 4.43 verses per citation on average, with the widest list running
  to 152 verses (al-Damaghani's *k-f-r*, quoting الذين كفروا). A silent cap at
  ten candidates used to hide that width; it has been removed, so
  `candidate_count` now shows the real breadth. These rows carry `confidence =
  'low'`. Exclude them from any count of attestations — that is the standing
  warning `validate.py` prints.

### Reach versus correctness

Of 10,422 real quoted fragments across the four works, 10,123 (97%) resolved to
at least one verse: Yahya ibn Sallam 96.5%, al-Askari 96.2%, al-Damaghani
98.2%, Ibn al-Jawzi 96.8%. That figure measures reach, not correctness. The
correctness figure is the confidence distribution: 9,242 rows (75%) are `high`,
480 (4%) `medium`, 2,622 (21%) `low`.

## Pipeline

`build.py` runs these in order.

| Script | What it does |
|---|---|
| `convert.py` | Buckwalter → Arabic script, splits the corpus feature string into columns → `quranic-corpus-arabic.tsv` (not part of the build; run only when the conversion changes) |
| `to_sqlite.py` | loads the TSV into the `corpus` table, creates the `words` and `ayat` views and the indexes |
| `add_kalima_type.py` | adds `kalima_type` from the corpus tag, with per-lemma corrections where classical grammar disagrees with the corpus |
| `add_damair_lemmas.py` | fills lemmas for personal pronouns |
| `add_wazifa.py` | adds `wazifa`, mapping each corpus tag to its classical function name, and gives the waws in `waw_review.tsv` the function read there |
| `waw_review.tsv` | the waws read one by one in four books of i'rab: the function each book gives, the verdict, and the reason where one is needed; read by `add_wazifa.py` |
| `test_waw_review.py` | unit tests for `verdict()` in `add_wazifa.py`, the rule that makes one function out of the four books |
| `add_metadata.py` | builds `surahs`, `juz_boundaries`, `hizb_boundaries` and `verses` (optional step) |
| `parse_tasarif.py` | parses Yahya ibn Sallam's *at-Tasarif* → `sources/tasarif_wujuh.json` (114 entries, 551 senses, 1,871 quotes) |
| `parse_damaghani.py` | parses al-Damaghani's *Qamus al-Quran* → `sources/damaghani_wujuh.json` (497 entries, 2,329 senses, 3,736 quotes) |
| `parse_ibnjawzi.py` | parses Ibn al-Jawzi's *Nuzhat al-A'yun* → `sources/ibnjawzi_wujuh.json` (300 entries, 1,518 senses, 2,752 quotes) |
| `parse_askari.py` | parses Abu Hilal al-Askari's *al-Wujuh wa-l-Naza'ir* → `sources/askari_wujuh.json` (210 entries, 848 senses, 2,080 quotes; optional step) |
| `resolve_citations.py` | resolves every quoted fragment to sura:aya against the corpus text, in tiers (exact → sura hint → cross-verse → prefix → fuzzy) → `sources/resolved_citations.json` |
| `substantiate_jk.py` | retries the quotes that failed, using a second, independently typed digitization of Ibn al-Jawzi as a source of correctly typed counterparts (for every work, not only his), and updates `resolved_citations.json` in place |
| `add_wujuh.py` | drops and rebuilds the `wujuh` table: root inference, word-level linkage, and the three confidence columns |
| `test_wujuh_roots.py` | unit tests for the root `add_wujuh.py` gives an entry: the article stays off the root, the root's hamza must stand in the headword, particles get none; each case names an entry by its work and its headword in Buckwalter (optional step, runs after `add_wujuh.py`) |
| `align_senses.py` | builds `sense_alignment`: canonical sense ids across the works (optional step) |
| `validate.py` | the checks over the finished database (optional step) |
| `query.py` | command-line query tool with RTL output |
| `app.py` | optional Streamlit dashboard (needs `streamlit`, `pandas`) |
| `add_translation.py` | builds `word_glosses`: the corpus' word-by-word English glosses (optional step) |
| `parse_irab.py` | parses al-Nahhas' I'rab al-Quran into `irab` (optional step) |
| `parse_treebank.py` | loads the Extended Quranic Treebank into `syntax` (optional step) |
| `parse_lane.py` | Lane's Lexicon: writes `lane.db` (`lane_entries`, `lane_meta`) beside the database and `lane_roots` and `lane_root_map` into it; refuses to build while a corpus root is linked by no rule and has no row in `lane_root_review.tsv` (optional step) |
| `lane_root_review.tsv` | the verdict on each corpus root the linking rules leave unlinked: linked by hand to the article where Lane treats it, or no article, with the reason; read by `parse_lane.py` |
| `link_lane_lemmas.py` | links every corpus lemma that has a root to the entry of Lane's Lexicon that treats it, and writes `lane_lemma_map`; refuses to build while a lemma fits two entries and has no row in `lane_lemma_review.tsv` (optional step, after `parse_lane.py`) |
| `lane_lemma_review.tsv` | the verdict on each lemma where the rules find two entries with equal right, or were found to link the wrong one: the entry, or none, with the reason; read by `link_lane_lemmas.py` |
| `test_lane_lemmas.py` | unit tests for the rules of `link_lane_lemmas.py`, one case per rule and one per repair, each naming a lemma by its key in `corpus.lemma` and an entry by its node id (optional step, runs after `link_lane_lemmas.py`) |
| `extract_lane.py` | extracts the two Lane source files in `sources/` from the Lane's Lexicon project's database (not part of the build; run only for a new release of that database) |
| `compare_riwayat.py` | aligns all 28 pairs of the eight riwayat word by word and builds `riwayat` and `riwaya_diff`; classifies all 28; `--markdown` rewrites `docs/hafs-warsh.md` (optional step) |
| `riwaya_translit.py` | the transliteration the riwaya comparison runs on; a module, not a build step |
| `root_letters.py` | how a root is written for a reader: `hamza_root()` turns the alif the corpus writes for a root's hamza (`امن`) into ء (`ءمن`); used by the website and by the scripts that print the books' tables; a module, not a build step |
| `test_translit.py` | unit tests for `riwaya_translit`, each case naming a word by `(package, sura, ayah, word)` and cutting it from the source rather than quoting it (optional step, runs before `compare_riwayat.py`) |
| `test_classify.py` | unit tests for the classifier in `compare_riwayat`: one case per class, what the al-Doori control buys, the reverse-pass rescue and the guard that keeps 2:284 farsh (optional step, runs after `compare_riwayat.py`) |
| `farsh_review.tsv` | the verdict on each farsh word pair that reading found to be notation or could not settle, with a reason; read by `compare_riwayat.py` |
| `riwaya_sarf.py` | which (root, form) pairs and which abwab stand in only one of the two riwayat, in both directions; `--only`, `--bab`, `--markdown` for the tables in `docs/sarf-nl.md` ch. 8 |
| `analyses.py` | reproduces every finding in `BEVINDINGEN.md` (`--all`, or one by name); `mushaf` counts what the eight source packages encode, which is where the transliteration's rules come from |
| `sarf_examples.py` | generates the paradigm tables in `docs/sarf-nl.md` from the corpus: by root type (default), and `abwab`, `forms`, `quad`, `bab-paradigms`, `form-paradigms` |
| `sarf_video.py` | the film of the sarf book: writes `video/sarf_data.js` (every count and Quranic example the film shows) from the database, then renders `video/sarf.mp4` with `video/render.cjs`; `--data` for the data alone, `--stills` for single frames |
| `site/build_site.py` | the website: every document, and a page for every sura, verse and root, Lane's articles on the root pages, as static HTML in `_site/`; needs `site/requirements.txt`; not a build step |
| `nahw_examples.py` | generates the tables in `docs/nahw-nl.md` from `syntax`, `corpus` and `riwaya_diff`: `relations`, `nawasikh`, `cases`, `muqaddar`, `faail`, `rel <label>`, `irab-diff`, `irab-book`, `irab-mabni` |

`docs/hafs-warsh.md` is the reviewable form of the riwaya comparison: the
classification with its counts, and every farsh difference with its verse.
It is generated by `compare_riwayat.py --markdown`, so it is never edited by
hand.

`docs/sarf-nl.md` is a textbook of Arabic morphology (sarf) in Dutch, in
twenty-one chapters from the definition of a word to i'lal, with its examples
and counts drawn from this database. An English version is planned.

`video/` holds a film of that book: about five silent minutes in seventeen
scenes, Dutch on screen, with root letters, added letters and the vowel that
decides a form each in their own colour. `video/sarf.html` is the film itself
and plays in any browser; `render.cjs` draws it frame by frame into an mp4.
Its figures and its Quranic examples sit in `video/sarf_data.js`, which
`sarf_video.py` writes from the database and the `film figures` check in
`validate.py` reads back. A claim the film makes in words -- that both of the
two commonest verbs are weak, that no root fills the whole paradigm -- is
tested by the script, which stops when the data no longer bears it out. The
mp4 is not committed: a video does not compress against its previous
version, so every render would add its full size to the history, and one
command makes it again.

`docs/nahw-nl.md` is its companion on syntax (nahw), in twenty-two chapters
from i'rab and bina' to the sentence as a building block. Its relation counts
come from the Extended Quranic Treebank and its case counts from the corpus.
It closes on the 38 places where Hafs and Warsh read the i'rab ending itself
differently -- the same consonants, two analyses of the sentence -- and those
places recur throughout the book at the chapter each one belongs to. The
`nahw book examples` check in `validate.py` reads the book back and looks
every example up again, so a rebuild cannot leave it quoting figures the
database no longer holds.

### Leaving a remark on a book

To mark something in either book as needing work, put an HTML comment at the
spot it is about, opening with `@claude:`

```markdown
<!-- @claude: dit klopt niet voor vorm X, die heeft يَ- -->
```

It is invisible in the rendered markdown and it travels with the sentence, so
the anchor cannot go stale the way a line number or a quoted phrase in a list
beside the file does — it *is* the place. Multi-line is fine; the marker has to
open the comment.

The `open remarks` check lists every one of them on every run of `validate.py`,
which is what stops them being forgotten. An open remark warns rather than
fails, because a remark is not a defect in the data; an empty one fails, since
a marker with nothing after it says only that something was meant. Acting on a
remark means deleting it in the same commit — the deletion is the record that
it was handled, and git keeps the history.

`docs/sibawayh-nl.md` is a background piece, in Dutch, on Sibawayh and his
Kitab: who he was, what the book contains, why the dates of his life are
disputed, and how the book became the canon. It backs the footnote in chapter
1 of the sarf book and cites no figures from the database.

`SOURCES.md` records the provenance of every source: what it is, where it was
obtained, which edition, under what licence, which script loads it into which
table, and — separately — what this project derived rather than sourced. Read it
before citing any figure from this database.

`BEVINDINGEN.md` (Dutch) is the analytical companion to this file: what the
data turned out to say. Word counting under two definitions, what does and does
not carry a root, when one written form is two different words, frequency and
coverage, juz Amma as a starting point for learning, why the lexically richest
juz is not the most useful one, and the wujuh findings including the cases where
the four works disagree. Every figure in it is produced by a named analysis in
`analyses.py`, so it can be re-derived rather than trusted.

`OBSERVATIES.md` (Dutch) records findings from the data: counts, distributions,
what the kalima/lemma distinction changes about them, and what the four wujuh
works do and do not agree on.

## Sources

**Quranic Arabic Corpus, morphology version 0.4** — Copyright (C) 2011 Kais
Dukes, University of Leeds. GNU General Public License. Built on the verified
Arabic text of the Tanzil project. <https://corpus.quran.com>. The raw file
`quranic-corpus-morphology-0.4.txt` is included verbatim, including its copyright
block; its terms require that the source is credited and linked.

The four wujuh works are OpenITI mARkdown releases of Shamela and JK
digitizations. Edition details are taken from the `#META#` headers of the source
files.

| File | Work | Author | Edition |
|---|---|---|---|
| `sources/tasarif.txt` | *at-Tasarif li-tafsir al-Quran mimma ishtabahat asma'uhu wa-tasarrafat ma'anihi* | Yahya ibn Sallam al-Taymi al-Basri al-Qayrawani (d. 200 AH / 815 CE) | al-Sharika al-Tunisiyya li-l-Tawzi', 1979. Shamela_0011783 |
| `sources/askari_wujuh_src.txt` | *al-Wujuh wa-l-Naza'ir* | Abu Hilal al-Hasan ibn Abd Allah ibn Sahl al-Askari (d. ca. 395 AH / 1005 CE) | ed. Muhammad Uthman, Maktabat al-Thaqafa al-Diniyya, Cairo, 1st ed., 1428/2007. Shamela_0037586 |
| `sources/damaghani_qamus.txt` | *Qamus al-Quran*, i.e. *Islah al-wujuh wa-l-naza'ir fi l-Quran al-karim* | al-Husayn ibn Muhammad al-Damaghani (d. 478 AH / 1085 CE) | ed. Abd al-Aziz Sayyid al-Ahl, Dar al-Ilm li-l-Malayin, Beirut, 3rd ed., 1980. Shamela bkid 34085 |
| `sources/ibnjawzi_nuzhat.txt` | *Nuzhat al-A'yun al-Nawazir fi ilm al-wujuh wa-l-naza'ir* | Jamal al-Din Abu l-Faraj Ibn al-Jawzi (d. 597 AH / 1201 CE) | ed. Muhammad Abd al-Karim Kazim al-Radi, Mu'assasat al-Risala, Beirut, 1st ed., 1404/1984. Shamela_0006334 |
| `sources/ibnjawzi_nuzhat_jk.txt` | same work, second digitization, used only by `substantiate_jk.py` | | same edition, typed independently. JK_007134 |

The OpenITI files carry no license field in their `#META#` headers. OpenITI
generally releases its corpus under CC BY-NC-SA 4.0, but the underlying printed
editions are modern and their status is not settled by that; check before
redistributing. See <https://openiti.org>.

**Lane's Arabic–English Lexicon** — E. W. Lane, *An Arabic–English Lexicon*,
Book I in eight parts, London: Williams and Norgate, 1863–1893; parts 6–8
edited by Stanley Lane-Poole. Long in the public domain. The digitization is
the Perseus Digital Library's (Tufts University), licensed CC BY-SA 3.0 US; the
text here is that digitization as corrected and restructured by the Lane's
Lexicon project, `lexicon.sqlite` of LexiconDatabase v1.0.9
(<https://github.com/laneslexicon/LexiconDatabase>), GPL v3. `sources/lane_roots.tsv`
and `sources/lane_entries.jsonl.gz` hold two of its tables, values unaltered;
`SOURCES.md` has what was left out and what was checked against the Perseus
TEI.

### Why these four, and not more

Two further wujuh works were looked for and are not available: al-Hiri
(d. 431 AH) and Muqatil ibn Sulayman's independent *Wujuh* work. Both were
searched for exhaustively across the whole of OpenITI — 36 century repositories,
13,364 text versions — and neither is there. Al-Askari was the last complete
wujuh text still to be had, so the layer is as wide as the available digitized
tradition allows.

Mining a *tafsir* instead was investigated as a way to widen sense coverage
beyond what the wujuh works themselves cite, using al-Tabari's *Jami al-bayan*.
It was measured and rejected: extracting sense assignments from running
commentary reached about 35% precision at a recall ceiling of about 35%. That is
far below the standard the rest of this layer is held to, so no tafsir is used.

## Known limitations

Most of what follows concerns the `wujuh` layer, because it is the layer with
the most ways to be misread. For what each layer does and does not cover, see
**Coverage** above; for what a source states versus what this project derived,
see `SOURCES.md`.

**The wujuh layer only labels the verses the authors themselves quote.** It is
evidence for a sense, not a full sense-annotation of the Quran. The 450 roots
covered occur 35,903 times in the corpus; only 6,415 of those occurrences (18%)
sit in a verse that a wujuh row points at, and only 5,137 (14%) in one a
`high`-confidence row points at. Every other occurrence of a polysemous word is
unlabelled — the database does not know which *wajh* applies there. At word
level the linkage is tighter but narrower still: 9,899 rows name a specific
word, covering 5,337 distinct corpus segments.

**Filter on `confidence` before counting anything.** 2,622 rows (21%) are `low`,
i.e. candidate lists in which at most one row per citation is the verse the
author meant. Counting them as attestations inflates the frequent, generic
phrases most: the single widest citation contributes 152 rows on its own.

**Roots in the `wujuh` table are inferred, not read.** The classical works index
by headword, not by root, so `add_wujuh.py` derives the root from the roots the
cited verses actually contain. Entries on particles get none, since a particle
has no root and whatever root its verses offer is an artefact, and the inference
misfires on headwords the digitization typo'd; 848 rows carry no root. Check the
`headword` before trusting a `root_ar` on a small entry.

**One verse can appear more than once for the same sense** when an author quotes
two different fragments of it, and joining `wujuh` to `corpus` on
(surah, ayah, root_ar) multiplies rows further when a verse contains several
segments of the root. Use `DISTINCT`, aggregate, or join on `corpus_id`.

**Not every parsed sense reaches the table.** The parsers produce 1,121 entries
and 5,246 senses; the `wujuh` table holds 1,083 entries and 4,951 senses. The
difference is entries and senses all of whose citations failed to resolve, or
that carry no citation at all. Sense numbers can therefore have gaps.

**The four works do not agree, and are not meant to.** They differ in how many
wujuh a word has, in the order of the senses, and in which verse illustrates
which sense: for خير Ibn al-Jawzi lists 19 senses, al-Askari 10, Ibn Sallam 8
and al-Damaghani 7. Of the 450 roots, 169 are covered by a single work, 128 by
two, 87 by three and 66 by all four. Treat `work` as a dimension, not as
replicate measurements — and use `sense_alignment` when the question is what the
works have in common.

**Parsing is imperfect on both layers.** Glosses are extracted with regular
expressions from continuous prose and are sometimes truncated or missing (224
rows have none); the al-Damaghani digitization degrades badly in its second half
and the parser leans on fallbacks there; al-Askari lists his wujuh in running
prose in about a dozen entries, where nothing is parsed rather than guessed.
`kalima_type` and `wazifa` are derived from the corpus' own tagging and inherit
its analytical choices, which are one defensible reading among several. For the
waw that has been measured against four books of i'rab, see *The function of the
waw* under `wazifa`.

**Al-Nahhas is one grammarian, and an early one.** The `irab` table holds his
argument, not a consensus: where he weighs the Basrans against the Kufans, both
positions are in the passage and neither is marked as settled. He is also
selective by design — a verse absent from the table is one he saw no question
in, which is itself a judgment.

**The treebank is an analysis.** `syntax` gives one dependency parse per verse,
including 11,157 elements the grammarians read into the text but that are not
written. Those are defensible readings, not observations; the *khabar mahdhuf*
is posited as an empty position without reconstructing which word was left out,
which is the honest choice but means the table cannot answer what that word
would be.

**Eight riwayat is not the qiraa'at.** `riwaya_diff` compares eight
transmissions from four of the seven readers — Nafi', Ibn Kathir, Abu 'Amr and
'Asim. Of the seven, Ibn 'Amir, Hamza and al-Kisa'i are absent, as are the
three that make up the ten (Abu Ja'far, Ya'qub, Khalaf) and the shawadhdh. All
eight are mutawatir and none is the baseline; the morphological layers of this
database describe Hafs only, because that is what the corpus annotates, and
`riwaya_sarf.py` is where the consequences of that are worked out in both
directions. All 28 pairs are classified by rule, but only Hafs–Warsh has also been read
word by word, so the other 27 farsh figures are upper bounds and say so
through `reviewed = 0`. None of it says anything about the three readers whose
text is not here. Every farsh word pair of the read pair has a verdict in
`farsh_review.tsv`; what could not be settled carries `kind = 'onzeker'` rather
than being decided by default.

**The `verses.text_ar` column is a reconstruction.** It is the corpus' segment
forms joined back together, not an independently sourced mushaf text. The only
mushaf texts in this repository are the eight riwaya CSVs under `sources/`, and
they are not what `verses` is built from.

**Lane numbers the verses of the Quran differently.** His references ("Kur
xi. 46") follow the European numbering of his day, not the Kufan count this
database uses throughout, and the two part ways inside many suras. Under the
root زبر Lane cites a reading in "Kur iv. 161 and xvii. 57"; in this database
those verses are 4:163 and 17:55, and his "xi. 46" is 11:44. Nothing in
`lane.db` converts them: a Lane reference cannot be joined to `verses` as it
stands.

**Lane's coverage thins out after qaf.** The main text from qaf on was
published from Lane's drafts,
and for whole runs of roots it says only "See Supplement"; the edition drops
those pointers, so such a root links to its Supplement article where there is
one and has no article where there is not. That is 12 of the 17 roots
without an article, each with its run named in `lane_root_review.tsv`, and
all 17 are rare: they carry 38 of the 49,968 stems that have a root. The
drafts also leave out many of a root's words, which is where most of the
lemmas without an entry of their own are (`none` in `lane_lemma_map`).

**A word's entry is found by comparing spellings.** Spelling is not meaning:
the corpus writes ذَنب without a vowel on the nun, and Lane has ذَنْبٌ, the sin,
and ذَنَبٌ, the tail. Where two entries fit, the build stops until
`lane_lemma_review.tsv` decides; but a rule that finds one wrong entry finds it
with confidence. Every link of the weakest rule, `text`, was read, and samples
of the others; what was wrong is corrected, in the rules or in the review
file, and what nobody read may still hold an error. The link also follows the
corpus' lemma, and the corpus sometimes files two words under one: its
أَغْنَىٰ holds the form IV perfect and four imperfects of form I, which share
one entry.

**Word order is unreliable where the edition rebuilt a phrase.** Where Lane
marks a word inside a quoted Arabic phrase with an arrow (it has its own
entry), the Perseus transcription keeps the phrase in reading order in some
places and in the order of the printed line in others, and the edition
reorders every such phrase by one rule. There are 4,726 places where an
arrowed word sits inside a longer phrase (`rebuilt_phrases`). Of the 102 that
quote the Quran word for word, the edition's order is the mushaf's in 87 and
the other order in 15. Read those phrases against the page (`page`) before
quoting them.

**The pages are derived.** `page` comes from the page breaks inside the
entries. Checked once against the Perseus TEI, it agrees for 98.6% of the
entries; where it does not, it is one to five pages early, in runs where the
edition lost a page break. See `SOURCES.md`.
