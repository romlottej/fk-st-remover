"""One folder for every file: what was said, the subtitle lines and the bleeps. The original is only read."""
import json, re, shutil, subprocess, threading, time
from pathlib import Path
import listen, make, media, subs

def write(path, d): t = path.with_suffix('.partial'); t.write_text(json.dumps(d, ensure_ascii=False), encoding='utf-8'); t.replace(path)

class Runner:
    """starts every outside program, so that Stop reaches all of them"""
    def __init__(self): self.lock, self.live, self.off = threading.Lock(), set(), False
    def popen(self, a, **k):
        with self.lock:
            if self.off: raise media.Stopped
            p = subprocess.Popen([media.tool(a[0]), *map(str, a[1:])], **{**media.FLAGS, **k}); self.live = {q for q in self.live if q.poll() is None} | {p}; return p
    def check(self):
        if self.off: raise media.Stopped
    def stop(self):
        with self.lock:
            self.off = True
            for p in self.live:
                if p.poll() is None: p.kill()

class File:
    def __init__(self, d): self.dir, self.lock, self.run = Path(d), threading.RLock(), Runner(); self.s = json.loads((self.dir / 'file.json').read_text(encoding='utf-8')); self.spoken = [tuple(w) for w in self.read('words.json')]
    def read(self, name):
        try: return json.loads((self.dir / name).read_text(encoding='utf-8'))
        except FileNotFoundError: return []
    def save(self):
        with self.lock: write(self.dir / 'file.json', self.s)
    def tell(self, step, p=0.0): self.s.update(step=step, progress=round(min(max(p, 0), 1), 3))
    @property
    def path(self): return Path(self.s['path'])
    @property
    def small(self): return self.dir / f"small.{'mp4' if self.s['w'] else 'm4a'}" if self.s['copy'] else self.path
    def same_file(self):
        """the original must still be the one that was added"""
        if not self.path.is_file(): raise ValueError(f'{self.path} is not there any more. Put it back, or connect its disk.')
        if self.path.stat().st_size != self.s['bytes']: raise ValueError(f'{self.path.name} was changed since it was added. Add it again.')

    def prepare(self):
        """a small copy, when a browser cannot play the original"""
        self.same_file()
        if not self.s['copy'] or self.small.exists(): return
        name = 'Making a small copy to play'; self.tell(name); tmp = self.small.with_stem('small.partial'); picture = ['-map', '0:v:0', '-vf', 'scale=-2:540,setsar=1,format=yuv420p', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '24', '-g', '30'] if self.s['w'] else ['-vn']
        with open(self.dir / 'copy.txt', 'w+b') as log:
            p = self.run.popen(['ffmpeg', '-v', 'error', '-nostdin', '-y', '-progress', 'pipe:1', '-i', self.path, *picture, '-map', '0:a:0', '-c:a', 'aac', '-ac', 2, '-b:a', '160k', '-af', 'aresample=async=1:first_pts=0', '-movflags', '+faststart', tmp], stdout=subprocess.PIPE, stderr=log, stdin=subprocess.DEVNULL)
            for l in p.stdout:
                m = re.match(rb'out_time_us=(\d+)', l)
                if m: self.tell(name, int(m[1]) / 1e6 / self.s['seconds'])
            p.stdout.close(); p.wait(); self.run.check(); log.seek(0)
            if p.returncode: raise ValueError(f"{self.path.name} could not be read. {log.read().decode('utf-8', 'replace').strip()[-200:]}")
        tmp.replace(self.small)
    def listen(self, lang='', name='', model=None):
        self.same_file(); words, lang = listen.write_down(self.run, self.path, self.s['seconds'], self.tell, lang, name, model); write(self.dir / 'words.json', words); self.spoken = [tuple(w) for w in words]
        with self.lock: self.s.update(lines=subs.make(self.spoken, self.s['seconds']), lang=lang)
        if not words: raise ValueError('No speech was heard in this file.')
    def lines(self, lines, hand):
        end = self.s['seconds']; hand = sorted([round(max(0., float(a)), 3), round(min(end, float(b)), 3)] for a, b in hand); lines = subs.clean(lines)
        if any(not b > a for a, b in hand): raise ValueError('A bleep must end after it starts.')
        with self.lock: self.s.update(lines=lines, hand=hand); self.save()
    def marks(self, settings): return subs.marks(self.s['lines'], self.spoken, settings.find, settings.d['pad'])
    def make(self, settings, burn, mask):
        self.same_file(); r = subs.ranges(self.marks(settings), self.s['hand'])
        if not r and not self.s['lines']: raise ValueError('There is nothing to do yet: no subtitles and no bleep.')
        self.s['made'] = make.clean_copy(self.run, self.path, self.s['lines'], r, self.tell, settings.d['sound'], burn, mask)

def add(root, path):
    path = Path(path); m = media.probe(path); root = Path(root); base = re.sub(r'[^\w .()-]', '_', path.stem).strip(' .')[:60] or 'file'; d, i = root / base, 2
    while d.exists(): d = root / f'{base} {i}'; i += 1
    d.mkdir(parents=True)
    write(d / 'file.json', dict(name=path.stem, path=str(path.absolute()), bytes=path.stat().st_size, seconds=m.seconds, w=m.width, h=m.height, tracks=m.tracks, copy=not m.plain, added=time.time(), state='waiting', step='', progress=0, message='', lines=[], hand=[], lang='', made=None)); return File(d)
def remove(f): shutil.rmtree(f.dir, ignore_errors=True)
