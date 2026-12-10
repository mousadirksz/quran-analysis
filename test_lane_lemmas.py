#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Eenheidstests voor de regels van link_lane_lemmas.

`validate.py` toetst dat lane_lemma_map is wat de regels en de nalooplijst
geven. Dat vangt een tabel die achterloopt, maar geen regel die stuk gaat:
na een herbouw geven de kapotte regels en de opgeslagen tabel weer hetzelfde.
Deze tests leggen per regel vast wat hij voor een bekend lemma hoort te
vinden, en vooral wat er deze ronde mis ging en hersteld is.

Geen enkel Arabisch woord staat in dit bestand, zoals in test_classify: een
geval wijst een lemma aan met zijn Buckwalter-sleutel in `corpus.lemma` en
een ingang met Perseus' nodeid in `lane.db`. Arabisch overtikken levert een
andere volgorde van de tekens op (shadda en fatha) en een test die faalt om
het overtikken, niet om de regel.

    python3 test_lane_lemmas.py        een regel per fout
    python3 test_lane_lemmas.py -v     ook de geslaagde gevallen, met hun reden

De gevallen draaien de regels zonder lane_lemma_review.tsv: wat de
nalooplijst rechtzet, staat hier zoals de regels het doen.

Wat deze suite niet vangt: een regel die voor andere lemma's verschuift dan
deze. Ze leggen de gevallen vast die deze ronde gerepareerd zijn, en per
regel een geval dat hem typeert; de rest bewaakt validate.py alleen op
samenhang. Nagemeten met vier mutaties, en elk laat minstens een geval
vallen: de tanwien-fatha weer weggooien, geen vorm uit de spelling, vorm IV
ook bij imperfecta, en een shadda die niet hoeft te kloppen.
"""
import sqlite3
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))

import link_lane_lemmas as L  # noqa: E402

# (lemma in corpus.lemma, nodeid van de ingang of None, regel, waarom)
REGELS = [
    ("maA^}idap", "n39080", "headword",
     "hamza op een zetel en tanwien tellen niet: het lemma is Lane's kop"),
    ("r~aHoma`n", "n15091", "headword",
     "de dolkalif is een lange a, en de shadda van de zonneletter na het lidwoord hoort niet bij het woord"),
    (">amiyn", "n1268", "vowels",
     "Lane vocaliseert de kop maar half; elke klinker die beide schrijven klopt"),
    ("muntahaY`", "n44178", "vowels",
     "de tanwien-fatha vóór de slot-ya is de fatha van de stam en blijft staan"),
    ("Hasorat", "n7972", "spelling",
     "de open taa van de mushaf is Lane's taa marbuta"),
    ("ka`rihuwn", "n43015", "inflection",
     "het klank meervoud gaat eraf en laat de kop over"),
    ("say~i_#aAt", "n21134", "inflection",
     "een hamza na een tatweel met de klinker ertussen (ـَٔ) is een gewone hamza"),
    ("A^baA'", "n116", "listed",
     "Lane schrijft de madda als los teken (U+0653) midden in zijn lijst van meervouden"),
    ("tafojiyr", "n33043", "derived_form",
     "het verbaalnomen van vorm II gaat naar de alinea van vorm II"),
    ("munaAdiy", "n43894", "derived_form",
     "het bedrijvende deelwoord van vorm III, niet Lane's lijdende مُنَادًى"),
    ("muxoziY", "n10569", "headword",
     "het bedrijvende deelwoord مُخْزٍ, niet het lijdende مُخْزًى"),
    ("ra'aA", "n14324", "verb_first",
     "de editie liet Lane's 1 weg; het artikel opent met het werkwoord"),
    ("taEa`laY`", "n30396", "verb_form",
     "het corpus zegt vorm I; de spelling tafaa'ala zegt vorm VI"),
    ("taHar~a", "n7798", "verb_form",
     "het corpus zegt vorm I; de spelling tafa''ala zegt vorm V"),
    ("das~aY`", "n12520", "verb_form",
     "het corpus zegt vorm I; de spelling fa''ala zegt vorm II"),
    ("tanaAda", None, "none",
     "vorm VI heeft in het Supplement geen alinea; de regels vallen niet terug op vorm I"),
    (">aboraHa", "n2192", "verb_form",
     "a'f'alu is hier de eerste persoon van vorm I, geen vorm IV"),
    (">agonaY`", "n32540", "verb_form",
     "niet elk woord van het lemma is een perfectum, dus de spelling beslist niet; de nalooplijst wel"),
    ("qawiY~", None, "none",
     "een shadda moet kloppen: het lemma is niet Lane's kop zonder shadda (n42921)"),
    ("jund", None, "ambiguous",
     "twee koppen passen even goed; zonder oordeel in de nalooplijst stopt de bouw"),
]


def main():
    db, lane = HERE / "quran.db", HERE / "lane.db"
    for path in (db, lane):
        if not path.exists():
            print("%s ontbreekt" % path.name)
            return 1
    con = sqlite3.connect("file:%s?mode=ro" % db, uri=True)
    con.execute("ATTACH ? AS lane", ("file:%s?mode=ro" % lane,))
    cur = con.cursor()
    if not cur.execute("SELECT 1 FROM sqlite_master WHERE name = 'lane_root_map'").fetchone():
        print("lane_root_map ontbreekt: draai eerst parse_lane.py")
        return 1
    arts = L.read_articles(cur)
    rows = {r[0]: r for r in L.read_lemmas(cur)}
    breedvoerig = "-v" in sys.argv or "--verbose" in sys.argv
    gelukt = mislukt = 0
    for lemma, node, regel, waarom in REGELS:
        if lemma not in rows:
            goed, kreeg = False, "geen lemma met een wortel in het corpus"
        else:
            hit, how = L.link_one(arts, rows[lemma])
            got = hit["nodeid"] if hit else None
            goed = (got, how) == (node, regel)
            kreeg = "%s %s, verwacht %s %s" % (got or "-", how, node or "-", regel)
        if goed:
            gelukt += 1
            if breedvoerig:
                print("PASS  %s: %s" % (lemma, regel))
                print("      %s" % waarom)
        else:
            mislukt += 1
            print("FAIL  %s: %s" % (lemma, kreeg))
            print("      %s" % waarom)
    print("%d tests op de koppelregels: %d geslaagd, %d gefaald"
          % (gelukt + mislukt, gelukt, mislukt))
    return 1 if mislukt else 0


if __name__ == "__main__":
    sys.exit(main())
