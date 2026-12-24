"""The page talks to this. It listens on this PC only, and every request needs the key made at program start."""
import json, os, queue, secrets, subprocess, sys, threading, traceback
from pathlib import Path
from fastapi import Body, Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
import files, listen, media, subs, swear
PAGES = Path(__file__).parent / 'pages'; BUSY = ('waiting', 'preparing', 'listening', 'making')

class Settings:
    """for all files: your own words, how a bleep sounds, which speech model"""
    START = dict(more='', fine='', sound='beep', pad=.1, model='')
    def __init__(self, path):
        self.path, self.lock = path, threading.Lock()
        try: d = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError): d = {}
        self.put({k: v for k, v in d.items() if k in self.START} if isinstance(d, dict) else {}, False)
    def put(self, d, keep=True):
        with self.lock:                                                            # two quick changes must not lose each other
            n = {**getattr(self, 'd', self.START), **{k: d[k] for k in self.START if k in d}}; n['pad'] = min(.5, max(0., float(n['pad']))); n['more'], n['fine'] = str(n['more'])[:5000], str(n['fine'])[:5000]
            if n['sound'] not in ('beep', 'silence') or n['model'] not in ('', *listen.MODELS): raise ValueError('Unknown setting.')
            if keep: self.path.parent.mkdir(parents=True, exist_ok=True); files.write(self.path, n)
            self.d, self.find = n, swear.Finder(n['more'], n['fine'])

class Desk:
    """does one thing at a time, in the order it was asked"""
    def __init__(self, root):
        self.root, self.all, self.todo = Path(root), {}, queue.Queue(); self.root.mkdir(parents=True, exist_ok=True); self.settings = Settings(self.root / 'settings.json')
        for p in sorted(self.root.glob('*/file.json')):
            try: f = files.File(p.parent)
            except (ValueError, KeyError, TypeError): continue                     # a damaged one must not hide the others
            if f.s['state'] in BUSY: f.s.update(state='ready', message='The program was closed before this was finished.')
            self.all[p.parent.name] = f
        threading.Thread(target=self.work, daemon=True).start()
    def busy(self): return any(f.s['state'] in BUSY for f in self.all.values())
    def ask(self, f, what, *a): f.run = files.Runner(); f.s.update(state='waiting', step='', progress=0, message=''); f.save(); self.todo.put((f, f.run, what, a))
    def work(self):
        while True:
            f, run, what, a = self.todo.get()
            if run.off: continue
            try:
                f.s['state'] = what
                if what == 'preparing': f.prepare()
                elif what == 'listening': f.prepare(); f.listen(*a)
                else: f.make(self.settings, *a)
                f.s.update(state='ready', message='')
            except media.Stopped: f.s.update(state='ready', message='Stopped.')
            except (ValueError, RuntimeError, OSError) as e: run.stop(); f.s.update(state='ready', message=str(e))
            except Exception as e: traceback.print_exc(); run.stop(); f.s.update(state='ready', message=f'Something went wrong inside the program: {e}')
            if f.dir.exists(): f.save()

