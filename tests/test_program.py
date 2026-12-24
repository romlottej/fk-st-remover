import subprocess, sys, time
from pathlib import Path
from types import SimpleNamespace as NS
import numpy as np, pytest
sys.path.insert(0, str(Path(__file__).parents[1]))
import files, listen, make, media, server, subs, swear
SAID = [(.5, .8, 'This'), (.8, 1.0, 'is'), (1.0, 1.5, 'fucking'), (1.5, 2.0, 'great.'), (3.0, 3.4, 'No'), (3.4, 3.9, 'shit!')]

@pytest.fixture(scope='session')
def talk(tmp_path_factory):
    """6 seconds with a 440 Hz tone as the voice and a second sound track"""
    p = tmp_path_factory.mktemp('src') / 'My talk é.mp4'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'testsrc2=s=640x360:r=25', '-f', 'lavfi', '-i', 'sine=f=440:r=48000', '-t', '6', '-map', '0:v', '-map', '1:a', '-map', '1:a', '-ac', '2', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-c:a', 'aac', str(p)], check=True); return p
@pytest.fixture
def f(talk, tmp_path):
    d = tmp_path / 'in'; d.mkdir(); q = d / talk.name; q.write_bytes(talk.read_bytes()); f = files.add(tmp_path / 'home', q); f.prepare(); f.spoken = SAID; f.s['lines'] = subs.make(SAID, 6); return f
@pytest.fixture
def settings(tmp_path): return server.Settings(tmp_path / 'settings.json')
def sound(p): return np.frombuffer(media.run(['ffmpeg', '-v', 'error', '-i', p, '-map', '0:a:0', '-ac', 1, '-ar', 48000, '-f', 'f32le', '-']), np.float32)
def pitch(x, a, b): y = x[int(a * 48000):int(b * 48000)]; s = np.abs(np.fft.rfft(y * np.hanning(len(y)))); return np.argmax(s) * 48000 / len(y), float(np.sqrt((y ** 2).mean()))

@pytest.mark.parametrize('w', 'fuck Fucking motherfucker shit bullshit bitches asshole cunt dickhead pussy goddamn wanker whore kurva Kurvára baszd bassza megbaszta fasz faszom lófasz geci pina picsába segg szar szarházi beszarok fos buzi köcsög szopd ribanc kibaszott elbaszta leszarom legszarabb balfasz fasznak'.split())
def test_swear_words(w): assert swear.Finder()(w)
@pytest.mark.parametrize('w', 'class pass assume Scunthorpe cocktail peacock Dickens dictionary shiitake shiitakes prickly pussycat basszus basszusgitár baszk fazék faszén faszerkezet faszobor faszi babaszoba szobaszerviz részarány összarculat ufos pince pingvin pincér pici szarvas szarkasztikus Szardínia fosztogat Fosse szoprán szoptat szoba szobor buzgó kúria kurkuma kurta curva hash shift shirt button duck'.split())
def test_harmless_words(w): assert not swear.Finder()(w)
def test_own_words(): f = swear.Finder('scheiß*, merde', 'damn*'); assert f('Scheißegal') and f('merde') and not f('merdeka') and not f('damned')

def test_lines_out_of_words(): assert subs.make(SAID, 6) == [[.5, 2.0, 'This is fucking great.'], [3.0, 4.0, 'No shit!']]
def test_srt_there_and_back():
    L = [[.5, 2.0, 'This is *fucking* great.\nReally.'], [3661.25, 3662.0, 'Őrült ház']]; t = subs.srt(L); assert '00:00:00,500 --> 00:00:02,000' in t and 'f******' in t and '01:01:01,250' in t
    assert subs.read_srt('\ufeff' + t.replace('\n', '\r\n'))[1] == L[1] and 'fucking' in subs.srt(L, False) and subs.read_srt('nothing here') == []
