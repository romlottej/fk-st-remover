"""Subtitle lines are [start, end, text] in seconds. A word between *stars* is bleeped."""
import re
from difflib import SequenceMatcher
from math import isfinite

STAR = re.compile(r'\*([^*]+)\*'); WORD = re.compile(r"[^\W_]+(?:['’-][^\W_]+)*")

# ---- .srt
def stamp(s): ms = round(s * 1000); return f'{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}'
def masked(text):
    """f*** for a starred word"""
    return STAR.sub(lambda m: re.sub(r'\w+', lambda w: w[0][0] + '*' * (len(w[0]) - 1), m[1]), text)
def srt(lines, mask=True):
    out = [f'{stamp(a)} --> {stamp(b)}\n' + '\n'.join(x.strip() for x in (masked(t) if mask else t.replace('*', '')).splitlines() if x.strip()) + '\n' for a, b, t in lines if t.strip(' *\n')]
    return '\n'.join(f'{i + 1}\n{x}' for i, x in enumerate(out))
def read_srt(text):
    out = []
    for block in re.split(r'\n\s*\n', text.replace('\r', '').lstrip('\ufeff')):
        m = re.search(r'(?:(\d+):)?(\d+):(\d+)[,.](\d{1,3})\s*-->\s*(?:(\d+):)?(\d+):(\d+)[,.](\d{1,3})[^\n]*\n(.*)', block, re.S)
        if m: t = [int(m[i] or 0) * 3600 + int(m[i + 1]) * 60 + int(m[i + 2]) + float('0.' + m[i + 3]) for i in (1, 5)]; out.append([*t, re.sub(r'<[^>]+>|\{\\[^}]*\}', '', m[9]).replace('*', '').strip()])
    return clean(out)

def clean(lines):
    """what a page or a file sends, made safe: in order, never two at once"""
    out = []
    for a, b, t in sorted(((float(a), float(b), str(t).replace('\r', '')[:2000]) for a, b, t in lines), key=lambda l: l[0]):
        if not (isfinite(a) and isfinite(b)): raise ValueError('A time is not a number.')
        a = max(0., a)
        if out and out[-1][1] > a: out[-1][1] = max(out[-1][0], a)
        out.append([round(a, 3), round(max(b, a + .04), 3), t])
    return out

# ---- lines out of spoken words, [(start, end, text)]
def two_rows(t, chars=42):
    if len(t) <= chars: return t
    cut = min((i for i, c in enumerate(t) if c == ' '), key=lambda i: abs(i - len(t) / 2), default=None); return t if cut is None else t[:cut] + '\n' + t[cut + 1:]
def make(spoken, end, chars=42, seconds=6):
    groups = []
    for w in spoken:
        g = groups[-1] if groups else None
        if not g or len(' '.join(x[2] for x in g)) + 1 + len(w[2]) > chars * 2 or w[1] - g[0][0] > seconds or w[0] - g[-1][1] > .7 or re.search(r'[.!?…]["”’)]*$', g[-1][2]): groups.append([w])
        else: g.append(w)
    out = []
    for i, g in enumerate(groups):
        stop = min(max(g[-1][1], g[0][0] + 1), groups[i + 1][0][0] if i + 1 < len(groups) else end); out.append([g[0][0], max(stop, g[0][0] + .04), two_rows(' '.join(w[2].replace('*', '') for w in g))])
    return clean(out)

# ---- where is a word heard?
plain = lambda s: ''.join(WORD.findall(s)).casefold()
def times(line, spoken):
    """[(start, end)] for each word of a line. Words that were typed in get their share of the gap they stand in."""
    a, b, text = line; words = list(WORD.finditer(text)); near = [w for w in spoken if a - .3 <= (w[0] + w[1]) / 2 <= b + .3 and plain(w[2])]; got = [None] * len(words)
    for i, j, n in SequenceMatcher(None, [plain(m[0]) for m in words], [plain(w[2]) for w in near], False).get_matching_blocks():
        for k in range(n): got[i + k] = tuple(near[j + k][:2])
    i = 0
    while i < len(got):
        if got[i]: i += 1; continue
        j = i
        while j < len(got) and not got[j]: j += 1
        lo = got[i - 1][1] if i else min(a, got[j][0] if j < len(got) else a); hi = got[j][0] if j < len(got) else max(b, lo); inside = [w for w in near if w[0] >= lo - .01 and w[1] <= hi + .01]
        if inside: lo, hi = inside[0][0], inside[-1][1]                    # the word that was misheard sits right here
        size = [len(m[0]) for m in words[i:j]]; t = lo
        for k, n in enumerate(size): got[i + k] = (t, t + (hi - lo) * n / sum(size)); t = got[i + k][1]
        i = j
    return words, got
def marks(lines, spoken, swears, pad=.06):
    """every swear word and every starred word: where it is in the text and when it is heard"""
    out = []
    for n, l in enumerate(lines):
        stars = [m.span() for m in STAR.finditer(l[2])]
        if not stars and not any(swears(m[0]) for m in WORD.finditer(l[2])): continue
        for m, (a, b) in zip(*times(l, spoken)):
            on = any(x < m.start() and m.end() < y for x, y in stars)
            if on or swears(m[0]): out.append(dict(line=n, at=m.start(), to=m.end(), text=m[0], start=round(max(0, a - pad), 3), end=round(b + pad, 3), bleep=on))
    return out
def ranges(marks, hand=()):
    """all bleeps in order, those that touch as one"""
    out = []
    for a, b in sorted([(m['start'], m['end']) for m in marks if m['bleep']] + [tuple(h) for h in hand]):
        if out and a <= out[-1][1] + .02: out[-1][1] = max(out[-1][1], b)
        elif b > a: out.append([a, b])
    return out
