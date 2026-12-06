"""Shared helpers for Arabic text: normalisation, the Qur'an reference text and the hadith corpus.

Reference data lives in reference/ (not committed; fetch with tools/get_reference.sh):
  qurancom/indopak.json  Qur'an, Indo-Pak script, from Quran.com (the text put on the site; owner, 2026-12-06)
  ara-quransimple.json   Qur'an, simple script (only its word division is used)
  ara-<book>.json        hadith collections with harakat (used only for checking)
The last two come from the fawazahmed0 quran-api / hadith-api projects (public domain).
"""
import os, re, json, difflib, unicodedata
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REF = os.path.join(ROOT, 'reference')

# Letters folded to one form, so Urdu-typed Arabic (ی ہ ک) matches the Arabic reference (ي ه ك).
FOLD = str.maketrans({'ك': 'ک', 'ڪ': 'ک', 'ٮ': 'ی', 'ٴ': '', 'ي': 'ی', 'ى': 'ی', 'ه': 'ہ', 'ة': 'ہ', 'ۃ': 'ہ', 'ۂ': 'ہ', 'ھ': 'ہ',
                      'أ': 'ا', 'إ': 'ا', 'ٱ': 'ا', 'آ': 'ا', 'ؤ': 'و', 'ئ': 'ی', 'ۓ': 'ے', 'ٰ': 'ا'})
# Harakat, Qur'anic marks, tatweel, punctuation, bidi marks.
MARKS = re.compile(r'[ؐ-ًؚ-ٟۖ-ۭ࣓-ࣿـ‌-‏'
                   r'"\'“”‘’«»()\[\]{}،,.:؛!؟?\-۔﴿﴾]')


def norm(s):
    """Skeleton of an Arabic/Urdu string: no marks, folded letters, no alif/hamza, single spaces."""
    s = MARKS.sub('', s.translate(FOLD))
    s = s.replace('ء', '').replace('ا', '')          # imla'i vs rasm differences mostly involve alif
    return re.sub(r'\s+', ' ', s).strip()


def ratio(a, b):
    return difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()


# ---------------------------------------------------------------- Qur'an
# Every ayah on the site is Quran.com's Indo-Pak text (owner, 2026-12-06), with three words as the owner's
# mushaf writes them. Quran.com draws some pause signs with private-use characters of its own font; they are
# written with the Unicode signs, and its zero-width and bidi characters are dropped.
QURANCOM = os.path.join(REF, 'qurancom', 'indopak.json')
_PUA = {'\ue003': '\u0615', '\ue01a': '\u0617', '\ue01b': '\u08d5', '\ue01c': '\u08d7', '\ue01e': '\u08de',
        '\ue01f': '\u08df', '\ue022': '\u08d6'}
OWNER_WORDS = {(20, 71): ('وَّلَاُصَلِّبَـنَّكُمۡ', 'وَّلَاُوصَلِّبَـنَّكُمۡ'),     # owner's mushaf, 2026-12-06
               (20, 94): ('يَابۡنَؤُمَّ', 'يَبۡنَؤُمَّ'),
               (4, 142): ('خَادِعُوْهُمۡ', 'خَادِعُهُمۡ')}


def qurancom_clean(text):
    text = re.sub('[\ue000-\uf8ff]', lambda m: _PUA.get(m.group(), ''), text)
    text = re.sub('[\u200b-\u200f\ufeff]', '', text).replace('\u2002', ' ').replace('\ufe8e', 'ا')
    text = text.translate(str.maketrans('ڪکیہ', 'ككيه'))                   # Urdu letter forms → Arabic
    text = re.sub(r' +(?=[\u0610-\u061a\u06d6-\u06ed\u08d3-\u08ff]+(?: |$))', '', text)   # a pause sign to its word
    # a word run on after a pause sign (اَلِيۡمٌۙۢبِمَا 2:10): a space before the next word
    text = re.sub('([\u0615-\u0617\u06d6-\u06db\u08d5-\u08df][\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u08d3-\u08ff]*)'
                  '(?=[\u0621-\u064a\u0671-\u06d3])', r'\1 ', text)
    text = re.sub(r' +(?=ـ)', '', text)                                     # اَوۡلِيٰٓ ـــُٔهُمُ 2:257
    return re.sub(r'\s+', ' ', text).strip()