def test_lines_are_never_two_at_once(): assert subs.clean([[2, 3, 'b'], [0, 2.5, 'a']]) == [[0, 2, 'a'], [2, 3, 'b']]
def test_marks_know_when_a_word_is_heard():
    m = subs.marks(subs.make(SAID, 6), SAID, swear.Finder()); assert [(x['text'], x['start'], x['end'], x['bleep']) for x in m] == [('fucking', .94, 1.56, False), ('shit', 3.34, 3.96, False)]
    a = subs.marks([[.5, 2.0, 'This is *really* great.']], SAID, swear.Finder())[0]; assert (a['text'], a['start'], a['end'], a['bleep']) == ('really', .94, 1.56, True)       # typed over a misheard word
def test_words_without_speech_times_share_the_line(): assert subs.marks([[0, 4, 'aaaa shit']], [], swear.Finder(), 0)[0]['start'] == pytest.approx(2)
def test_ranges_that_touch_become_one(): assert subs.ranges([dict(start=1, end=2, bleep=True), dict(start=5, end=6, bleep=False)], [[1.9, 3]]) == [[1, 3]]

def test_the_copy_has_the_bleep_and_only_there(f, settings, talk):
    before = f.path.read_bytes(); f.s['lines'][0][2] = 'This is *fucking* great.'; f.make(settings, False, True); r = f.s['made']; p = Path(r['folder']) / r['file']; x = sound(p)
    assert pitch(x, 1.0, 1.5)[0] == pytest.approx(1000, abs=5) and pitch(x, .2, .85)[0] == pytest.approx(440, abs=5) and pitch(x, 1.65, 3)[0] == pytest.approx(440, abs=5) and pitch(x, 3.4, 3.9)[0] == pytest.approx(440, abs=5)
    m = media.probe(p); assert m.tracks == 1 and r['dropped'] == 1 and r['bleeps'] == 1 and abs(m.seconds - 6) < .1 and f.path.read_bytes() == before
    h = lambda q: media.run(['ffmpeg', '-v', 'error', '-i', q, '-map', '0:v:0', '-c', 'copy', '-f', 'md5', '-']); assert h(p) == h(f.path)                 # the picture is the same, bit for bit
    t = (Path(r['folder']) / r['srt']).read_text(encoding='utf-8-sig'); assert 'f******' in t and 'shit' in t and sorted(q.name for q in Path(r['folder']).iterdir()) == ['My talk é clean.mp4', 'My talk é clean.srt']
    f.make(settings, False, True); assert f.s['made']['folder'].endswith('clean 2')
def test_silence_and_by_hand(f, settings):
    settings.put(dict(sound='silence')); f.lines(f.s['lines'], [[4.5, 5.0]]); f.make(settings, False, True); x = sound(Path(f.s['made']['folder']) / f.s['made']['file']); assert pitch(x, 4.55, 4.95)[1] < .002 and pitch(x, 5.1, 5.6)[1] > .05
@pytest.mark.skipif(not media.can_burn(), reason='this ffmpeg cannot write subtitles into the picture')
def test_subtitles_in_the_picture(f, settings):
    f.make(settings, True, True); p = Path(f.s['made']['folder']) / f.s['made']['file']; g = lambda q, t: np.frombuffer(media.run(['ffmpeg', '-v', 'error', '-ss', t, '-i', q, '-frames:v', 1, '-f', 'rawvideo', '-pix_fmt', 'gray', '-']), np.uint8).reshape(360, 640).astype(int)
    assert np.abs(g(p, 1.2) - g(f.path, 1.2))[270:, 150:490].mean() > np.abs(g(p, 2.5) - g(f.path, 2.5))[270:, 150:490].mean() * 3 and media.probe(p).seconds == pytest.approx(6, abs=.1)
