"""The clean copy: every bleep in the sound, the picture untouched, the subtitles beside it or in it. The original is only read."""
import shutil, subprocess
from pathlib import Path
import numpy as np
import media, subs
FONTS = Path(__file__).parent / 'data'; LEVEL = .11                         # loudness of the tone, about as loud as a voice

def cover(x, at, rate, ranges, sound='beep'):
    """a piece of sound (samples x channels) that starts at sample `at`, with the ranges covered; 4 ms ramps, so nothing clicks"""
    ramp = max(1, rate // 250); n = len(x); i = np.arange(at, at + n)
    for a, b in ranges:
        lo, hi = round(a * rate), round(b * rate)
        if hi <= at or lo >= at + n or hi - lo < 2: continue
        k = slice(max(lo - at, 0), min(hi - at, n)); t = i[k]; g = np.clip(np.minimum(t - lo + 1, hi - t) / ramp, 0, 1).astype(np.float32)[:, None]
        tone = (LEVEL * np.sin(2 * np.pi * 1000 * t / rate)).astype(np.float32)[:, None] if sound == 'beep' else 0
        x[k] = x[k] * (1 - g) + tone * g
    return x

def free(folder, name):
    """a folder name that is not taken: earlier results are never overwritten"""
    d = folder / f'{name} clean'; n = 2
    while d.exists(): d = folder / f'{name} clean {n}'; n += 1
    return d

def shape(path, m, burn):
    """file ending and sound format of the copy"""
    end = path.suffix.lower()
    if not m.video: return ('.wav', ['-c:a', 'pcm_s24le']) if end in ('.wav', '.flac', '.aif', '.aiff') else ('.mp3', ['-c:a', 'libmp3lame', '-b:a', '320k']) if end == '.mp3' else ('.m4a', ['-c:a', 'aac', '-b:a', '256k'])
    return ('.mp4' if burn else end if end in ('.mp4', '.mov', '.m4v') else '.mkv'), ['-c:a', 'aac', '-b:a', '256k']

def clean_copy(run, path, lines, ranges, tell, sound='beep', burn=False, mask=True, out=None):
    path = Path(path); m = media.probe(path); burn = burn and bool(m.video) and any(l[2].strip() for l in lines)
    if burn and not media.can_burn(): raise ValueError('This ffmpeg cannot write subtitles into the picture: it was built without libass. The README names one that can.')
    folder = free(Path(out) if out else path.parent, path.stem); tmp = folder.with_name(folder.name + '.partial'); end, codec = shape(path, m, burn); rate, ch = m.rate, min(m.channels, 8); shutil.rmtree(tmp, ignore_errors=True)
    try: tmp.mkdir(parents=True)
    except OSError as e: raise ValueError(f'Nothing can be written beside the original ({e.strerror}). Copy the file to another folder first.')
    try:
        text = subs.srt(lines, mask); picture = []
        if text: (tmp / f'{path.stem} clean.srt').write_text(text, encoding='utf-8-sig')             # the mark at the start keeps ő and ű right in Windows programs
        if m.video: picture = ['-map', '0:v:0', '-c:v', 'copy']
        if burn:
            (tmp / 'burn.srt').write_text(text, encoding='utf-8'); [shutil.copy(f, tmp) for f in FONTS.glob('*.otf')]; wide = m.width >= m.height
            picture = ['-map', '0:v:0', '-vf', f"subtitles=burn.srt:fontsdir=.:force_style='FontName=Montserrat SemiBold,FontSize={15 if wide else 9},Outline=1,Shadow=0,MarginV={18 if wide else 40}'", '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p']
        raw = ['-f', 'f32le', '-ar', rate, '-ac', ch]; file = tmp / f'{path.stem} clean{end}'
        with open(tmp / 'log.txt', 'w+b') as log:
            read = run.popen(['ffmpeg', '-v', 'error', '-nostdin', '-i', path.resolve(), '-map', '0:a:0', '-af', 'aresample=async=1:first_pts=0', *raw, '-'], stdout=subprocess.PIPE, stderr=log)
            write = run.popen(['ffmpeg', '-v', 'error', '-nostdin', '-y', *(['-i', path.resolve()] if m.video else []), *raw, '-i', 'pipe:0', *picture, '-map', '1:a:0' if m.video else '0:a:0', *codec, *(['-movflags', '+faststart'] if end in ('.mp4', '.mov', '.m4v', '.m4a') else []), file.resolve()], stdin=subprocess.PIPE, stderr=log, cwd=tmp)
            at = 0; size = rate // 2 * ch * 4
            try:
                while b := read.stdout.read(size):
                    x = np.frombuffer(b[:len(b) // (4 * ch) * 4 * ch], np.float32).reshape(-1, ch).copy(); write.stdin.write(cover(x, at, rate, ranges, sound).tobytes()); at += len(x); tell('Making the clean copy', .97 * at / rate / m.seconds)
                write.stdin.close()
            except (BrokenPipeError, OSError): pass                          # the reason is in the log
            read.stdout.close(); bad = read.wait() | write.wait(); run.check(); log.seek(0); said = log.read().decode('utf-8', 'replace').strip()
        if bad or not file.exists(): raise ValueError(f'The clean copy could not be made. {said[-300:]}')
        for f in ('log.txt', 'burn.srt', *(f.name for f in FONTS.glob('*.otf'))): (tmp / f).unlink(missing_ok=True)
        made = media.probe(file)
        if abs(made.seconds - m.seconds) > max(.5, m.seconds * .002): raise ValueError(f'The clean copy came out {made.seconds:.1f} s long, the original is {m.seconds:.1f} s. It was not kept.')
        tmp.replace(folder); return dict(folder=str(folder), file=file.name, srt=f'{path.stem} clean.srt' if text else '', bleeps=len(ranges), dropped=m.tracks - 1)
    except BaseException: shutil.rmtree(tmp, ignore_errors=True); raise
