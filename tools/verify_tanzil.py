"""Check every ayah in the page notes against the Tanzil Qur'an text (tanzil.net).

Usage:
    bash tools/get_reference.sh                      # once: downloads reference/, including reference/tanzil/
    python3 -I tools/verify_tanzil.py [<vol dir> ...] > reports/tanzil-check.md

The site shows ayat in the Indo-Pak script; Tanzil's Uthmani text is in the Madani script, so the two differ in
vowel marks, pause signs and the way some letters are drawn. They are compared by their letter skeleton
(tools/arabic.py norm(): no marks, alif and hamza dropped, ي/ى/ی folded), which is the same in both scripts when
the words are the same. Every ﴿surah:ayah|text﴾ mark must be a run of whole words inside the Tanzil text of that
ayah (or range). Anything else is listed for the owner.
"""

import os
import re
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from arabic import norm  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
TANZIL = ROOT / 'reference' / 'tanzil' / 'quran-uthmani.txt'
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
    ayat = load_tanzil()
    dirs = [Path(d) for d in sys.argv[1:]] or sorted(
        p.parent for p in ROOT.glob('*/page-notes') if p.is_dir())
    total = 0
    problems, spelling = [], []
    per_volume = []
    for vdir in dirs:
        notes = vdir / 'page-notes' if (vdir / 'page-notes').is_dir() else vdir
        count = bad = spelt = 0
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
                    entry = (vdir.name, path.name, page, mark, verdict, tanzil)
                    if verdict == 'spelling':
                        spelt += 1
                        spelling.append(entry)
                    elif verdict != 'ok':
                        bad += 1
                        problems.append(entry)
        total += count
        per_volume.append((vdir.name, count, spelt, bad))
    print('# Ayat checked against the Tanzil text (tanzil.net, Uthmani)\n')
    print(f'{total} ayah marks checked: {total - len(problems) - len(spelling)} the same letters as Tanzil, '
          f'{len(spelling)} the same words in another spelling, {len(problems)} not confirmed.\n')
    print('| volume | ayah marks | spelling only | not confirmed |\n|---|---|---|---|')
    for name, count, spelt, bad in per_volume:
        print(f'| {name} | {count} | {spelt} | {bad} |')
    for title, rows in (('Not confirmed: the words differ from Tanzil', problems),
                        ('Same words, other spelling (hamza seat or Indo-Pak rasm)', spelling)):
        if not rows:
            continue
        print(f'\n## {title} ({len(rows)})\n')
        for name, fname, page, mark, verdict, tanzil in rows:
            ref = mark.group(0).split('|')[0][1:]
            print(f'- {name} / {fname} p{page} {ref}')
            print(f'  - site: {mark.group(5)}')
            if tanzil:
                print(f'  - Tanzil: {tanzil}')


if __name__ == '__main__':
    main()