@pytest.mark.parametrize('end,codec', [('.wav', 'pcm_s16le'), ('.mp3', 'libmp3lame'), ('.flac', 'flac'), ('.mkv', 'pcm_s16le')])
def test_other_files(tmp_path, settings, end, codec):
    p = tmp_path / f'x{end}'; subprocess.run(['ffmpeg', '-v', 'error', '-y', *(['-f', 'lavfi', '-i', 'testsrc2=s=320x180:r=25'] if end == '.mkv' else []), '-f', 'lavfi', '-i', 'sine=f=440:r=44100', '-t', '3', '-c:a', codec, str(p)], check=True)
    f = files.add(tmp_path / 'h', p); f.prepare(); assert f.small.exists() and (end in ('.wav', '.mp3', '.flac')) == (not f.s['copy']); f.lines([], [[1, 1.5]]); f.make(settings, False, True); q = Path(f.s['made']['folder']) / f.s['made']['file']; assert media.probe(q).seconds == pytest.approx(3, abs=.1) and pitch(sound(q), 1.05, 1.45)[0] == pytest.approx(1000, abs=5)
def test_ramps_do_not_click(): x = make.cover(np.ones((4800, 2), np.float32), 0, 48000, [[.02, .06]], 'silence'); assert np.abs(np.diff(x[:, 0])).max() < .01 and x[2000, 0] == 0
def test_a_bleep_over_two_pieces_is_the_same_as_in_one():
    w = np.random.default_rng(1).normal(0, .1, (4800, 1)).astype(np.float32); r = [[.03, .07]]; a = make.cover(w.copy(), 0, 48000, r); b = np.concatenate([make.cover(w[:2400].copy(), 0, 48000, r), make.cover(w[2400:].copy(), 2400, 48000, r)]); assert np.array_equal(a, b)

class Fake:
    def transcribe(self, x, **k): return iter([NS(end=1.0, words=[NS(start=.2, end=.5, word=' Hello'), NS(start=.5, end=1.0, word=' shit.')])]), NS(language='en')
def test_long_sound_is_heard_in_pieces(f, monkeypatch):
    monkeypatch.setattr(listen, 'blocks', lambda run, p: iter([(0, np.zeros(16000, np.float32)), (3, np.zeros(16000, np.float32))])); f.listen(model=Fake()); assert [w[0] for w in f.spoken] == [.2, .5, 3.2, 3.5] and f.s['lang'] == 'en' and files.File(f.dir).spoken == f.spoken
def test_pieces_are_cut_in_a_quiet_place(): x = np.ones(16000 * 10, np.float32); x[90000:98000] = 0; assert 90000 < listen.quiet_place(x, 80000, 30000) < 98000
def test_pieces_cover_everything(f): b = list(listen.blocks(files.Runner(), f.path)); assert sum(len(x) for _, x in b) == pytest.approx(6 * 16000, abs=1100)

def test_things_that_go_wrong(f, settings, tmp_path):
    bad = tmp_path / 'x.mp4'; bad.write_bytes(b'no video')
    with pytest.raises(ValueError, match='damaged'): files.add(tmp_path / 'home', bad)
    with pytest.raises(ValueError): f.lines([[float('nan'), 1, 'x']], [])
    with pytest.raises(ValueError, match='end after'): f.lines([], [[2, 1]])
    f.lines([], [])
    with pytest.raises(ValueError, match='nothing to do'): f.make(settings, False, True)
    f.path.unlink()
    with pytest.raises(ValueError, match='not there'): f.make(settings, False, True)
def test_stop_leaves_nothing_behind(f, settings):
    f.lines([], [[1, 2]]); f.run.stop()
    with pytest.raises(media.Stopped): f.make(settings, False, True)
    assert [p.name for p in f.path.parent.iterdir()] == [f.path.name]
def test_without_the_window(talk, tmp_path):
    import clean
    p = tmp_path / 'a.mp4'; p.write_bytes(talk.read_bytes()); (tmp_path / 'a.srt').write_text('1\n00:00:01,000 --> 00:00:03,000\noh shit no\n', encoding='utf-8'); r = clean.clean(p, tmp_path / 'h', tmp_path / 'a.srt', settings=dict(more='no')); assert [w['text'] for w in r['words']] == ['shit', 'no'] and r['bleeps'] == 1 and (Path(r['folder']) / r['file']).exists()