# words that Quran.com's text runs together or splits, as the Indo-Pak mushaf divides them
# ayah: (letters before, letters after, whether a space goes between)
_SPACING = {(6, 77): [('را', 'القمر', True)], (56, 23): [('اللءلوٴ', 'المکنون', True)],
            (18, 110): [('یرجوا', 'لقاء', True)], (4, 140): [('جامع', 'المنفقین', True)],
            (25, 58): [('خبیر', 'ا', False)], (4, 172): [('عباد', 'تہ', False)], (37, 52): [('اء', 'نک', False)],
            (2, 172): [('یا', 'یہا', False)], (9, 23): [('یا', 'یہا', False)], (10, 23): [('یا', 'یہا', False)],
            (4, 171): [('ا', 'لقیہا', False)], (49, 13): [('ا', 'تقیکم', False)], (31, 13): [('لا', 'بنہ', False)]}
_LOOSE = {'ا': '[اٰ]', 'ک': '[كک]', 'ی': '[يیىٮ]', 'ہ': '[هہ]', 'ء': '[ءٴؤ]'}


def _loose(letters):
    """A regex for a word of these letters with any vowel marks and pause signs."""
    mark = '[\u0610-\u061a\u0640\u064b-\u065f\u0670\u06d6-\u06ed\u08d3-\u08ff]*'
    return mark.join(_LOOSE.get(c, re.escape(c)) for c in letters) + mark


def load_qurancom():
    """[(surah, ayah, text)] in order, cleaned, with the owner's three words."""
    if not os.path.exists(QURANCOM):
        raise SystemExit('reference/qurancom/indopak.json is missing: run  bash tools/get_reference.sh')
    out = []
    for v in json.load(open(QURANCOM, encoding='utf-8'))['verses']:
        key = tuple(map(int, v['verse_key'].split(':')))
        text = qurancom_clean(v['text_indopak'])
        for a, b, space in _SPACING.get(key, ()):
            text, n = re.subn(f'(?<!\\S)({_loose(a)}) ?({_loose(b)})(?!\\S)', r'\1 \2' if space else r'\1\2', text)
            assert n == 1, (key, a, b, n)
        if key in OWNER_WORDS:
            old, new = OWNER_WORDS[key]
            words = text.split()
            hits = [i for i, w in enumerate(words) if norm(w) == norm(old)]
            assert len(hits) == 1, (key, old)
            words[hits[0]] = new + re.search('[\u0610-\u061a\u06d6-\u06dc\u08d3-\u08ff]*$', words[hits[0]]).group()
            text = ' '.join(words)
        out.append((*key, text))
    if len(out) != 6236:
        raise SystemExit(f'Quran.com text has {len(out)} ayat, expected 6236')
    return out


