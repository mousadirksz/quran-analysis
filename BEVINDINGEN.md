# Bevindingen

Wat de analyse van deze database heeft opgeleverd, met per bevinding de
analyse die het cijfer reproduceert. Draai `python3 analyses.py --all` om alles
opnieuw te berekenen, of `python3 analyses.py <naam>` voor een enkele.

Waar de wujuh-laag wordt aangehaald geldt `confidence = 'high'`, tenzij anders
vermeld: de lagere niveaus zijn kandidaatlijsten, geen attestaties.

---

## 1. Wat tel je eigenlijk? (`basics`, `kalima`)

De vraag "hoeveel woorden heeft de Quran" heeft twee verdedigbare antwoorden,
en het verschil is niet triviaal.

| Eenheid | Aantal |
|---|---|
| Soera's | 114 |
| Verzen | 6.236 |
| **Geschreven woorden** (spatie-gescheiden blokken) | **77.429** |
| **Segmenten / kalimat** (grammaticale bouwstenen) | **128.219** |
| Unieke roots | 1.642 |
| Unieke lemma's | 4.844 |

Een *geschreven woord* is wat in de moeshaf tussen twee spaties staat. Een
*segment* is de kleinste grammaticale bouwsteen. Het Arabisch plakt kleine
woordjes vast: وَلَهُمْ is één geschreven woord maar drie segmenten
(وَ + لَ + هُمْ).

Dat segment-niveau valt vrijwel samen met de **kalima** van de klassieke
grammatica. لَهُمْ is per definitie twee kalimat: لَ is een *harf* en هُمْ een
*ism* — twee van de drie woordsoorten, dus onmogelijk één woord. De corpus
kent elk segment zijn eigen woordsoort toe, wat alleen zinvol is als elk
segment een zelfstandig grammaticaal woord is.

