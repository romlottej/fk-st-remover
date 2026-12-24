"""Without the window, for scripts and agents: writes the subtitles, bleeps every swear word, makes the clean copy. Prints JSON."""
import argparse, json, sys, tempfile
from pathlib import Path
import files, listen, media, server, subs

def clean(path, home, srt=None, lang='', settings=None, burn=False, model=None):
    """the settings of the program are not used, only what is given here"""
    s = server.Settings(Path(home) / 'settings.json'); s.put(settings or {}); f = files.add(home, path)
    if srt: f.lines(subs.read_srt(Path(srt).read_text(encoding='utf-8-sig')), [])
    else: f.listen(lang, s.d['model'], model)
    for m in reversed(f.marks(s)):
        t = f.s['lines'][m['line']]
        if not m['bleep']: t[2] = t[2][:m['at']] + '*' + t[2][m['at']:m['to']] + '*' + t[2][m['to']:]
    words = f.marks(s); f.make(s, burn, True); return f.s['made'] | dict(words=[{k: w[k] for k in ('text', 'start', 'end')} for w in words])

if __name__ == '__main__':
    a = argparse.ArgumentParser(description=__doc__); a.add_argument('file', type=Path); a.add_argument('--srt', type=Path, help='use these subtitles, do not listen'); a.add_argument('--lang', default='', help='en, hu, de ...; left out: it finds out by itself'); a.add_argument('--more', default='', help='also swear words, with commas; word* takes every ending')
    a.add_argument('--fine', default='', help='never bleep these'); a.add_argument('--silence', action='store_true', help='silence in place of the bleep'); a.add_argument('--burn', action='store_true', help='subtitles in the picture'); a.add_argument('--model', default='', choices=['', *listen.MODELS]); o = a.parse_args()
    try:
        with tempfile.TemporaryDirectory() as home: print(json.dumps(clean(o.file.absolute(), home, o.srt, o.lang, dict(more=o.more, fine=o.fine, model=o.model, sound='silence' if o.silence else 'beep'), o.burn), ensure_ascii=False))
    except (ValueError, OSError) as e: sys.exit(str(e))