class Quran:
    """Qur'an text with a character-level search on letter skeletons, so that a quotation is found even
    when it starts inside a word (اٰتُوا for وَاٰتُوا) or the typing differs by a letter."""
    K = 4

    def __init__(self):
        data = load_qurancom()
        simple = json.load(open(os.path.join(REF, 'ara-quransimple.json'), encoding='utf-8'))['quran']
        self.words = []          # (surah, ayah, word as printed)
        for (su, ay, text), sv in zip(data, simple):
            assert (su, ay) == (sv['chapter'], sv['verse'])
            for w in self._rejoin(text.split(), sv['text'].split()):
                self.words.append((su, ay, w))
        self.flat = []           # skeleton letters of the whole text
        self.where = []          # for each letter: (word index, index of the letter inside the printed word)
        for wi, (_, _, w) in enumerate(self.words):
            for ci, c in enumerate(w):
                if norm(c):
                    self.flat.append(norm(c)); self.where.append((wi, ci))
        self.flat = ''.join(self.flat)
        self.grams = defaultdict(list)
        for i in range(len(self.flat) - self.K + 1):
            self.grams[self.flat[i:i + self.K]].append(i)

    @staticmethod
    def _rejoin(toks, ref):
        """The Indo-Pak text splits a few words (وَ هُوَ, دَآ بَّةٍ, or after an iqlab mark) and runs a few together
        (اَوۡكَصَيِّبٍ); mend them using the words of the simple-script text. Stray mark-only tokens join the word
        before."""
        key = lambda w: ''.join(c for c in w.replace('ٰ', '').replace('ٴ', 'ء').translate(FOLD)
                                if unicodedata.category(c) == 'Lo')
        known, sk = {key(w) for w in ref}, {norm(w) for w in ref}
        word = lambda w: key(w) in known or len(norm(w)) > 2 and norm(w) in sk

        def pieces(t):
            """`t` cut into words of the ayah, or None."""
            if key(t) in known: return [t]
            for k in range(1, len(t)):
                if '\u0621' <= t[k] <= '\u064a' and t[k] != 'ـ' and len(key(t[:k])) > 1 and key(t[:k]) in known:
                    rest = pieces(t[k:])
                    if rest: return [t[:k]] + rest
            return None

        split = []
        for t in toks:                      # words run together (صَالِحًـاوَّلَايُشۡرِكۡ): cut into words
            split += (pieces(t) if not word(t) else None) or [t]
        toks = split
        out, i = [], 0
        while i < len(toks):
            t = toks[i]
            if not key(t) and out:
                out[-1] += t; i += 1; continue
            while i + 1 < len(toks) and key(toks[i + 1]) and (key(t) == 'و' or (
                    not word(t) and word(t + toks[i + 1]))):
                t = t + toks[i + 1]; i += 1
            out.append(t); i += 1
        return out

    def find(self, text):
        """Best match for `text`: (score, start letter, end letter) or None."""
        q = norm(text).replace(' ', '')
        if len(q) < 6: return None
        votes = defaultdict(int)
        for k in range(len(q) - self.K + 1):
            for pos in self.grams.get(q[k:k + self.K], ()):
                votes[pos - k] += 1
        if not votes: return None
        best = None
        top = max(votes.values())
        for s0, v in sorted(votes.items(), key=lambda x: -x[1])[:40]:
            if v < top * 0.6: break
            if self.flat[s0:s0 + len(q)] == q:          # exact: prefer a clean one
                cand = (1.0, s0, s0 + len(q))
                if self.clean(s0, s0 + len(q)): return cand
                best = best if best and best[0] == 1.0 else cand
                continue
            for s in range(max(0, s0 - 3), s0 + 4):
                for L in range(max(4, len(q) - 4), len(q) + 5):
                    r = ratio(q, self.flat[s:s + L])
                    if not best or r > best[0]: best = (r, s, min(len(self.flat), s + L))
        return best

    def text(self, s, e):
        """Printed text for letters s..e-1: whole words, except a leading prefix the quotation left out
        (و، ف، ب ...) is cut, with ayah-end marks between ayat."""
        w0, c0 = self.where[s]; w1, _ = self.where[e - 1]
        out = []
        for wi in range(w0, w1 + 1):
            w = self.words[wi][2]
            if wi == w0 and c0 > 0:
                # keep from the first letter after the previous skeleton letter and its marks
                prev = max(ci for (x, ci) in self.where[s - 3:s] if x == wi) if any(x == wi for x, _ in self.where[s - 3:s]) else -1
                j = prev + 1
                while j < c0 and MARKS.match(w[j]): j += 1
                w = w[j:]
            out.append(w)
            if wi < w1 and self.words[wi + 1][1] != self.words[wi][1]:
                out.append('۝')
        return ' '.join(out)

    def occurrences(self, s, e):
        """All letter ranges with exactly the same skeleton as s..e (the same words occur in several ayat)."""
        q, out, i = self.flat[s:e], [], self.flat.find(self.flat[s:e])
        while i >= 0:
            if self.clean(i, i + len(q)): out.append((i, i + len(q)))
            i = self.flat.find(q, i + 1)
        return out or [(s, e)]

    def surah(self, s):
        return self.words[self.where[s][0]][0]

    def ayah(self, s):
        return self.words[self.where[s][0]][:2]

    def alternatives(self, text, n=3):
        """The `n` ayat closest to `text`: [(score, s, e)] with one entry per ayah, best first."""
        q = norm(text).replace(' ', '')
        votes = defaultdict(int)
        for k in range(len(q) - self.K + 1):
            for pos in self.grams.get(q[k:k + self.K], ()):
                votes[pos - k] += 1
        by_ayah = {}
        for s0, v in sorted(votes.items(), key=lambda x: -x[1])[:60]:
            best = None
            for s in range(max(0, s0 - 3), s0 + 4):
                for L in range(max(4, len(q) - 6), len(q) + 7):
                    r = ratio(q, self.flat[s:s + L])
                    if not best or r > best[0]: best = (r, s, min(len(self.flat), s + L))
            key = self.words[self.where[best[1]][0]][:2]
            if key not in by_ayah or best[0] > by_ayah[key][0]: by_ayah[key] = best
        return sorted(by_ayah.values(), reverse=True)[:n]

    def phrase(self, ref, text):
        """Letter range of the words `text` inside the ayah range `ref` (an owner's chosen replacement)."""
        s, e = self.span(ref)
        q = norm(text).replace(' ', '')
        i = self.flat.find(q, s, e)
        if i < 0: raise ValueError(f'{text!r} not found in {ref}')
        return i, i + len(q)

    def clean(self, s, e):
        """True when the match starts at a word start (or after a one-letter prefix و ف ب ل ک) and ends at a word end."""
        ws, we = self.where[s][0], self.where[e - 1][0]
        before = [self.flat[i] for i in range(max(0, s - 3), s) if self.where[i][0] == ws]
        if len(before) > 1 or (before and before[0] not in 'وفبلک'): return False
        return e >= len(self.where) or self.where[e][0] != we

    def ref(self, s, e):
        (a1, b1, _), (a2, b2, _) = self.words[self.where[s][0]], self.words[self.where[e - 1][0]]
        if a1 != a2: return f'{a1}:{b1}-{a2}:{b2}'
        return f'{a1}:{b1}' if b1 == b2 else f'{a1}:{b1}-{b2}'

    def span(self, ref):
        """Letter range (s, e) covering a reference like 9:119 or 41:30-32."""
        m = re.match(r'(\d+):(\d+)(?:-(?:(\d+):)?(\d+))?$', ref)
        a1, b1 = int(m.group(1)), int(m.group(2))
        a2 = int(m.group(3) or a1); b2 = int(m.group(4) or b1)
        if not hasattr(self, '_ayah_span'):
            self._ayah_span = {}
            for i, (wi, _) in enumerate(self.where):
                k = self.words[wi][:2]
                self._ayah_span[k] = (self._ayah_span.get(k, (i, i))[0], i + 1)
        return self._ayah_span[(a1, b1)][0], self._ayah_span[(a2, b2)][1]


