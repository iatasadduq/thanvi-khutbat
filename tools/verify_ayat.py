"""Check every ayah in the page notes against two independent Qur'an texts: Tanzil (tanzil.net, Uthmani) and
Quran.com (api.quran.com, Indo-Pak).

Usage:
    bash tools/get_reference.sh                      # once: downloads reference/, including reference/tanzil/
    python3 -I tools/verify_ayat.py [<vol dir> ...] > reports/ayat-check.md

The site shows ayat in the Indo-Pak script; Tanzil's Uthmani text is in the Madani script, so the two differ in
vowel marks, pause signs and the way some letters are drawn. They are compared by their letter skeleton
(tools/arabic.py norm(): no marks, alif and hamza dropped, ي/ى/ی folded), which is the same in both scripts when
the words are the same. Every ﴿surah:ayah|text﴾ mark must be a run of whole words inside the Tanzil text of that
ayah (or range). Anything else is listed for the owner.

The Tanzil comparison ignores alif and hamza (the two scripts write them too differently). The second comparison,
with Quran.com's Indo-Pak text, is in the same script, so it keeps alif: the quotation's letters (marks and pause
signs dropped, ٰ counted as ا) must occur in the Quran.com text of that ayah.
"""

import json
import os
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from arabic import norm  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
TANZIL = ROOT / 'reference' / 'tanzil' / 'quran-uthmani.txt'
QURANCOM = ROOT / 'reference' / 'qurancom' / 'indopak.json'
# letters for the Quran.com comparison: one form per letter, small alif counted as alif
LETTERS = str.maketrans({'ٰ': 'ا', 'ٱ': 'ا', 'أ': 'ا', 'إ': 'ا', 'آ': 'ا', 'ٮ': 'ی', 'ئ': 'ی', 'ى': 'ی', 'ي': 'ی',
                         'ؤ': 'و', 'ك': 'ک', 'ڪ': 'ک', 'ۃ': 'ة', 'ہ': 'ه', 'ھ': 'ه', 'ۦ': '', 'ۥ': '', 'ء': '', 'ٴ': ''})


def letters(text):
    text = unicodedata.normalize('NFC', text).translate(LETTERS)
    text = ''.join(c for c in text if unicodedata.category(c) == 'Lo')
    return text.replace('اللاه', 'الله').replace('للاه', 'لله')     # اللّٰه written with or without the small alif


def load_qurancom():
    if not QURANCOM.exists():
        sys.exit('reference/qurancom/indopak.json is missing: run  bash tools/get_reference.sh')
    verses = json.loads(QURANCOM.read_text(encoding='utf-8'))['verses']
    if len(verses) != 6236:
        sys.exit(f'Quran.com text has {len(verses)} ayat, expected 6236')
    return {tuple(map(int, v['verse_key'].split(':'))): v['text_indopak'] for v in verses}


def check_qurancom(qurancom, mark):
    s1, a1 = int(mark.group(1)), int(mark.group(2))
    s2, a2 = int(mark.group(3) or s1), int(mark.group(4) or a1)
    keys = sorted(k for k in qurancom if (s1, a1) <= k <= (s2, a2))
    quoted, text = letters(mark.group(5)), letters(''.join(qurancom[k] for k in keys))
    shown = ' '.join(re.sub('[\ue000-\uf8ff\u200b-\u200f\ufeff]', '', qurancom[k]) for k in keys)
    if quoted and quoted in text:
        return 'ok', shown
    # the seat of a hamza (اولیٰٓـٔکم / اولیٰٓـؤکم) and a few rasm spellings differ: ا و ی set aside
    bare = lambda s: re.sub('[اوی]', '', s)
    if quoted and bare(quoted) in bare(text):
        return 'spelling', shown
    return 'differs', shown
MARK = re.compile(r'﴿(\d+):(\d+)(?:-(?:(\d+):)?(\d+))?\|([^﴾]*)﴾')
# Uthmani letters that the Indo-Pak script writes differently (skeleton only)
UTHMANI = str.maketrans({'ٱ': 'ا', 'ۭ': '', 'ۢ': '', 'ۜ': '', 'ـ': ''})


def skeleton(text):
    return norm(text.translate(UTHMANI)).replace('ۃ', 'ہ')


def load_tanzil():
    if not TANZIL.exists():
        sys.exit('reference/tanzil/quran-uthmani.txt is missing: run  bash tools/get_reference.sh')
    ayat = {}
    for line in TANZIL.read_text(encoding='utf-8').splitlines():
        parts = line.split('|')
        if len(parts) == 3 and parts[0].isdigit():
            ayat[(int(parts[0]), int(parts[1]))] = parts[2]
    if len(ayat) != 6236:
        sys.exit(f'Tanzil text has {len(ayat)} ayat, expected 6236')
    return ayat


def span(ayat, s1, a1, s2, a2):
    keys = sorted(k for k in ayat if (s1, a1) <= k <= (s2, a2))
    return keys


