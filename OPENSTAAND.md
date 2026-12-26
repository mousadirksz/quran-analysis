# Openstaand

Wat er nog ligt, en bij wie. Dit bestand staat in de repo omdat een sessie
verdwijnt en dit niet.

## Voor de eigenaar — kan hier niet gedaan worden

**Vier branches opruimen.** Alle vier zijn ze klaar:

| branch | waarom weg |
|---|---|
| `mousadirksz-patch-1` | gemergd via #25 |
| `claude/repo-malware-scan-4yqtmo` | zijn verandering zit al in `main` via #1 |
| `archive/pre-db-purge-2026-09-11` | uitweg voor een herschrijving die niet doorging |
| `archive/pre-db-purge-malware-scan` | idem |

`claude/repo-malware-scan-4yqtmo` verdient een woord, want hij heeft hier
eerder voor verwarring gezorgd. Hij haalt de vrije SQL-pagina uit `app.py`,
en dat lijkt ongemergd werk. Dat is het niet: dezelfde verwijdering zit sinds
15 augustus 2026 in `main` via `bcf728c` (#1). De branch takt af van de
allereerste commit, dus `git diff main...branch` toont zijn eigen
verwijdering en niet wat `main` zou missen — daar ging het mis. De maat die
wél antwoord geeft is de droogloop:

```
git merge-tree --write-tree main claude/repo-malware-scan-4yqtmo
  → dezelfde boom als main: de merge verandert geen enkel bestand
```

Verwijderen lukt niet vanuit deze omgeving: de proxy geeft 403 op het
verwijderen van een branch. *Branches → prullenbak* doet het in vier klikken.

**Twee klassieke iʿrāb-bronnen erbij.** Gewenst zijn al-ʿUkbarī's *al-Tibyān fī
iʿrāb al-Qurʾān* en Makkī al-Qaysī's *Mushkil iʿrāb al-Qurʾān*. Het wachten
was op de directe adressen; die zijn er sinds 26 december 2026, uit de index van
OpenITI:

- al-ʿUkbarī: `https://raw.githubusercontent.com/OpenITI/0625AH/master/data/0616MuhibbDinCukbari/0616MuhibbDinCukbari.TibyanFiIcrabQuran/0616MuhibbDinCukbari.TibyanFiIcrabQuran.Shamela0022928-ara1`
- Makkī: `https://raw.githubusercontent.com/OpenITI/0450AH/master/data/0437MakkiIbnHammushQaysi/0437MakkiIbnHammushQaysi.MushkilIcrabQuran/0437MakkiIbnHammushQaysi.MushkilIcrabQuran.Shamela0005538-ara1`

Wat rest is een ontleder per boek, zoals `parse_irab.py` voor al-Naḥḥās.

## Een modelkeuze, voor wie het Arabisch kent

**Twee uṣūl-kenmerken in één rij.** De indeler geeft één klasse per rij. Waar
twee kenmerken in hetzelfde woord samenkomen — `لaكuمU` tegenover `للaكuم`, de
ene kant verbindt de mīm, de andere draagt een shadda van het woord ervóór —
vuurt geen van beide regels en valt de rij door naar farsh. Elk van de twee
apart zou wél herkend worden.

Het raakt zes van de 28 paren en 650 rijen: 25% van de farsh-lijst bij
al-Bazzī–al-Sūsī en Qunbul–al-Sūsī, 15% bij de twee al-Dūrī-paren, en een paar
procent bij de twee van Warsh. In de oorspronkelijke tien paren komt de vorm nul
keer voor, dus geen eerder gepubliceerd cijfer is erdoor geraakt.

Dat het mechanisme bestaat, blijkt uit `strip_usul`: de idghām kabīr mág daar al
samengaan met wat er verder overblijft ("de idghām komt niet altijd alleen").
Wat de juiste indeling is, is geen programmeervraag: is zo'n plaats één rij met
twee klassen, of twee rijen, of blijft hij farsh omdat de combinatie zelf
woordspecifiek is? Dat hoort de eigenaar te beslissen; daarna is het werk klein.

## Gaten in de annotatie van het corpus

**Majhūl zonder `voice = 'PASS'`.** Bij het tellen van de abwāb voor het
filmpje (`sarf_video.py`) kwamen drie passieve vormen boven die het corpus als
bedrijvend laat staan: 4:140 يُكْفَرُ, en 21:47 en 36:54 تُظْلَمُ. Dezelfde vormen
staan elders wél als PASS: يُكْفَرُ in 3:115, تُظْلَمُ in 2:272, 2:279, 4:77 en
8:60. De 1.140 majhūl-vormen in hoofdstuk 11 van het ṣarf-boek zijn dus een
ondergrens, en het filmpje zegt daarom "als majhūl geannoteerd".

**Vorm IV zonder `verb_form`.** 2:233 يُرْضِعْنَ staat zonder vorm, met als
lemma de vorm zelf, terwijl de vijf andere plaatsen van أَرْضَعَ vorm IV dragen.

Hoeveel van beide er in totaal zijn, is niet uitgezocht. De voor de hand
liggende toets -- een werkwoord zonder vorm waarvan het voorvoegsel een ḍamma
draagt, is een passief -- vangt de tweede soort mee, dus de twee moeten eerst
uit elkaar gehaald worden. Het corpus zelf corrigeren hoort niet in deze repo;
wat wel kan is een correctielijst zoals `add_kalima_type.py` die per lemma heeft.

**De functie van de waw.** Van 130 waws is de functie nagelezen in vier
iʿrāb-boeken, en op 99 plekken week het corpus af (`waw_review.tsv`; README,
`wazifa`). De andere waws van soera 1 en 78 tot en met 114 zijn met de boeken
vergeleken en gaven geen reden om iets te veranderen. De eden en de waws die
maʿiyya of zāʾida zijn, zijn in de hele Qurʾān opgezocht. De overige 9.208 staan
nog zoals het corpus ze geeft.

Daar valt nog veel te doen. Een script dat de vier boeken doorzoekt, vond op
5.039 van die plekken een antwoord in minstens drie boeken. Op 668 plekken
noemen drie of meer boeken samen een andere functie dan het corpus:

| het corpus | de boeken | plekken |
|---|---|--:|
| ʿaṭf | istiʾnāf | 315 |
| istiʾnāf | ʿaṭf | 199 |
| ʿaṭf | ḥāl | 88 |
| istiʾnāf | ḥāl | 38 |
| ḥāl | ʿaṭf | 23 |
| ḥāl | istiʾnāf | 4 |
| ʿaṭf | qasam | 1 |

Die zijn met opzet niet overgenomen, want een script leest niet foutloos. In een
steekproef van dertig koos het er één verkeerd (3:54, het tweede woord), en een
andere hoort niet bij een telling thuis: bij 3:7 وَٱلرَّٰسِخُونَ lezen de boeken ʿaṭf
en het corpus istiʾnāf, en dat is een bekend meningsverschil over de uitleg van
het vers (al-Naḥḥās bespreekt het, tabel `irab`). Wat nodig is: elke plek lezen
en in `waw_review.tsv` zetten, en plekken zoals 3:7 aan een leraar voorleggen.

Van de فَ is nog niets vergeleken. Het corpus noemt haar 1.891 keer istiʾnāf,
517 keer ʿaṭf en 155 keer zāʾida, en daar kan hetzelfde aan de hand zijn.

## Beslissingen, geen fouten

Deze kwamen uit de audit van 8 september 2026 en zijn bewust niet uitgevoerd,
omdat ze de eigenaar toekomen.

- **`quran.db` blijft getrackt.** Besloten op 11 september 2026, nadat de
  kosten voor het eerst echt gemeten zijn in plaats van geschat. De schatting
  die hier eerst stond — "twintig versies, samen ongeveer 263 MB" — was ruim
  een factor tien te hoog.

  | | |
  |---|--:|
  | hele historie, optimaal gepakt, mét alle 27 db-versies | 51 MB |
  | dezelfde historie zonder de database | 11 MB |
  | wat de 27 db-versies dus kosten | ~40 MB, ~1,5 MB per versie |
  | wat `git clone` van GitHub vandaag haalt | 107 MB in 9 seconden |

  Een SQLite-bestand dat telkens een beetje verandert delta-comprimeert goed
  tegen zijn vorige versie; daarom kost een versie ~1,5 MB en geen 64. GitHub
  stuurt 107 MB omdat zijn pack minder strak is dan een verse `git gc`, niet
  omdat er meer in zit.

  De 406 MB waar deze afweging mee begon, was een eigenschap van de container
  waarin eraan gewerkt werd: 537 losse objecten, nooit gepakt. `git gc` bracht
  dat naar 52 MB en veranderde geen enkele commit.

  Daarmee valt de afweging anders uit dan hij leek. Negen seconden en 107 MB
  is geen prijs die iemand voelt, en ertegenover staat dat je de repo kunt
  klonen en meteen kunt queryen. Het alternatief — de geschiedenis herschrijven
  naar ~11 MB — verandert elke commit-SHA en dwingt elke bestaande kloon
  opnieuw, voor een eenmalige besparing van 96 MB. Niet waard.

  Terugkomen op deze beslissing als de kloon richting een paar honderd MB
  loopt, of als de database veel vaker gecommit gaat worden dan tot nu toe.
  Dan is `git rm --cached quran.db` plus een GitHub Release met de database als
  bijlage de eerste stap, en pas daarna een herschrijving.
- **`quran_analysis.ipynb`** (515 KB, opgeslagen uitvoer, ongewijzigd sinds de
  eerste commit) en **`unrar-0.4-py3-none-any.whl`** (een derde-partij-wheel
  waar niets naar verwijst) staan in de repo. README noemt ze nu bij naam en
  zegt dat geen van beide nodig is om te bouwen of te queryen; of ze weg
  moeten is een keuze.

## Wat de audit nooit heeft bekeken — inmiddels alsnog gedaan

De audit van 8 september strandde op een sessielimiet met 15 van de 560 agents
klaar. Drie dimensies zijn toen nooit begonnen. Ze zijn daarna alle drie met de
hand gedaan, en de eerste twee hebben er een controle aan overgehouden die
voorkomt dat het opnieuw wegdrijft:

1. **Unicode en Arabisch** — afgedekt door de controle `Arabic quotations`:
   426 citaten, codepoint voor codepoint tegen de acht mushaf-bestanden,
   vergeleken op NFC. Vond drie fouten, waarvan twee ouder dan de audit.
2. **Schemadocumentatie** — afgedekt door `schema documentation`: 15 tabellen
   en views, 144 kolommen, alle in README genoemd. `syntax` miste er tien.
3. **Klassieke claims** — met de hand nagelopen; laat zich niet
   automatiseren. Alle sterfjaren van de acht riwaayaat, hun vier qurraa- en
   de negen klassieke werken in `SOURCES.md` bleken de standaardwaarden. Vier
   dingen klopten niet: Mauritanië leest Warsh en niet Qālūn; al-Naḥḥās was
   niet de eerste van zijn genre (al-Zajjāj, bij wie hij studeerde, ging hem
   voor); "5.114 passages" zijn 4.535 passages in 5.114 rijen; en dat de
   literatuur Ḥafṣ–Shuʿba en Qālūn–Warsh "aanwijst" als de verst uiteenlopende
   paren was sterker gezegd dan te verantwoorden viel.

Wat hier niet mee gedekt is: de uṣūl-toeschrijvingen rusten op de meting in
deze repo (al-Dūrī als controle voor de idghām kabīr van al-Sūsī splitst 1.152
tegen 5, silat al-mīm bij al-Bazzī en Qunbul, iskān van de hāʾ bij Qālūn,
al-Dūrī en al-Sūsī). Die metingen komen overeen met wat de handboeken geven,
maar de repo citeert geen handboek — dat blijft werk voor wie het wil naslaan.

Het volledige rapport met de bewijsvoering per bevinding, en welke van de 202
zijn nagetrokken en gerepareerd, staat op
<https://claude.ai/code/artifact/0509e509-18d8-4b71-a9e5-777598338802>.
