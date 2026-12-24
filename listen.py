"""Writes down what is said, with the time of every word. The speech model runs on this PC; only its first download uses the internet."""
import gc, importlib.util, os, subprocess
import numpy as np, psutil
import media
RATE = 16000; MODELS = {'small': .5, 'turbo': 1.6, 'large-v3': 3.1}       # GB to download

def installed(): return importlib.util.find_spec('faster_whisper') is not None
def card():
    try: import ctranslate2; return ctranslate2.get_cuda_device_count() > 0
    except Exception: return False
def best(gpu): return 'large-v3' if gpu else 'turbo' if psutil.virtual_memory().total > 7e9 else 'small'       # turbo needs 2 GB of memory while it works, small 0.8
def here(name):
    if not installed(): return False
    from faster_whisper import download_model
    try: download_model(name, local_files_only=True); return True
    except Exception: return False

def load(name, gpu):
    from faster_whisper import WhisperModel
    return WhisperModel(name, device='cuda' if gpu else 'cpu', compute_type='int8_float16' if gpu else 'int8', cpu_threads=0 if gpu else max(2, (os.cpu_count() or 4) // 2))

def quiet_place(x, want, reach):
    """the quietest 0.3 s near a place, to cut there and not in a word"""
    n = int(.3 * RATE); lo = max(0, want - reach); hi = min(len(x) - n, want + reach)
    if hi <= lo: return want
    at = np.arange(lo, hi, n // 3); return int(min(at, key=lambda i: float(np.abs(x[i:i + n]).mean()))) + n // 2

def blocks(run, path):
    """the sound in pieces of about 8 minutes, so that hours do not have to fit into the memory: (start in seconds, samples)"""
    p = run.popen(['ffmpeg', '-v', 'error', '-nostdin', '-i', path, '-map', '0:a:0', '-af', 'aresample=async=1:first_pts=0', '-ac', 1, '-ar', RATE, '-f', 'f32le', '-'], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL); size = 8 * 60 * RATE; reach = 20 * RATE; have = np.zeros(0, np.float32); start = 0
    while True:
        b = p.stdout.read((size + reach - len(have)) * 4); run.check(); have = np.concatenate([have, np.frombuffer(b[:len(b) // 4 * 4], np.float32)])
        if len(have) < size + reach:
            if len(have): yield start / RATE, have
            p.wait(); return
        cut = quiet_place(have, size, reach); yield start / RATE, have[:cut]; have = have[cut:]; start += cut

def write_down(run, path, seconds, tell, lang='', name='', model=None):
    """([(start, end, word)], language)"""
    gpu = model is None and card(); name = name or best(gpu)
    if model is None:
        if not installed(): raise ValueError('The speech part is not installed. Start the program with start.bat or start.command, or load an .srt file.')
        tell('Getting the speech model ready' if here(name) else f'Downloading the speech model, {MODELS.get(name, 0)} GB. Only this once', 0)
        from faster_whisper import download_model
        try: download_model(name)
        except Exception as e:
            if not here(name): raise ValueError(f'The speech model could not be downloaded ({type(e).__name__}). Connect to the internet and try again.')
        run.check(); model = load(name, gpu)
    out = []; lang = lang or None
    try:
        for start, x in blocks(run, path):
            def one():
                got = []; seg, info = model.transcribe(x, language=lang, word_timestamps=True, vad_filter=True, beam_size=5 if gpu or name == 'small' else 2, condition_on_previous_text=False)
                for s in seg:
                    run.check(); got += [(round(float(start + w.start), 3), round(float(start + max(w.end, w.start + .02)), 3), w.word.strip()) for w in s.words or [] if w.word.strip()]; tell('Writing down what is said', (start + s.end) / seconds)
                return got, info
            try: got, info = one()
            except RuntimeError:                                          # a card without its CUDA libraries, or with too little memory
                if not gpu: raise
                model = None; gc.collect(); gpu = False; name = best(False); model = load(name, False); got, info = one()
            out += got
            if got: lang = lang or info.language                              # guessed once, not again for every piece
    finally: model = None; gc.collect()
    for i in range(len(out) - 1): out[i] = (out[i][0], max(out[i][0] + .01, min(out[i][1], out[i + 1][0])), out[i][2])
    return out, lang or ''