# ---------------------------------------------------------------- surah names (as the books write them)
_NAME_FOLD = str.maketrans({'ك': 'ک', 'ڪ': 'ک', 'ٮ': 'ی', 'ٴ': '', 'ي': 'ی', 'ى': 'ی', 'ه': 'ہ', 'ة': 'ہ', 'ۃ': 'ہ', 'ۂ': 'ہ', 'أ': 'ا',
                            'إ': 'ا', 'آ': 'ا', 'ٰ': ''})
SURAHS = ('الفاتحة البقرة آل_عمران النساء المائدة الانعام الاعراف الانفال التوبة یونس ہود یوسف الرعد ابراہیم الحجر '
          'النحل بنی_اسرائیل الکہف مریم طہ الانبیاء الحج المؤمنون النور الفرقان الشعراء النمل القصص العنکبوت الروم '
          'لقمان السجدة الاحزاب سبا فاطر یس الصافات ص الزمر غافر حم_السجدة الشوری الزخرف الدخان الجاثیة الاحقاف '
          'محمد الفتح الحجرات ق الذاریات الطور النجم القمر الرحمن الواقعة الحدید المجادلة الحشر الممتحنة الصف '
          'الجمعة المنافقون التغابن الطلاق التحریم الملک القلم الحاقة المعارج نوح الجن المزمل المدثر القیامة الدہر '
          'المرسلات النبا النازعات عبس التکویر الانفطار المطففین الانشقاق البروج الطارق الاعلی الغاشیة الفجر البلد '
          'الشمس اللیل الضحی الانشراح التین العلق القدر البینة الزلزال العادیات القارعة التکاثر العصر الہمزة الفیل '
          'قریش الماعون الکوثر الکافرون النصر اللہب الاخلاص الفلق الناس').split()