**Vanuit nahw-oogpunt telt de Quran dus 128.189 kalimat** (128.219 minus de 30
muqatta'at-reeksen, die in geen van de drie klassen vallen). De 77.429 zijn
rasm-eenheden, geen kalimat.

Er is nog een derde antwoord. De *damir mustatir* — het هُوَ dat volgens de
grammatici in يَكْتُبُ verborgen zit — is *muqaddar*: verondersteld, niet
geschreven. De corpus annoteert alleen wat er staat, maar de treebank (deel 10)
poneert die elementen wel. Tel je ze mee zoals de grammatici doen, dan komt de
Quran op **139.376 kalimat**. Zichtbare onderwerpssuffixen
(كَتَبُوا۟ = fi'l + waw al-jama'a) tellen in alle drie de tellingen mee.

### Verdeling over de drie klassen

| Soort | Voorkomens | Aandeel | Unieke lemma's |
|---|---|---|---|
| Ism | 62.747 | 48,9% | 3.325 |
| Harf | 46.086 | 35,9% | 46 (+ ~16 aangehecht) |
| Fi'l | 19.356 | 15,1% | 1.475 |
| Muqatta'at | 30 | 0,02% | — |

Bijna de helft van de Quran bestaat uit *asma'*, en voornaamwoorden alleen al
(24.685) zijn goed voor bijna een vijfde van alle kalimat — meer dan alle
werkwoorden samen.

## 2. Root, lemma, woordvorm (`basics`, `root-coverage`)

- **Root**: de abstracte wortel van meestal drie medeklinkers, het semantische
  DNA van een woordfamilie (ك-ت-ب = alles rond schrijven). Zelf geen
  uitspreekbaar woord.
- **Lemma**: de woordenboekvorm van een concreet woord (كِتَٰب "boek",
  كَتَبَ "schrijven", كَاتِب "schrijver" — drie lemma's, één root).
- **Woordvorm**: wat er in de tekst staat, verbogen of vervoegd.

Hiërarchie: 1.642 roots → 4.844 lemma's → alle woordvormen.

Gebroken meervouden zijn in deze corpus **aparte lemma's**: رَجُل (man) en
رِجَال (mannen) staan los van elkaar, terwijl het tweevoud رَجُلَيْنِ wel onder
رَجُل valt. Dat verklaart mede waarom er bijna drie lemma's per root zijn.

### Wat heeft wel en geen root

| Soort | Met root | Totaal | Lemma's met root | Lemma's zonder |
|---|---|---|---|---|
| Fi'l | 19.356 | 19.356 | 1.475 | 0 |
| Harf | 0 | 46.086 | 0 | 46 |
| Ism | 30.612 | 62.747 | 3.182 | 143 |

Het patroon is precies wat de *sarf*-theorie voorspelt: **elk werkwoord heeft
een root, geen enkel harf heeft er een**, en de ism zit ertussenin. De 143
rootloze ism-lemma's zijn de damaa'ir, mawsulaat, ishara-woorden, versteende
zuruf (إِذَا, إِذ, مَع) en vooral **niet-Arabische eigennamen** (مُوسَىٰ,
إِبْرَاهِيم, فِرْعَوْن) die per definitie buiten het wortelsysteem vallen.
Arabische namen als مُحَمَّد (ح-م-د) hebben er wél een.

In unieke lemma's: 96,1% heeft een root. In de lopende tekst: **39,0%**. Het
semantische gewicht zit in vier op de tien woorden; de overige zes zijn
grammaticaal bindweefsel uit een klein, versteend, rootloos vocabulaire.

## 3. Eén vorm, meer dan één woord (`ambiguity`)

Wanneer is iets een ander woord en wanneer een andere betekenis? Drie niveaus,
met drie verschillende toetsen — alle drie apart queryable in de database.

**Verschillende kalima-klasse = ander woord.** مَا als *ism* en مَا als *harf*
zijn categorisch verschillend: een ism heeft *i'rab*-positie, een harf niet.
Slechts **twee** lemma's overschrijden deze grens: مَا en إِذَا.

**Verschillende functie binnen één klasse = ook een ander woord**, op twee
gronden:

- *De 'amal-toets.* مَا/مَن *shartiyya* is *jazima* en regeert twee werkwoorden
  in de *majzum*; de *istifhamiyya* regeert niets. In de nahw is 'amal een
  lexicale eigenschap van het woord zelf.
- *De vormtoets, en die staat in de data.* Na een voorzetsel verliest de
  istifhamiyya haar alif (لِمَ, بِمَ, عَمَّ); de mawsula en masdariyya houden
  hem. Van de 25 alif-loze gevallen zijn er **24 istifhamiyya**. De enige
  uitzondering is 86:5 مِمَّ خُلِقَ, dat de corpus als mawsula tagt terwijl de
  meeste grammatici er istifham lezen — zou dat kloppen, dan is de regel
  uitzonderingsloos. Twee woorden met een verschillende geschreven vorm zijn
  geen één woord.

Op die basis telt de Quran **4.929 verschillende woorden** (onderscheiden op
lemma + kalima_type + wazifa) tegenover 4.844 kale lemma's.

مَا splitst in zeven woorden:

| Klasse | Functie | Aantal |
|---|---|---|
| ism | mawsulah | 1.476 |
| harf | nafiyah | 705 |
| harf | kaffah (إنّما) | 162 |
| ism | istifhamiyyah | 95 |
| harf | masdariyyah | 83 |
| ism | shartiyyah | 23 |
| harf | zaidah | 21 |

**Wujuh zijn iets anders.** De zeventien betekenissen van هدى zijn géén
zeventien woorden — dat is één woord met meerdere betekenissen (polysemie).
Zie deel 7.

Grensgeval: مَن *mawsula* en *shartiyya* liggen semantisch vlak naast elkaar
en de mufassirun twisten geregeld over welke er staat. Taalkundig heet dit
heterosemie: geen zuivere homonymie, maar ook geen gewone polysemie.

## 4. Frequentie (`top-kalimat`, `top-roots`, `huruf`)

De top van de 128.189 kalimat wordt gedomineerd door wat in de traditionele
telling niet eens als woord meetelt:

| # | Kalima | Soort | Aantal | Cum. |
|---|---|---|---|---|
| 1 | وَ | harf | 9.566 | 7,5% |
| 2 | ٱل | harf | 8.377 | 14,0% |
| 3 | هُم | ism | 8.272 | 20,5% |
| 4 | أَنتُم | ism | 5.175 | 24,5% |
| 5 | هُوَ | ism | 3.845 | 27,5% |
| 6 | مِن | harf | 3.226 | 30,0% |
| 7 | فَ | harf | 3.001 | 32,3% |
| 8 | ٱللَّه | ism | 2.699 | 34,4% |
| 14 | قَالَ | fi'l | 1.618 | 43,7% |

- **De top 3 is 20% van de hele tekst.** De top 20 dekt 50,5%, de **top 100
  dekt 72,9%** — wie die honderd woorden kent herkent bijna drie van elke vier.
- Het frequentste werkwoord is قَالَ, passend voor een tekst die grotendeels
  uit weergegeven spraak bestaat.
- Het hele grammaticale skelet draait op ongeveer **60 verschillende huruf**
  (46 zelfstandige lemma's plus ~16 aangehechte), tegenover ~4.800 inhoudelijke
  lemma's.

De وَ heeft in deze database zes functies: 'atf 8.219, isti'nafiyya 1.030,
haliyya 307, **qasam 34** (dan is het een *harf jarr*), ma'iyya 3 en za'ida 1.
Het corpus is de basis, op 99 plekken verbeterd na het nalezen van vier i'rab-boeken
(README, `wazifa`). De eerste drie aantallen zijn een schatting: buiten de
nagelezen plekken kiezen die boeken nog honderden keren anders dan het corpus.

### Roots

| # | Root | Betekenis | Lemma's | Aantal | Cum. |
|---|---|---|---|---|---|
| 1 | ءله | God | 3 | 2.851 | 5,7% |
| 2 | قول | zeggen | 6 | 1.722 | 9,2% |
| 3 | كون | zijn | 3 | 1.390 | 11,9% |
| 4 | ربب | Heer | 4 | 980 | 13,9% |
| 5 | ءمن | geloven | 17 | 879 | 15,7% |
| 6 | علم | weten | 14 | 854 | 17,4% |
| 7 | قوم | staan, volk | 22 | 660 | 18,7% |

De top 25 dekt een derde van alle root-dragende woorden, de top 100 zes-tiende.
De lijst leest als de kernboodschap zelf: God (ءله, ربب) spreekt (قول) tot de
mens over geloof (ءمن) en ongeloof (كفر), kennis (علم), tekenen (ءيي),
boodschappers (رسل), leiding (هدي), barmhartigheid (رحم) en straf (عذب).

**Frequentie en vruchtbaarheid zijn onafhankelijk.** قوم brengt 22 lemma's
voort, ءله maar drie (ٱللَّه 2.699×, إِلَٰه 147× waarvan 34× het meervoud
ءَالِهَة, en ٱللَّهُمَّ 5×). Omgekeerd zijn er zeer frequente roots met precies
één lemma: ءرض (461×), يوم, ءيي, سبل, ءهل, يدي — concrete naamwoorden die in
de Qurantekst nooit een woordfamilie ontwikkelden.

## 5. Djoez Amma (`juz-amma`, `surah-coverage`)

| | Djoez Amma | Hele Quran | Aandeel |
|---|---|---|---|
| Unieke roots | **529** | 1.642 | 32% |
| Unieke lemma's | **849** | 4.844 | 18% |
| Verzen | 564 | 6.236 | 9% |
| Geschreven woorden | 2.308 | 77.429 | **3%** |

Met 3% van de tekst raak je een derde van alle roots aan: de korte Mekkaanse
soera's herhalen weinig en gebruiken veel gevarieerd, beeldend vocabulaire.
Bovendien komen **65 roots en 233 lemma's uitsluitend hier voor** — nergens
anders in de Quran.

Wie Djoez Amma volledig beheerst kent ongeveer **875 woorden**: 849 lemma's,
plus ~14 aangehechte huruf, minus/plus de dubbelgangers die naar functie
uiteenvallen (zoals de vier verschillende مَا's die er voorkomen).

### Is Djoez Amma een goede start om Quran-Arabisch te leren?

Ja, maar niet om de reden die je zou denken.

- Het vocabulaire dekt **83,2% van de hele Quran** — je krijgt het complete
  grammaticale skelet (ḥurūf en ḍamāʾir, samen 55,2% van de segmenten) cadeau.
- Maar als **pure vocabulaire-investering** is het inefficiënt: de 849
  frequentste lemma's van de Quran zouden **92,5%** dekken, en de overlap
  tussen beide sets is maar 382 lemma's. Ruim de helft van het Djoez
  Amma-vocabulaire is relatief zeldzaam.
- Je ziet er maar **263 van de 1.475 werkwoordlemma's**: weinig verhalend
  proza, dus weinig vervoegingsvariatie.
- Stilistisch is het juist het *moeilijkste* register: eden, elliptische zinnen,
  apocalyptische beeldspraak.

Advies dat hieruit volgt: gebruik het als startpunt (motivatie, bestaande
memorisatie, grammaticaal skelet), maar combineer het met gerichte
frequentiestudie.

### Welke soera is daarna het toegankelijkst

Dekkingspercentage van elke soera buiten Djoez Amma, gegeven dat je het
Djoez Amma-vocabulaire kent:

| Soera | Lemma-dekking | Root-dekking | Verzen |
|---|---|---|---|
| 64 At-Taghabun | **87,7%** | 95,0% | 18 |
| 45 Al-Jathiya | 87,2% | 95,2% | 37 |
| 29 Al-Ankabut | 85,5% | 93,2% | 69 |
| 41 Fussilat | 85,4% | 94,3% | 54 |
| 67 Al-Mulk | 84,3% | 92,1% | 30 |
| ... | | | |
| 55 Ar-Rahman | **70,9%** | 87,3% | 78 |

At-Taghabun is thematisch een verlengstuk van Djoez Amma: schepping,
opstanding, *yawm at-taghabun*, geloof en ongeloof. Ar-Rahman staat onderaan
door zijn paradijsbeschrijvingen vol vocabulaire dat nergens in Djoez Amma
voorkomt. Zelfs Al-Fatiha haalt maar 77,1%: op 29 woorden wegen unieke woorden
als نَسْتَعِينُ en ٱلضَّآلِّينَ meteen zwaar.

De bandbreedte is smal (71–88%): élke soera is voor ruim zeven tiende
herkenbaar, want het grammaticale skelet is overal hetzelfde.

## 6. Is de lexicaal meest gevarieerde djoez de nuttigste start? (`juz`)

Nee — en dit is de contra-intuïtiefste bevinding van deze analyse.

Op **lexicale variatie** telt djoez 29 (Tabarak, soera 67–77) nipt meer unieke
roots dan Djoez Amma: 537 tegen 529. De laatste twee djoez tellen er de meeste
van alle dertig; de midden-djoez (10, 11, 24) de minste met ~370. Dat verschil
is een eigenschap van het register: korte, opeenvolgende soera's introduceren
per woord vaker een nieuwe root dan doorlopend verhalend proza, dat een
kernvocabulaire herneemt.

Maar meet je **transferwaarde** — welk deel van de héle Quran je met dat
vocabulaire dekt — dan kantelt de ranglijst compleet:

| Djoez | Lemma's | Dekt van hele Quran | Per lemma |
|---|---|---|---|
| 26 | 783 | **87,4%** | 0,112% |
| 25 | 706 | 87,3% | 0,124% |
| 21 | 699 | 87,1% | 0,125% |
| ... | | | |
| 10 | 637 | 84,3% | 0,132% |
| **30 (Amma)** | 849 | **83,2%** | **0,098%** |

**Djoez Amma staat op transferwaarde helemaal onderaan** — dankzij, niet
ondanks, zijn 849 lemma's. Veel van dat vocabulaire komt zelden elders voor, en
draagt dus weinig bij aan het lezen van de rest. Het rendement per geleerd
lemma is er het laagst van alle dertig; de midden-djoez, waar een kleiner
kernvocabulaire vaker terugkeert, leveren per woord ~35% meer op.

De eerlijke relativering: de bandbreedte is slechts 83–87%. Elke djoez geeft
grofweg hetzelfde fundament. Het verschil tussen de "beste" en "slechtste"
startkeuze is vier procentpunten — verwaarloosbaar tegenover het verschil
tussen wél of niet beginnen.

## 7. Wujuh: één woord, meer betekenissen (`wujuh`, `wujuh-juz-amma`)

De corpus annoteert vorm en functie, maar geen betekenis. Die laag komt uit
vier klassieke werken over *al-wujuh wa-n-naza'ir*, samen vier eeuwen traditie
(200–597 AH). Zie README.md voor de bronnen en de pijplijn.

**7.637 → 12.344 citaatrijen**, 1.083 entries, 450 roots, waarvan 9.899 rijen
gekoppeld aan het concrete woord in het vers. 3.306 canonieke senses, waarvan
**442 door drie of meer werken gedragen**.

De sterkste validatie kwam van هدى: Ibn Sallam (2e eeuw) geeft er 17 wujuh,
Ibn al-Jawzi (6e eeuw) 18 — met vrijwel dezelfde glossen in dezelfde volgorde
(*bayan*, *din al-islam*, *iman*, *du'a*, *ma'rifa/'irfan*, *amr Muhammad*,
*rashad*…). Vier eeuwen overlevering, nagenoeg identiek doorgegeven, langs
drie onafhankelijk gedigitaliseerde teksten en drie eigen parsers.

### Polysemie in Djoez Amma

31 lemma's dragen daar meer dan één wajh (van 137 gelabelde lemma's):

| Lemma | Root | Wujuh | Verzen |
|---|---|---|---|
| إِنسَٰن | ءنس | 10 | 15 |
| أَحَد | ءحد | 6 | 4 |
| كَرِيم | كرم | 6 | 4 |
| دِين | دين | 5 | 3 |

دِين krijgt er drie verschillende betekenissen: *hisab/jaza'* (83:11),
*tawhid/milla* (98:5) en *al-Qur'aan* (107:1, Ibn al-Jawzie).

En breder: **436 van de 849 lemma's** in Djoez Amma (51%) behoren tot een root
die de geleerden ergens in de Quran meerdere betekenissen toekennen.

## 8. Referentiële wujuh (`referents`)

Bij إِنسَٰن gebeurt iets anders dan polysemie: de betekenis blijft "de mens",
maar de exegeten identificeren per vers een andere **persoon**.

| Vers | al-Damaghani | Ibn al-Jawzi |
|---|---|---|
| 79:35 | — | kinderen van Adam |
| 80:17 | 'Utba ibn Abi Lahab | — |
| 80:24 | 'Utba ibn Abi Lahab | **Abu Jahl** |
| 82:6 | Asid ibn Khalaf | **Abu Jahl** |
| 86:5 | **Abu Talib** | **Abu Jahl** |
| 89:15, 89:23 | Umayya ibn Khalaf | **Abu Jahl** |
| 90:4 | Kalada ibn Asid | **Abu Jahl** |
| 95:4 | Hisham óf al-Walid ibn al-Mughira | al-Walid ibn al-Mughira |
| 96:6 | Abu Jahl | Abu Jahl ✓ |
| 100:6 | Qaraz ibn 'Abdallah | Qarat ibn 'Abdallah ✓ |

Ibn al-Jawzi noemt Abu Jahl in tien van zijn dertien identificaties;
al-Damaghani spreidt veel breder en noemt hem één keer. Ze zijn het maar
tweemaal eens. Het scherpste geval is 86:5, waar al-Damaghani **Abu Talib**
leest — de oom die de Profeet beschermde — en Ibn al-Jawzi Abu Jahl.

**De traditie kent dit onderscheid zelf.** Ibn al-Jawzi schrijft in zijn
inleiding dat sommige samenstellers woorden opnamen "waarvan de betekenis op
alle plaatsen één is — zoals *al-balad*, *al-qarya*, *al-madina*, *ar-rajul* en
**al-insan** — behalve dan dat met *al-balad* in dit vers een ander *balad*
bedoeld is dan in dat vers", en dat zij die behandelden "naar het model van de
échte wujuh wa-naza'ir" (*al-haqiqiyya*). Hij noemt precies dit geval, en neemt
het toch op omdat zijn voorgangers dat deden.

Een `wajh_type`-laag (semantisch / referentieel / grammaticaal) is daarmee op
de traditie zelf te funderen. Niet gebouwd: naamdetectie alleen haalt 1,5% van
de senses, en een volledige classificatie zou interpretatiewerk vergen dat niet
op bronnen te baseren is.

## 9. Wat er bewust niet in zit

Eerst het overzicht: elke laag dekt een ander deel van de mushaf, en die
verschillen zijn groot. Dat een vers in een laag ontbreekt betekent dat de
database er niets over zegt — niet dat er niets over te zeggen valt.
`analyses.py dekking` drukt deze tabel af uit de database zelf.

| laag | verzen | dekking | wat erbuiten valt |
|---|--:|--:|---|
| `word_glosses` | 6.236 | 100% | niets: elk geschreven woord is geglosseerd |
| `syntax` (EQTB) | 6.236 | 100% | niets, maar het is één ontleding, geen feit |
| `irab` (al-Nahhas) | 5.108 | 82% | de 1.128 verzen waar hij geen vraag ziet |
| `wujuh` | 3.635 | 58% | verzen die geen van de vier werken citeert — en binnen een gedekt vers alleen het geciteerde woord |
| `riwaya_diff`, farsh | 451 | 7% | verzen waar Hafs en Warsh gelijk lezen |

Binnen het corpus zelf dragen 27.947 van de 77.915 stems geen root (36%): de
partikels, de voornaamwoorden en de namen die het corpus onontleed laat. Van de
1.642 unieke roots heeft 450 (27%) een ingang in een wujuh-werk.

Waar helemaal geen laag voor is:

- **Sense-labels per voorkomen.** De klassieke werken citeren voorbeeldverzen,
  geen uitputtende dekking: 13,9% van de voorkomens van polyseme roots is
  gelabeld. Tafsir-mining op al-Tabari is geprototypeerd en **gemeten op ~35%
  precisie bij een recall-plafond van ~35%** — afgewezen, omdat een kolom die
  in twee van de drie gevallen fout is de waarde ondermijnt van een laag
  waarvan het hele punt is dat elke rij herleidbaar is tot een genoemde
  autoriteit en een geciteerd vers.
- **Meer klassieke bronnen.** al-Hiri (431 AH) en Muqatils zelfstandige
  *Wujuh* zijn uitputtend gezocht in alle 36 OpenITI-eeuwrepositories
  (13.364 versies) en bestaan daar niet. al-Askari was de laatste beschikbare
  volledige wujuh-tekst.
- **Betekenisverschillen binnen één woordsoort** die de klassieke werken niet
  behandelen. De database kent alleen wat een bron zegt.
- **Een vertaling van de Qoeraan.** De Engelse glossen zijn woord-voor-woord
  hulp, bewust letterlijk; als lopende tekst lezen ze slecht en als vertaling
  moeten ze niet gepresenteerd worden.
- **Tafsir**, in welke vorm dan ook.
- **Elke qiraa-a buiten die van Ibn Kathier, Aasim, Aboe 3Amr en Naafi3.** De
  acht riwaayaat die het mujammaʿ uitgeeft staan er inmiddels alle acht in;
  Ibn 3Aamir, Hamza en al-Kisaa-ie van de zeven staan er niet in, en de drie
  die de tien voltooien evenmin. Ook de tellingen die per riwaaya verschillen —
  de versnummering, de ahzaab — staan er alleen in de Hafs-vorm in.

## 10. Syntaxis en wat er niet staat (`syntax`)

De laag die zegt welk woord *fa'il* is van welk werkwoord, welk *maf'ul*, welk
*khabar* — de analyse die de klassieke *i'rab*-werken in proza uitvechten, hier
als bevraagbare structuur. 139.376 tokens over 11.693 syntactische zinnen, elk
met zijn relatielabel en een verwijzing naar zijn hoofd.

| Relatie | Arabisch | Voorkomens |
|---|---|---|
| link | متعلق | 14.093 |
| root | — | 13.646 |
| gen | مجرور | 12.961 |
| Obj | مفعول به | 10.627 |
| Subj | فاعل | 10.520 |
| Poss | مضاف إليه | 9.805 |
| conj | معطوف | 5.217 |

### De weggelaten elementen

Het interessantste zit in wat er *niet* staat: 11.157 elementen die de
grammatici in de tekst lezen maar die niet geschreven zijn. De treebank maakt
daarbij een principieel onderscheid.

**Benoemd waar het eenduidig is** (6.673). De *damir mustatir* wordt met vorm en
al ingevuld: (هُوَ) 3.878x, (أَنْتَ) 1.414x, (نحْنُ) 582x, (هِيَ) 371x,
(أنا) 355x. Dat kan ook — يَكْتُبُ kan morfologisch niets anders verbergen dan
هُوَ.

**Alleen als positie waar de reconstructie een oordeel vergt** (4.484), met een
anonieme plaatshouder:

| Rol | Aantal |
|---|---|
| خبر | 1.417 |
| صفة | 756 |
| حال | 684 |
| root (weggelaten hoofdpredicaat) | 437 |
| صلة | 307 |
| مفعول به | 193 |
| خبر إنّ | 152 |
| مفعول مطلق | 93 |

De *khabar mahdhuf* is daarmee wél geponeerd maar niet gereconstrueerd. Bij
1:2 ٱلْحَمْدُ لِلَّهِ staat ٱلْحَمْد als root, dan een lege خبر-positie, en de
لِ hangt daaraan als **متعلق** — precies de relatie waar het grammaticaal om
gaat. Welk woord is weggelaten laat de treebank open, en terecht: de Basriers
neigen naar een *ism fa'il* (كائن، مستقر), de Koefiers naar een werkwoord
(استقر). Een zoekopdracht op die woorden levert nul geponeerde tokens op — het
is consequent doorgevoerd.

Dat maakt deze laag complementair aan al-Nahhas' prozacommentaar uit deel 4:
de treebank geeft de structuur van elk vers, al-Nahhas het argument bij de
verzen waar iets te betwisten valt.

## 11. Riwaayaat: acht overleveringen, achtentwintig paren (`riwayat`, `mushaf`)

Een **qiraa-a** is de lezing van een qaari-; een **riwaaya** is de overlevering
daarvan door een van zijn leerlingen. Dat onderscheid is niet cosmetisch: Hafs
en Warsh zijn riwaayaat uit **twee verschillende qiraa-aat**, Hafs `عن` Aasim
al-Koefie en Warsh `عن` Naafi3 al-Madanie. Een vergelijking Hafs–Shu3ba zou een
vergelijking bínnen één qiraa-a zijn; Hafs–Warsh is er een tussen twee.

| qaari- | | overleden | riwaayaat |
|---|---|---|---|
| Ibn Kathir al-Makkie | ابن كثير المكي | 120 AH | al-Bazzie, Qoenboel |
| Aasim al-Koefie | عاصم الكوفي | 127 AH | Hafs, Shu3ba |
| Aboe 3Amr al-Basrie | أبو عمرو البصري | 154 AH | al-Doerie, al-Soesie |
| Naafi3 al-Madanie | نافع المدني | 169 AH | Warsh, Qaaloen |

### Letters vergelijken meet het verkeerde

De eerste poging vergeleek de twee teksten letter voor letter. Dat leverde 1.497
verschilplaatsen op, waarvan een filter de alif-gevallen wegsneed — en daarmee
1:4 مَٰلِكِ / مَلِكِ, precies het bekendste verschil dat er is.

De fout zat dieper dan het filter. De twee mushaf-tradities **schrijven dezelfde
klank anders**: dolk-alif tegenover geschreven alif, kleine waw tegenover waw,
twee glyph-vormen voor elke tanwien, andere hamza-zetels, een ander teken voor
de wasl-alif. Wie letters vergelijkt meet spelling. Bij 1:4 is de rasm in beide
tradities identiek (م ل ك); het verschil zit in een diacritisch teken.

Daarom wordt elk woord nu eerst omgezet naar een fonemische transcriptie en
worden díe vergeleken. Dat meet de recitatie, en dat is wat een farsh-verschil
is. De drie tanwien-paren in die omzetting zijn niet geraden maar getoetst: elk
Hafs-woord met een van de zes tanwien-tekens is naast de Buckwalter-vorm van
hetzelfde woord in het corpus gelegd, en elk teken loste op naar precies één van
F / N / K, zonder uitzondering (8.547 gevallen; de twee glyph-vormen per
tanwien blijken 733 tegen 2.900 fathataan, 576 tegen 1.806 dammataan en 599
tegen 1.933 kasrataan).

### Wat de acht pakketten werkelijk coderen (`mushaf`)

De transcriptie hierboven was het idee; er zat nog een laag onder. Toen de
classificatie over de andere negen paren werd gehaald, kwamen er duizenden
"farsh"-rijen uit die geen farsh waren — en elke keer bleek de oorzaak dezelfde:
**een teken dat in het ene pakket iets anders betekent dan in het andere.**
`python3 analyses.py mushaf` telt ze; dit is wat eruit kwam.

**Hamzat al-waṣl kent twee conventies, en een terugval.** Ḥafṣ en Shuʿba
(Kūfa) en al-Bazzī en Qunbul (Mekka) schrijven de letter ٱ, ruim 13.480 keer
elk. De andere vier gebruiken die letter **nul keer** en zetten in plaats
daarvan het teken U+06EC op een kale alif: Warsh 10.056 keer, Qālūn 10.088,
al-Dūrī 10.052 en al-Sūsī 10.053. Bij die laatste drie blijft daarnaast een
kale beklinkerde alif over die géén teken draagt en tóch een waṣl is — dat is
wat `PLAIN_WASL` opvangt, en Warsh heeft het niet nodig omdat hij ze alle
markeert. Dat
één onderscheid is goed voor duizenden valse verschillen per paar: Ḥafṣ–al-Dūrī
ging er alleen daardoor van 4.887 naar 2.705 plaatsen.

Dat een kale alif mét klinker in die drie pakketten altijd een waṣl is, is niet
aangenomen maar getoetst: hamzat al-qaṭʿ staat er op een zetel (أ, إ, آ) in
ruim 9.000 plaatsen per pakket, met **één uitzondering per pakket**. Die
uitzondering laat zich met deze acht pakketten niet illustreren — bij 40:46,
de plaats die hier eerst als voorbeeld stond, schrijven alle acht een zetel —
dus blijft het bij de telling.

**De ring U+06DF zegt twee tegengestelde dingen.** Naast Ḥafṣ gelegd:

| vorm | Ḥafṣ schrijft qaṭʿ | Ḥafṣ schrijft ٱ |
|---|--:|--:|
| alif + ring | 106 (+6 kale hamza) | 0 |
| alif + klinker + ring | 0 | 544 |

Geen enkele kruist naar de andere kant. De klinker ertussen is het hele
verschil, en zonder dat onderscheid las de vergelijking 124 plaatsen waar Qālūn
en Warsh *dezelfde letters schrijven* als een verschil.

**Drie tekens doen elk twee dingen, te scheiden aan wat eronder staat.** U+06ED
is op een beklinkerde letter de kleine mīm van **iqlāb**: Ḥafṣ schrijft hem 99
keer, al-Bazzī, Qunbul en Shuʿba elk 100, al-Dūrī 66 en al-Sūsī 38 — en Warsh en
Qālūn schrijven hem nul keer. U+06EA en U+06EC op een alif markeren **hamzat
al-waṣl**: dat zijn de bijna 10.000 per Maghribi-pakket. Op elke andere letter
markeren dezelfde twee tekens **imāla en taqlīl** op de alif die volgt — Warsh
1.911, al-Dūrī 737, al-Sūsī 609, Qālūn 11, al-Bazzī, Qunbul en Shuʿba elk 3, en
Ḥafṣ 2 — en U+06ED op een *kale* letter doet dat ook, wat er bij al-Dūrī nog 560
en bij al-Sūsī nog 555 bij zet en bij de rest niets. Wat de code als imāla telt
is dus de som: al-Dūrī 1.297, al-Sūsī 1.164, en voor de andere zes de getallen
hierboven. Dat is recitatie en geen spelling.

Het onderscheid loopt dus over de **letter**, niet over de vraag of er een
klinkerteken tussen staat. Dat is niet vrijblijvend: وَتَر۪ي bij al-Sūsī draagt
zijn imāla-teken ná een fatḥa, en met de klinker als scheidslijn heette dat 27
keer een farsh-verschil met Ḥafṣ' وَتَرَى in plaats van een leesregel.

**De madda.** Boven een wāw of yāʾ markeert hij lengte, en de Ḥafṣ-mushaf
schrijft hem waar de andere dat niet doen. De transcriptie toetste "draagt deze
letter een eigen teken" en telde hem mee, dus las elk قَالُوٓاْ / قَالُواْ-paar
als een verschil in de tekst. **1.976 woordparen bij Ḥafṣ–Qālūn verschillen in
niets dan een madda.** Alleen die toets repareren bracht die vergelijking van
5.116 naar 4.419 plaatsen.

**Waar een waṣl-alif kan staan.** Van de 13.483 in de Ḥafṣ-mushaf staat er geen
enkele achter een andere medeklinker dan و، ف، ب، ك، ل، ت — 10.772 staan aan het
woordbegin, de rest achter één of twee van die voorvoegsels (de vraag-hamza
stapelt er nog voor, أفب, maar is een zetel). En hij staat nooit op de
voorlaatste plaats. Zonder die twee grenzen werd قَال — قَالَ met zijn
eindklinker opgegaan in een idghām — gelezen als *qal*.

**En twee kleinere.** De sukūn heeft twee codepoints: zes pakketten schrijven
hem meestal als U+06E1 en houden U+0652 voor zo'n 4.000 plaatsen; Warsh en
Qālūn gebruiken alleen U+0652. En de tanwīn fatḥ krijgt zijn zwijgende
draag-alif in het Qālūn-pakket vóór het teken (نَاراٗ) waar Ḥafṣ hem erachter
zet (نَارٗا) — wie de alif als waṣl wegneemt zonder daarop te letten, sloopt de
tanwīn.

**En één die niemands fout is.** De mushaf-bestanden schrijven de shadda vóór
de klinker die hij draagt (`0651 064E`); de documenten in deze repo schrijven
de klinker eerst (`064E 0651`). Het is verleidelijk om de tweede voor een
typefout te houden — dat is hier ook gebeurd — maar het is andersom niet fout
en ook niet goed. Unicode's *canonieke* volgorde is klinker-dan-shadda, want de
combining classes lopen 30–32 voor de klinkers en 33 voor de shadda. De
documenten staan dus in NFC en de bronbestanden niet. De twee zijn canoniek
equivalent: ze renderen identiek, en `unicodedata.normalize("NFC", …)` maakt ze
gelijk. Wat er wél stukgaat is elke vergelijking op letterlijke gelijkheid —
`lemma_ar = 'هُنَّ'` getypt zoals de rest van de tabel het spelt vond nul rijen,
tot die 324 rijen werden rechtgezet. De controle `Arabic quotations` vergelijkt
daarom op NFC, en wat dán nog verschilt is een echt verschil.

**De les.** De classificatie was niet het knelpunt; de transcriptie was het. Wat
in de vorige ronde als "de regels verhuizen niet naar andere paren" is
opgeschreven, waren vier codeerfouten en drie ongemodelleerde uṣūl-regels. Het
patroon is steeds hetzelfde als bij 1:4: **wat op ruis lijkt is vaak het
verschil, en wat op een verschil lijkt is vaak de spelling** — en het enige dat
die twee scheidt is per teken uitzoeken wat het in elk pakket doet.

### Wat er dan overblijft

8.277 plaatsen waar de teksten uiteenlopen, gesorteerd naar wat het verschil ís:

| soort | plaatsen | |
|---|--:|---|
| usul | 4.903 | een regel die geldt waar zijn voorwaarde zich voordoet: silat al-miem, naql, de behandeling van de hamza, imaala, de geopende yaa al-idaafa |
| notatie | 2.672 | dezelfde recitatie, andere tekens |
| **farsh** | **523** | wat geen regel verklaart: het verschil per woord |
| uitgesloten | 169 | verschoven woordgrens, uitlijningsartefact, de losse letters, en wat het nalezen alsnog wegstreepte |
| onzeker | 10 | gelezen en niet beslist |

De 523 farsh-plaatsen zijn 442 woordparen in 451 ayaat, verspreid over 84
soerahs. Al-Baqara heeft er de meeste (40), dan Aal 3Imraan (28) en al-Kahf
(26).

Dat het overgrote deel *usul* is, is zelf het resultaat. Waar mensen "Hafs en
Warsh verschillen" zeggen, gaat het meestal over een handvol woorden; wat de
teksten werkelijk uit elkaar houdt zijn regels die honderden keren toeslaan.
Silat al-miem alleen al — عَلَيْهِمْ dat als عَلَيْهِمُو wordt verbonden — is
820 plaatsen. Eén regel, 820 keer.

### Verschillen die wél per woord zijn

| | Hafs | Warsh |
|---|---|---|
| 1:4 | مَٰلِكِ | مَلِكِ |
| 2:9 | يَخۡدَعُونَ | يُخَٰدِعُونَ |
| 2:132 | وَوَصَّىٰ | وَأَوْص۪ىٰ |
| 3:146 | قَٰتَلَ | قُتِلَ |
| 43:19 | عِبَٰدُ | عِندَ |
| 57:24 | هُوَ | *(ontbreekt)* |

57:24 is het enige geval waar een heel woord aan één kant ontbreekt. (Hier
stond eerder ook 72:28 عَدَدَۢا / عَدَداٗ. Dat is geen farsh maar de
schrijfwijze van de tanwīn-fatḥ die twee secties hierboven wordt beschreven:
de vergelijking geeft dat vers alleen een naql-rij, geen farsh-rij.)

### Wat er niet klopt, geteld in plaats van geschat

Hier stond eerst "ongeveer 5% van de farsh-lijst is vermoedelijk nog spelling".
Dat was een indruk van één keer doorlezen. Inmiddels is elk woordpaar dat de
regels overhielden stuk voor stuk beoordeeld en staan de oordelen in
`farsh_review.tsv`, met een reden per paar.

- **108 rijen (17%)** waren toch notatie of uṣūl en staan nu op `uitgesloten`.
  De grootste groep is de hamz van ٱلنَّبِيء en ٱلنُّبُوءة: Nāfiʿ leest dat op
  **alle 82 plaatsen** waar het woord voorkomt, en wat overal geldt is een
  regel en geen woordkeuze. Daarnaast hamza's op een andere zetel
  (`بِلِقَآيِٕ` / `بِلِقَآءِ`), naql-schrijfwijze (`وَٱلۡأُذُنَ` /
  `وَالُاذْنَ`), een taqlīl-teken waar Ḥafṣ een klinker schrijft. Er stond ook een
  uitlijningsartefact van acht rijen tussen; dat ontstaat niet meer sinds de
  uitlijning de notatie negeert.
- **10 rijen** staan op `onzeker`, en het is allemaal hetzelfde woord:
  ٱلَّٰتِي tegenover اُ۬لتِے. Warsh laat daar de dolk-alif weg, en of dat de
  lezing is (*allatī*) of alleen de spelling van *allātī*, kan ik uit deze
  bestanden niet opmaken. Dat blijft dus open staan in plaats van dat ik het
  bij gebrek aan beter naar farsh schuif.
- Wat overblijft is **523 farsh-rijen**.

Waarom dit met de hand moest: ik heb twee keer geprobeerd de ruis met een regel
te vangen, en allebei de keren vlagde die regel echte farsh. De eerste hield
`كَلِمَتُ` / `كَلِمَٰتُ` voor madd-notatie — dat is enkelvoud tegenover
meervoud. De tweede hield `ٱلۡبِرَّ` / `اَ۬لْبِرُّ` voor een wasl-kwestie — dat
is een naamvalsverschil. Wat er hier als ruis uitziet ís vaak juist het
verschil, en dan is lezen het enige gereedschap dat werkt.

Twee oorzaken in de regels zelf blijven staan, nu als bekende onnauwkeurigheid
en niet meer als onbekende: de wasl-tekens U+06EC en U+06EA staan in 0,7% van
de gevallen op een hamzat qaṭʿ (`إذ`, `إلى`), en `article_lam` vouwt één korte
klinker weg om ٱلَّذِينَ tegen اَ۬لذِينَ te kunnen leggen. Bijstellen zou de
uitkomst van de handmatige lezing ongeldig maken — dan moet alles opnieuw —
dus de lezing is nu het laatste woord en de regels staan eronder.

### Acht riwaayaat, achtentwintig paren

Alle acht de riwaayaat die het mujammaʿ uitgeeft staan in de repo, en elk
paar dat je uit acht kunt maken is woord voor woord uitgelijnd. Dat is
meer dan volledigheid: zonder de achttien paren waar Ḥafṣ niet in
voorkomt is een vraag als *ligt Warsh dichter bij al-Dūrī dan bij
Qunbul?* niet te stellen.

| paar | | plaatsen | farsh | uṣūl | notatie |
|---|---|--:|--:|--:|--:|
| al-Dūrī – al-Sūsī | **binnen één qirāʾa** | 3.662 | **25** | 2.503 | 1.090 |
| al-Bazzī – Qunbul | **binnen één qirāʾa** | 184 | **34** | 73 | 73 |
| Qālūn – Warsh | **binnen één qirāʾa** | 5.206 | **369** | 4.506 | 239 |
| Ḥafṣ – Shuʿba | **binnen één qirāʾa** | 592 | **397** | 76 | 73 |
| Ḥafṣ – Warsh | tussen twee qirāʾāt | 8.277 | **523** | 4.903 | 2.672 |
| Shuʿba – al-Bazzī | tussen twee qirāʾāt | 9.114 | **550** | 7.540 | 972 |
| al-Bazzī – al-Dūrī | tussen twee qirāʾāt | 9.736 | **564** | 8.088 | 1.061 |
| Shuʿba – Qunbul | tussen twee qirāʾāt | 9.080 | **569** | 7.474 | 986 |
| Qunbul – al-Dūrī | tussen twee qirāʾāt | 9.808 | **577** | 8.138 | 1.070 |
| Shuʿba – Qālūn | tussen twee qirāʾāt | 4.214 | **614** | 731 | 2.796 |
| Shuʿba – al-Dūrī | tussen twee qirāʾāt | 2.281 | **624** | 1.205 | 391 |
| Ḥafṣ – al-Dūrī | tussen twee qirāʾāt | 2.342 | **637** | 1.221 | 407 |
| Ḥafṣ – Qālūn | tussen twee qirāʾāt | 4.281 | **637** | 726 | 2.843 |
| Qālūn – al-Bazzī | tussen twee qirāʾāt | 11.756 | **647** | 7.482 | 3.578 |
| Ḥafṣ – al-Bazzī | tussen twee qirāʾāt | 9.226 | **657** | 7.562 | 952 |
| Ḥafṣ – Qunbul | tussen twee qirāʾāt | 9.184 | **664** | 7.498 | 968 |
| Qālūn – Qunbul | tussen twee qirāʾāt | 11.824 | **670** | 7.518 | 3.588 |
| Qālūn – al-Dūrī | tussen twee qirāʾāt | 4.622 | **676** | 939 | 2.936 |
| Shuʿba – al-Sūsī | tussen twee qirāʾāt | 5.776 | **682** | 3.617 | 1.389 |
| Shuʿba – Warsh | tussen twee qirāʾāt | 8.285 | **699** | 4.890 | 2.639 |
| Ḥafṣ – al-Sūsī | tussen twee qirāʾāt | 5.834 | **702** | 3.635 | 1.398 |
| Qālūn – al-Sūsī | tussen twee qirāʾāt | 7.977 | **743** | 3.321 | 3.821 |
| al-Bazzī – al-Sūsī | tussen twee qirāʾāt | 12.899 | **874** | 10.068 | 1.898 |
| Qunbul – al-Sūsī | tussen twee qirāʾāt | 12.973 | **889** | 10.117 | 1.908 |
| Warsh – al-Bazzī | tussen twee qirāʾāt | 14.073 | **1.575** | 8.565 | 3.671 |
| Warsh – Qunbul | tussen twee qirāʾāt | 13.993 | **1.588** | 8.526 | 3.619 |
| Warsh – al-Dūrī | tussen twee qirāʾāt | 9.091 | **1.654** | 4.169 | 2.997 |
| Warsh – al-Sūsī | tussen twee qirāʾāt | 10.695 | **1.756** | 4.708 | 3.929 |

De drie soortkolommen tellen niet op tot *plaatsen*, en dat hoort ook niet:
het verschil is `uitgesloten` en `onzeker` — een verschoven woordgrens, een
uitlijningsartefact, de losse letters, en bij Ḥafṣ–Warsh wat het nalezen
wegstreepte. Dat loopt van 4 rijen (al-Bazzī–Qunbul) tot 302 (Warsh–al-Sūsī).

**Twee kolommen, twee vragen.** Het aantal *plaatsen* telt elk verschil mee,
uṣūl en schrijfwijze inbegrepen, en het hangt niet af van welke kant links
staat: draai een van de 28 paren om en dezelfde plaatsen komen terug, rij voor
rij. Dat geldt sinds de uitlijning de notatie negeert. Zolang ze verdubbelde
letters en de hamza binnen een woord nog meewoog, telden 14 van de paren er
omgekeerd 2 of 7 meer of minder, en maakte de uitlijner bij لِلَّذِينَ tegenover
لِلذِينَ met Ḥafṣ links drie rijen waarvan één farsh-kandidaat, waar Qālūn links
één enkele rij `article_lam` gaf. Het is dus de maat die over alle 28 paren
vergelijkt. Maar hij meet niet hoe ver twee lezingen
uiteen
liggen: al-Bazzī en Qunbul passen ṣilat al-mīm overal toe, in hun eentje goed
voor 6.150 en 6.142 rijen, en Qālūn–Warsh haalt 5.206 plaatsen terwijl het
*binnen* één qirāʾa valt, omdat Warsh naql toepast (اَ۬لَارْضِ tegenover
اِ۬لْأَرْضِ) en de hamza verzacht (يُوتِ tegenover يُؤْتِ) waar Qālūn dat niet
doet.

De kolom *farsh* stelt de scherpere vraag — waar lopen de lezingen in het woord
zélf uiteen — maar hangt af van de richting, en is dus vergelijkbaar langs een
blok met dezelfde riwāya links, niet daarbuiten. De uṣūl-regels hébben een
richting — naql legt de klinker van een volgende hamza op de laatste letter,
ṣilat al-hāʾ voegt er een lange klinker aan toe, idghām kabīr neemt de
eindklinker juist weg — en ze zijn geschreven met Ḥafṣ als de kant waarvandaan
gekeken wordt. Zet de kant die het kenmerk toepast links, en de regel herkent
het niet meer: het valt door naar farsh.

Nagemeten over alle 28 paren in beide richtingen is dat een factor drie overal
waar Warsh in zit, en een factor vijf voor de idghām kabīr van al-Sūsī:

| links | rechts | farsh | met links en rechts verwisseld |
|---|---|--:|--:|
| Ḥafṣ | Warsh | 523 | **1.611** |
| Qālūn | Warsh | 369 | **1.293** |
| al-Dūrī | al-Sūsī | 25 | **124** |
| Ḥafṣ | Shuʿba | 397 | 400 |
| al-Bazzī | Qunbul | 34 | 30 |

De laatste twee zijn de controle: waar geen van beide kanten uṣūl toepast die de
ander niet kent, doet de richting er nauwelijks toe. En er is geen volgorde die
elke riwāya op zijn betere kant zet — al-Sūsī wil rechts van al-Dūrī staan en
links van al-Bazzī — dus de vier rijen met Warsh links dragen farsh-getallen van
1.575 tot 1.756 die meer zeggen over het gezichtspunt van de regels dan over
Warsh.

De farsh-kolom is de vergelijkbare maat, en die zegt wél wat de
overleveringsgeschiedenis voorspelt. Twee overleveringen van één qārīʾ
verschillen in 34 woorden (al-Bazzī–Qunbul) of 25 (al-Dūrī–al-Sūsī); twee
verschillende lezingen in 523 tot 702. De twee binnen-paren die daar niet in
passen — Ḥafṣ–Shuʿba met 397 en Qālūn–Warsh met 369 — zijn met een orde van
grootte de twee waar de leerlingen van één qārīʾ het meest uiteengaan, en de
handboeken bevestigen dat: die zetten Ḥafṣ tegenover Shuʿba en Qālūn tegenover
Warsh woord voor woord uiteen, waar ze over de andere twee paren zwijgen. Dat
is een uitspraak over welke paren hier opvallen, geen telling die uit een
handboek komt.

**Alle tien de paren zijn nu geclassificeerd.** Wat per pakket verschilt is de
schrijfwijze, en dat hoort thuis in de transliteratie en niet in de
vergelijking: Qālūn, al-Dūrī en al-Sūsī schrijven de waṣl-alif als een kale
alif met de klinker erop en gebruiken de letter ٱ nooit, terwijl Ḥafṣ en de
Kufische pakketten hem altijd gebruiken en Warsh een teken boven de alif zet.
Dat onderscheid alleen al haalt duizenden valse verschillen per paar weg.

De kenmerken die maar bij een deel van de riwaayaat horen, hebben elk een eigen
klasse. De idghām kabīr van al-Sūsī neemt de eindklinker van een woord mee in
het volgende; **al-Dūrī is daarvan de controle** — dezelfde qirāʾa van dezelfde
qārīʾ, zonder die regel — want een klinker die wegvalt kan net zo goed een jazm
zijn, en bij 2:284 فَيَغْفِرُ / فَيَغْفِرْ is dat ook zo. Over de hele Qoeraan
splitst dat 1.152 tegen 5, en die vijf zijn precies de plaatsen die een lezer zou
noemen: 2:284 tweemaal, 19:6 وَيَرِثۡ, 4:81 بَيَّت en 27:66 بَلْ. Imāla en
taqlīl worden afgelezen van de tekens die de mushaf zelf schrijft, die zich van
de iqlāb- en waṣl-markering laten onderscheiden door wat eronder staat. En
هُوَ en هِيَ verliezen hun klinker na een voorvoegsel bij Qālūn, al-Dūrī en
al-Sūsī en nergens anders — 233, 232, 228, en nul bij de andere vijf.

**Eén paar is daarna ook gelezen.** Regels classificeren; alleen bij Ḥafṣ–Warsh
is de farsh-lijst daarna nog woord voor woord doorgenomen. De 27 andere
paren dragen alleen het regeloordeel, en hun farsh-getal is dus een bovengrens
— reken op een marge van dezelfde orde als de 17% die het nalezen hier vond.

Bij zes paren is een deel van die marge aanwijsbaar, en het is een beperking van
de indeler en niet van de data. Hij kent één klasse per rij, en waar twee
uṣūl-kenmerken in hetzelfde woord samenkomen, vuurt geen van beide regels:

| links | rechts | farsh | twee gestapelde kenmerken | |
|---|---|--:|--:|--:|
| al-Bazzī | al-Sūsī | 874 | 222 | 25% |
| Qunbul | al-Sūsī | 889 | 221 | 25% |
| al-Bazzī | al-Dūrī | 564 | 86 | 15% |
| Qunbul | al-Dūrī | 577 | 85 | 15% |
| Warsh | al-Sūsī | 1.756 | 29 | 2% |
| Warsh | al-Dūrī | 1.654 | 7 | 0% |

Het patroon is telkens hetzelfde: `لaكuمU` tegenover `للaكuم` — de ene kant
verbindt de mīm (ṣilat al-mīm), de andere draagt een shadda die van het woord
ervóór komt. Elk van de twee zou als uṣūl herkend worden; samen niet. Dat
`strip_usul` de idghām kabīr al wél laat samengaan met wat er verder overblijft
("de idghām komt niet altijd alleen") toont dat het mechanisme bestaat; het is
hier gewoon niet toegepast. In de oorspronkelijke tien paren komt deze vorm nul
keer voor, dus de eerdere cijfers zijn er niet door geraakt. Wat de juiste
indeling is — één rij met twee klassen, of twee rijen — is een modelkeuze en
staat in `OPENSTAAND.md`.

### Wat dit voor de vormleer betekent

Het lesboek telt vormen uit het corpus, en het corpus ontleedt Ḥafṣ. Dat is een
feit over het gereedschap: **beide riwaayaat zijn de Qoeraan**, allebei
mutawātir, en waar ze verschillen is de ene lezing niet de correctie van de
andere. De vraag is dus symmetrisch — welke vormen staan in de ene riwaaya en
niet in de andere — en beide kanten hebben een antwoord.

Op 67 farsh-plaatsen verschilt de **wazn**. Niet op het niveau van de vijftien
vormen: het gaat aan weerskanten om I, II, III, IV, V, VI en VIII, en geen van
beide riwaayaat mist een wazn die de ander heeft. Wél op het niveau van
wortel-en-vorm samen, en dan aan allebei de kanten:

- **elf wortel-vormparen alleen in Warsh** (22 plaatsen): حزن IV, عقد III,
  سوي V, صلح VI, كذب IV, لقف V, وهن II, سقط VI, هجر IV, صعر III, ظهر V
- **twaalf alleen in Ḥafṣ** (16 plaatsen): لقف I, وهن IV, عمي II, بدل IV,
  سقط III, سحت IV, صعر II, نكس II, سمع V, نشء II, زلق IV, حضض VI

Vier wortels staan in beide lijsten — لقف، وهن، سقط، صعر — omdat de wortel maar
op één plaats voorkomt en juist die plaats verschillend gelezen wordt. Vier van
de Warsh-lezingen staan met assimilatie geschreven (تَظَّهَّرُونَ = تتظهّرون).

Bij drie wortels — سحت، زلق، نشء — leest Warsh een werkwoord van vorm I waar
Ḥafṣ IV of II leest. Die tellen in de linkerlijst niet mee omdat vorm I van die
wortels ook in Ḥafṣ voorkomt, maar uitsluitend als naamwoord (السُّحْت،
زَلَقًا، النَّشْأة). Gaat de vraag over werkwoorden en niet over wortels, dan is
het antwoord veertien.

Belangrijker nog dan de vormen is de **bāb**. Binnen vorm I onderscheiden de
zes abwāb zich door één klinker, en juist daar lopen de riwaayaat uiteen — op
34 plaatsen. De grammatici noemen bāb 6 naar حَسِبَ / يَحْسِبُ, en Ḥafṣ leest
dat werkwoord يَحْسَبُ, wat bāb 4 is. **Bij een gave wortel staat bāb 6 dus wel in
Warsh en niet in Ḥafṣ — 31 keer, en met precies het werkwoord waaraan de bāb
zijn naam ontleent.** (In Ḥafṣ ontbreekt hij niet helemaal: وَرِثَ /
يَرِثُ is bāb 6, maar dat is een *mithāl* waarbij de wāw wegvalt.) En bāb 5,
die in Ḥafṣ maar één werkwoord heeft (كَبُرَ, 7×; het achtste dat de generator
meetelt is 4:6 يَكۡبَرُواْۚ de muḍāriʿ van كَبِرَ en dus bāb 4), krijgt er in Warsh een
tweede bij: فَمَكُثَ in 27:22.

Dat maakt het lesboek op één punt scherper dan het was. De zin "de Quran leest
يَحْسَبُ" was waar, maar bedoelde "de Ḥafṣ-tekst leest" — en een leerboek dat
over "de Qoeraan" telt hoort te zeggen welke riwaaya het telt.

`riwaya_sarf.py --only` drukt beide richtingen af en `--bab` de abwāb;
hoofdstuk 8 van `docs/sarf-nl.md` legt ze uit. De Warsh-vorm is daar de lezing van dit project — het corpus ontleedt
Warsh niet — maar de vraag of die vorm in Ḥafṣ voorkomt is een query.

`docs/hafs-warsh.md` bevat de volledige lijst met alle klassen, bedoeld om
nagelopen te worden. Alle acht riwaayaat in de tabel `riwayat` hebben hun
tekst in `sources/`; zie `SOURCES.md` voor de herkomst.
