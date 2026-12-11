#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Eenheidstests voor de wortel die add_wujuh een lemma geeft.

add_wujuh leidt de wortel van een lemma af uit de verzen die het citeert,
en vertrouwt hem pas als het lemma hem bevestigt: de letters van de wortel
staan in het lemma, op hun volgorde, en de hamza van de wortel is een
medeklinker die het lemma moet hebben. Een lemma over een partikel krijgt
nooit een wortel. validate.py toetst de tabel op samenhang, niet of een
wortel klopt; deze tests leggen per regel lemma's vast waarvan de wortel
vaststaat, vooral lemma's die deze ronde verschoven.

Geen Arabisch in dit bestand, zoals in test_classify: lemma's en wortels
staan in Buckwalter en convert.buckwalter_to_arabic zet ze om. De lemma's
in sources/resolved_citations.json zijn ongevocaliseerd, dus die omzetting
is letter voor letter.

    python3 test_wujuh_roots.py        een regel per fout
    python3 test_wujuh_roots.py -v     ook de geslaagde gevallen, met hun reden

Nagemeten met vijf mutaties, en elk laat minstens een geval vallen: het
lidwoord ook van de wortel halen, de hamza weer als zwakke letter tellen,
geen partikelregel, geen fa vóór een partikel, en eigennamen meetellen als
partikel.
"""
import json
import sqlite3
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))

import add_wujuh as W  # noqa: E402
from convert import buckwalter_to_arabic as bw  # noqa: E402

# (werk, lemma, opgeslagen wortel of None, waarom). Heeft een werk het lemma
# meer dan eens, dan staat er een lijst: een wortel per ingang, op volgorde.
LEMMAS = [
    ("ibnsallam", "AljhAd", "jhd",
     "het lidwoord gaat van het lemma af, niet van de wortel: jihad, niet A-l-h"),
    ("ibnjawzi", "Al>fwAh", "fwh",
     "idem: de monden, niet A-l-h"),
    ("ibnjawzi", "Almnkr", "nkr",
     "de hamza van de wortel moet in het lemma staan: munkar, niet A-m-r"),
    ("askari", "Almnsk", "nsk",
     "idem: mansak, niet A-m-m"),
    ("ibnsallam", "Al<ymAn", "Amn",
     "een hamza op een zetel is de hamza van de wortel"),
    ("ibnsallam", "|l", "Awl",
     "de madda is hamza plus alif: al, de familie, onder A-w-l zoals in het corpus"),
    ("damaghani", "z y d", "zyd",
     "de eigennaam Zayd heeft in het corpus geen wortel, maar is geen partikel"),
    ("damaghani", "wf Y", ["wfy", "wfy"],
     "gespatieerde letters zijn een wortel: wafa, geen wa- met fi"),
    ("damaghani", ">m", [None, "Amm"],
     "am en umm schrijven zich gelijk, dus am is geen partikel volgens het corpus; "
     "de ingang op het partikel krijgt geen wortel omdat zijn verzen er geen bieden die past"),
    ("askari", "mn", None,
     "min is een partikel: het corpus geeft het vrijwel nooit een wortel"),
    ("ibnjawzi", "hl", None,
     "hal is een partikel; A-l-h uit zijn verzen is een artefact"),
    ("askari", "bl", None,
     "bal is een partikel; b-w-b staat ook niet op volgorde in het lemma"),
    ("ibnsallam", "fy", None,
     "fi is een partikel"),
    ("ibnsallam", "HtY", None,
     "hatta is een partikel"),
    ("damaghani", "H t Y", None,
     "al-Damaghani spatieert ook zijn partikels"),
    ("ibnsallam", "flwlA", None,
     "een fa ervoor maakt van lawla geen woord met een wortel"),
    ("askari", "<lA", None,
     "illa is een partikel; A-w-l uit zijn verzen is een artefact"),
    ("ibnjawzi", "AllAm", None,
     "het lemma noemt de lam in plaats van haar te spellen"),
    ("damaghani", "Almkswrp", None,
     "idem: de lam met kasra, met het bijvoeglijk naamwoord als lemma"),
]

# (wortel, lemma, vertrouwd, waarom): root_trusted() los van de verzen
VERTROUWD = [
    ("Amn", "mn", False, "zonder hamza in het lemma geen A-m-n"),
    ("Alh", "hl", False, "de letters van A-l-h staan in hal niet op volgorde"),
    ("Amn", "Al<ymAn", True, "de hamza staat er, op een zetel"),
    ("*hb", "*hAb", True, "een zwakke letter erbij hindert niet"),
]

# (lemma, partikel, waarom): is_particle() los van de verzen
PARTIKEL = [
    ("flwlA", True, "fa plus lawla; de verzen alleen vangen dit lemma nu ook al, deze regel niet"),
    ("wf Y", False, "gespatieerde letters krijgen geen clitic afgehaald"),
    ("z y d", False, "een eigennaam zonder wortel is geen partikel"),
    (">m", False, "am wint niet tien tegen een van umm"),
    ("AllAm", True, "het lemma noemt een partikel"),
]


def main():
    db = HERE / "quran.db"
    if not db.exists():
        print("quran.db ontbreekt")
        return 1
    cur = sqlite3.connect("file:%s?mode=ro" % db, uri=True).cursor()
    _forms, _stems, verse_roots = W.load_verses(cur)
    particles = W.load_particles(cur)
    resolved = json.loads((HERE / "sources" / "resolved_citations.json")
                          .read_text(encoding="utf-8"))
    breedvoerig = "-v" in sys.argv or "--verbose" in sys.argv
    gelukt = mislukt = 0

    def uitslag(naam, goed, kreeg, waarom):
        nonlocal gelukt, mislukt
        if goed:
            gelukt += 1
            if breedvoerig:
                print("PASS  %s" % naam)
                print("      %s" % waarom)
        else:
            mislukt += 1
            print("FAIL  %s: %s" % (naam, kreeg))
            print("      %s" % waarom)

    for werk, lemma, wortel, waarom in LEMMAS:
        head = bw(lemma)
        verwacht = [bw(w) if w else None
                    for w in (wortel if isinstance(wortel, list) else [wortel])]
        kreeg = []
        for e in resolved.get(werk, []):
            if e["headword"] != head:
                continue
            refs = W.entry_refs(e)
            root, trusted = (W.entry_root(head, refs, verse_roots, particles)
                             if refs else (None, False))
            kreeg.append(root if trusted else None)
        toon = ", ".join(W.norm_root(r) if r else "-" for r in kreeg) or "geen ingang"
        uitslag("%s %s" % (werk, lemma), kreeg == verwacht,
                "%s, verwacht %s" % (toon, ", ".join(W.norm_root(r) if r else "-"
                                                    for r in verwacht)), waarom)

    for wortel, lemma, vertrouwd, waarom in VERTROUWD:
        kreeg = W.root_trusted(bw(wortel), bw(lemma))
        uitslag("root_trusted(%s, %s)" % (wortel, lemma), kreeg == vertrouwd,
                "%s, verwacht %s" % (kreeg, vertrouwd), waarom)

    for lemma, partikel, waarom in PARTIKEL:
        kreeg = W.is_particle(bw(lemma), particles)
        uitslag("is_particle(%s)" % lemma, kreeg == partikel,
                "%s, verwacht %s" % (kreeg, partikel), waarom)

    print("%d tests op de wortels van de wujuh: %d geslaagd, %d gefaald"
          % (gelukt + mislukt, gelukt, mislukt))
    return 1 if mislukt else 0


if __name__ == "__main__":
    sys.exit(main())