def check(ayat, mark):
    s1, a1 = int(mark.group(1)), int(mark.group(2))
    s2 = int(mark.group(3) or s1)
    a2 = int(mark.group(4) or a1)
    keys = span(ayat, s1, a1, s2, a2)
    if not keys or (s1, a1) not in ayat or (s2, a2) not in ayat:
        return 'no such ayah in Tanzil', ''
    words = [skeleton(w) for k in keys for w in ayat[k].split()]
    words = [w for w in words if w]
    quoted = [skeleton(w) for w in re.split(r'\s+|۝|\.\.\.|…', mark.group(5))]
    quoted = [w for w in quoted if w]
    if not quoted:
        return 'empty', ''
    tanzil = ' '.join(ayat[k] for k in keys)
    if whole_words(words, quoted):
        return 'ok', tanzil
    # The two scripts seat the hamza differently (اولیٰٓـٔکم / أولياؤكم, رئیا / رءيا) and the Indo-Pak mushaf has
    # a few rasm spellings of its own (لاوصلبنکم 20:71): the same words once و and ی are set aside.
    bare = lambda ws: [w for w in (re.sub('[وی]', '', x) for x in ws) if w]
    if whole_words(bare(words), bare(quoted)):
        return 'spelling', tanzil
    return 'differs from Tanzil', tanzil


def whole_words(words, quoted):
    """True when `quoted` is a run of whole words of `words` (a one-letter prefix و ف ب ل ک of the first word
    may be left off, as the books do)."""
    joined, q = ''.join(words), ''.join(quoted)
    if not q:
        return False
    bounds, pos = {0}, 0
    for w in words:
        pos += len(w)
        bounds.add(pos)
    start = joined.find(q)
    while start >= 0:
        prefix_ok = start in bounds or (start - 1 in bounds and joined[start - 1] in 'وفبلک')
        if prefix_ok and start + len(q) in bounds:
            return True
        start = joined.find(q, start + 1)
    return False


def main():
    ayat, qurancom = load_tanzil(), load_qurancom()
    dirs = [Path(d) for d in sys.argv[1:]] or sorted(
        p.parent for p in ROOT.glob('*/page-notes') if p.is_dir())
    total = 0
    tanzil_bad, spelling, qurancom_bad, qurancom_spelling = [], [], [], []
    per_volume = []
    for vdir in dirs:
        notes = vdir / 'page-notes' if (vdir / 'page-notes').is_dir() else vdir
        count = tz_bad = qc_bad = spelt = 0
        for path in sorted(notes.glob('*.txt')):
            page = None
            for line in path.read_text(encoding='utf-8').splitlines():
                head = re.match(r'^=== \d+ \| (\d+)', line)
                if head:
                    page = head.group(1)
                    continue
                for mark in MARK.finditer(line):
                    count += 1
                    verdict, tanzil = check(ayat, mark)
                    if verdict == 'spelling':
                        spelt += 1
                        spelling.append((vdir.name, path.name, page, mark, tanzil))
                    elif verdict != 'ok':
                        tz_bad += 1
                        tanzil_bad.append((vdir.name, path.name, page, mark, tanzil))
                    verdict, other = check_qurancom(qurancom, mark)
                    if verdict == 'spelling':
                        qurancom_spelling.append((vdir.name, path.name, page, mark, other))
                    elif verdict != 'ok':
                        qc_bad += 1
                        qurancom_bad.append((vdir.name, path.name, page, mark, other))
        total += count
        per_volume.append((vdir.name, count, tz_bad, spelt, qc_bad))
    print('# Ayat checked against Tanzil and Quran.com\n')
    print(f'{total} ayah marks checked.\n')
    print(f'- Tanzil (Uthmani, letters without alif/hamza): {total - len(tanzil_bad) - len(spelling)} the same, '
          f'{len(spelling)} the same words in another spelling, **{len(tanzil_bad)} differ**.')
    print(f'- Quran.com (Indo-Pak, letters with alif): {total - len(qurancom_bad) - len(qurancom_spelling)} the same, '
          f'{len(qurancom_spelling)} differ only in ا و ی (hamza seat or spelling; listed below), '
          f'**{len(qurancom_bad)} differ**.\n')
    print('| volume | ayah marks | Tanzil: differ | Tanzil: spelling only | Quran.com: differ |\n|---|---|---|---|---|')
    for name, count, tz_bad, spelt, qc_bad in per_volume:
        print(f'| {name} | {count} | {tz_bad} | {spelt} | {qc_bad} |')
    for title, rows, source in (('Words differ from Tanzil', tanzil_bad, 'Tanzil'),
                                ('Letters differ from Quran.com', qurancom_bad, 'Quran.com'),
                                ('Same words as Tanzil, other spelling (hamza seat or Indo-Pak rasm)', spelling,
                                 'Tanzil'),
                                ('Quran.com: differs only in ا و ی (hamza seat or spelling)', qurancom_spelling,
                                 'Quran.com')):
        if not rows:
            continue
        print(f'\n## {title} ({len(rows)})\n')
        for name, fname, page, mark, other in rows:
            ref = mark.group(0).split('|')[0][1:]
            print(f'- {name} / {fname} p{page} {ref}')
            print(f'  - site: {mark.group(5)}')
            print(f'  - {source}: {other}')


if __name__ == '__main__':
    main()
