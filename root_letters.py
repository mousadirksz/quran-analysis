#!/usr/bin/env python3
"""How a root is written outside the database: the hamza as ء, not as alif.

The Quranic Arabic Corpus writes every hamza that is a root letter as an
alif -- Buckwalter `A`, Arabic ا. The root of أَمِنَ is stored as امن, that
of سَأَلَ as سال, that of قَرَأَ as قرا: 134 roots, the hamza first in 68 of
them, in the middle in 23 and last in 44 (لالا, of لُؤْلُؤ, has two).

The database keeps that spelling. `corpus.root_ar` is what `wujuh.root_ar`
and `lane_root_map` join on, and `corpus.root` is the Buckwalter form the
pages of the website are named after (a-m-n), so changing the letter there
would break joins and addresses for nothing.

Read aloud, though, the corpus spelling says something false. A reader takes
the alif of امن for the long vowel ā, and an alif is never a root letter: in
a root it can only stand for a waw or a ya that surfaces as ā (قال is ق-و-ل,
باع is ب-ي-ع, and the corpus already writes those as و and ي), or for a
hamza, the glottal stop, which is a consonant and a root letter like any
other. So everything that shows a root to a reader -- the books, the
findings, the website -- writes it with ء: ءمن, سءل, قرء. This module is the
one place that rule lives.

One more corpus root has an alif, and there it is not a hamza: هات, the
corpus' root for هَاتُوا "bring". Its alif is the long ā of the word itself,
and Lane files the word under هيت. It is left as the corpus writes it.

The way back -- ءمن, أمن or امن typed into a search box, all finding the
same root -- is the website's business, in site/static/site.js: it folds
ء and the hamza seats to ا before it looks a root up.
"""

ALIF = "ا"    # ا, as the corpus writes the hamza of a root
HAMZA = "ء"   # ء, as the books and the site write it

# Corpus roots whose alif is not a hamza, with the reason.
NOT_HAMZA = {
    "هات": "the long ā of هَاتُوا; Lane files the word under هيت",
}


def hamza_root(root_ar):
    """A root as the corpus stores it, written for a reader: ء for each alif.

    >>> hamza_root("امن"), hamza_root("سال"), hamza_root("قرا")
    ('ءمن', 'سءل', 'قرء')
    >>> hamza_root("لالا"), hamza_root("هات"), hamza_root("كتب")
    ('لءلء', 'هات', 'كتب')
    """
    if not root_ar or root_ar in NOT_HAMZA:
        return root_ar
    return root_ar.replace(ALIF, HAMZA)


if __name__ == "__main__":
    import doctest
    doctest.testmod(verbose=False)
