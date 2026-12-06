"""Rewrite the words of every ayah mark ﴿surah:ayah|…﴾ in the page notes from the Qur'an reference text
(Quran.com's Indo-Pak text, tools/arabic.py), keeping where each quotation starts and ends.

Usage:
    python3 -I tools/refresh_ayat.py [--write] [<vol dir> ...]      # default: every volume; report only

A quotation is found inside its own ayah (or range) by letter skeleton, the same test as tools/verify_ayat.py;
"..." and ۝ split it into parts, each found on its own. A mark whose words cannot be found is left as it is and
listed.
"""
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from arabic import Quran, norm  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
MARK = re.compile(r'﴿(\d+:\d+(?:-(?:\d+:)?\d+)?)\|([^﴾\n]*)﴾')
PARTS = re.compile(r'\s*(۝|\.\.\.|…)\s*')


def find(Q, ref, text):
    """Reference text for the words `text` inside ayah range `ref`, or None."""
    try:
        s, e = Q.span(ref)
    except (AttributeError, IndexError):
        return None
    q = norm(text).replace(' ', '')
    if not q:
        return None
    i = Q.flat.find(q, s, e)
    while i >= 0 and not Q.clean(i, i + len(q)):
        i = Q.flat.find(q, i + 1, e)
    if i >= 0:
        return Q.text(i, i + len(q))
    # the seat of a hamza and a few rasm spellings differ (اولیٰٓـٔکم / اولیٰٓـؤکم): و and ی set aside
    keep = [j for j in range(s, e) if Q.flat[j] not in 'وی']
    bare, qb = ''.join(Q.flat[j] for j in keep), re.sub('[وی]', '', q)
    k = bare.find(qb) if qb else -1
    while k >= 0:
        a, b = keep[k], keep[k + len(qb) - 1] + 1
        # widen to the letters set aside at either end of the words
        while a > s and Q.flat[a - 1] in 'وی' and Q.where[a - 1][0] == Q.where[a][0]:
            a -= 1
        while b < e and Q.flat[b] in 'وی' and Q.where[b][0] == Q.where[b - 1][0]:
            b += 1
        if Q.clean(a, b):
            return Q.text(a, b)
        k = bare.find(qb, k + 1)
    return None


def refresh(Q, ref, text):
    bits = PARTS.split(text.strip())
    out = []
    for n, bit in enumerate(bits):
        if n % 2:
            out.append(f' {bit} ')
            continue
        if not norm(bit):
            out.append(bit)
            continue
        new = find(Q, ref, bit)
        if new is None:
            return None
        out.append(new)
    return ''.join(out)


def main():
    args = sys.argv[1:]
    write = '--write' in args
    dirs = [Path(a) for a in args if a != '--write'] or sorted(p.parent for p in ROOT.glob('*/page-notes'))
    Q = Quran()
    total = changed = 0
    failed = []
    for vdir in dirs:
        for path in sorted((vdir / 'page-notes').glob('*.txt')):
            old = path.read_text(encoding='utf-8')

            def sub(m):
                nonlocal total, changed
                total += 1
                new = refresh(Q, m.group(1), m.group(2))
                if new is None:
                    failed.append(f'{vdir.name}/{path.name}: {m.group(0)}')
                    return m.group(0)
                changed += new != m.group(2)
                return f'﴿{m.group(1)}|{new}﴾'

            text = MARK.sub(sub, old)
            if write and text != old:
                path.write_text(text, encoding='utf-8')
    print(f'{total} ayah marks, {changed} rewritten, {len(failed)} not found{"" if write else " (dry run)"}')
    for f in failed:
        print('  ', f)


if __name__ == '__main__':
    main()