def make_app(root, token):
    k = Desk(root); app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None); app.state.desk = k
    def allowed(q: Request):
        if (q.headers.get('host') or '').rsplit(':', 1)[0] not in ('127.0.0.1', 'localhost') or not secrets.compare_digest((q.headers.get('x-token') or q.query_params.get('t') or '').encode(), token.encode()): raise HTTPException(403, 'This page is only for the program itself.')
    api = dict(dependencies=[Depends(allowed)])
    @app.middleware('http')
    async def not_kept(q, go): r = await go(q); r.headers['Cache-Control'] = 'no-cache'; return r
    @app.exception_handler(ValueError)
    async def said(q, e): return JSONResponse({'detail': str(e)}, 400)
    def get(id):
        if id not in k.all: raise HTTPException(404, 'This file is not in the list.')
        return k.all[id]
    def idle(id):
        f = get(id)
        if f.s['state'] in BUSY: raise HTTPException(409, 'Wait until it is finished, or stop it first.')
        return f
    def brief(id, f): s = f.s; m = f.marks(k.settings); return dict(id=id, count=len(s['lines']), found=len(m), bleeps=sum(x['bleep'] for x in m) + len(s['hand']), playable=f.small.exists(), **{x: s[x] for x in ('name', 'path', 'seconds', 'w', 'h', 'tracks', 'state', 'step', 'progress', 'message', 'lang', 'made')})
    def full(id, f): return brief(id, f) | dict(lines=f.s['lines'], hand=f.s['hand'], marks=f.marks(k.settings), heard=bool(f.spoken))
    def program(): n = k.settings.d['model'] or listen.best(False); return dict(settings=k.settings.d, speech=listen.installed(), model=n, size=listen.MODELS[n], here=listen.here(n))

    @app.get('/', response_class=HTMLResponse, **api)
    def page(): return (PAGES / 'index.html').read_text(encoding='utf-8')
    @app.get('/api/settings', **api)
    def settings(): return program()
    @app.put('/api/settings', **api)
    def change(d: dict = Body()): k.settings.put(d); return program()
    @app.get('/api/files', **api)
    def every(): return [brief(i, f) for i, f in sorted(k.all.items(), key=lambda x: -x[1].s['added'])]
    @app.post('/api/files', **api)
    def add(paths: list[str] = Body(embed=True)):
        new, no = [], []
        for t in paths:
            p = Path(t.strip().strip('"'))
            if not t.strip(): continue
            if not p.is_absolute() or not p.exists(): no.append(f'{p} was not found.'); continue
            L = sorted(f for f in p.iterdir() if f.suffix.lower() in media.VIDEO | media.SOUND and not f.name.startswith('.')) if p.is_dir() else [p]
            if not L: no.append(f'There is no video or sound file in {p.name}.')
            for x in L:
                try: f = files.add(k.root, x)
                except (ValueError, OSError) as e: no.append(str(e)); continue
                k.all[f.dir.name] = f; k.ask(f, 'preparing'); new.append(f.dir.name)
        return {'new': new, 'problems': no}
    @app.get('/api/files/{id}', **api)
    def one(id: str): return full(id, get(id))
    @app.delete('/api/files/{id}', **api)
    def remove(id: str): files.remove(idle(id)); del k.all[id]; return {}
    @app.put('/api/files/{id}/lines', **api)
    def lines(id: str, lines: list = Body(), hand: list = Body([])):
        f = idle(id)
        try: f.lines(lines, hand)
        except TypeError: raise ValueError('These are not subtitle lines.')
        return full(id, f)
    @app.post('/api/files/{id}/srt', **api)
    def srt(id: str, text: str = Body(embed=True)):
        L = subs.read_srt(text)
        if not L: raise ValueError('There are no subtitles in this file.')
        return {'lines': L}
    @app.post('/api/files/{id}/listen', **api)
    def hear(id: str, lang: str = Body('', embed=True)): f = idle(id); k.ask(f, 'listening', lang if lang.isalpha() and len(lang) < 4 else '', k.settings.d['model']); return brief(id, f)
    @app.post('/api/files/{id}/make', **api)
    def clean(id: str, burn: bool = Body(False), mask: bool = Body(True)): f = idle(id); f.same_file(); k.ask(f, 'making', burn, mask); return brief(id, f)
    @app.post('/api/files/{id}/stop', **api)
    def stop(id: str):
        f = get(id); waiting = f.s['state'] == 'waiting'; f.run.stop()
        if waiting: f.s.update(state='ready', message='Stopped.'); f.save()
        return brief(id, f)
    @app.get('/api/files/{id}/play', **api)
    def play(id: str):
        p = get(id).small
        if not p.exists(): raise HTTPException(404, 'The file is not there any more.')
        return FileResponse(p)
    @app.post('/api/files/{id}/open', **api)
    def show(id: str):
        d = (get(id).s['made'] or {}).get('folder')
        if not d or not Path(d).is_dir(): raise HTTPException(404, 'The folder is not there any more.')
        if sys.platform == 'win32': os.startfile(d)
        else: subprocess.Popen(['open' if sys.platform == 'darwin' else 'xdg-open', d], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return {}
    app.mount('/', StaticFiles(directory=PAGES)); return app