SURAH_NO = {s.replace('_', ' ').translate(_NAME_FOLD): i + 1 for i, s in enumerate(SURAHS)}
SURAH_NO.update({'فصلت': 41, 'الاسراء': 17, 'المومن': 40, 'المومنون': 23, 'الانسان': 76, 'آل عمران'.translate(_NAME_FOLD): 3})
CITE = re.compile(r'^[\s"”۔]*\((?:سورۃ|سورہ|سورة)?\s*([^()0-9۰-۹،,:]+?)\s*[،,:]?\s*(?:آیت(?:\s*نمبر)?)?\s*([0-9۰-۹]+)')
_DIG = str.maketrans('۰۱۲۳۴۵۶۷۸۹', '0123456789')


def cited_surah(after):
    """(surah, ayah) of a citation such as (التوبہ آیت نمبر ۱۱۹) right after a quotation, or None."""
    m = CITE.match(after)
    if not m: return None
    name = re.sub(r'\s*آیت.*$', '', m.group(1)).strip().translate(_NAME_FOLD).rstrip('،, ')
    no = SURAH_NO.get(name)
    return (no, int(m.group(2).translate(_DIG))) if no else None


# ---------------------------------------------------------------- hadith
HADITH_BOOKS = ['bukhari', 'muslim', 'abudawud', 'tirmidhi', 'nasai', 'ibnmajah', 'malik', 'nawawi', 'qudsi']
BOOK_NAMES = {'bukhari': 'صحیح بخاری', 'muslim': 'صحیح مسلم', 'abudawud': 'سنن ابی داؤد', 'tirmidhi': 'سنن ترمذی',
              'nasai': 'سنن نسائی', 'ibnmajah': 'سنن ابن ماجہ', 'malik': 'موطا مالک', 'nawawi': 'اربعین نووی',
              'qudsi': 'احادیث قدسیہ'}


class Hadith:
    def __init__(self):
        self.recs = []      # (book, number, normalised words)
        self.tri = defaultdict(set)
        for b in HADITH_BOOKS:
            p = os.path.join(REF, f'ara-{b}.json')
            if not os.path.exists(p): continue
            for h in json.load(open(p, encoding='utf-8'))['hadiths']:
                w = norm(h['text']).split()
                k = len(self.recs); self.recs.append((b, h['hadithnumber'], w, h['text']))
                for i in range(len(w) - 2): self.tri[(w[i], w[i + 1], w[i + 2])].add(k)

    def find(self, text, top=3):
        """Closest passages for `text`: [(score, book, number, matched normalised words, full text)]."""
        q = norm(text).split()
        if len(q) < 3: return []
        cnt = defaultdict(int)
        for i in range(len(q) - 2):
            for k in self.tri.get(tuple(q[i:i + 3]), ()): cnt[k] += 1
        qs = ' '.join(q); out = []
        for k, _ in sorted(cnt.items(), key=lambda x: -x[1])[:10]:
            b, n, w, full = self.recs[k]
            best = (0, '')
            starts = {i - j for j in range(len(q) - 2) for i in range(len(w) - 2)
                      if tuple(w[i:i + 3]) == tuple(q[j:j + 3])}
            for s in {max(0, x + d) for x in starts for d in (-1, 0, 1)}:
                for L in (len(q) - 1, len(q), len(q) + 1):
                    seg = ' '.join(w[s:s + L]); r = ratio(qs, seg)
                    if r > best[0]: best = (r, seg)
            out.append((best[0], b, n, best[1], full))
        return sorted(out, reverse=True)[:top]
