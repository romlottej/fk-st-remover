"""every button, clicked in a real browser"""
import sys, time, urllib.error, urllib.request
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).parents[1]))
import app, listen, media
from test_program import SAID, Fake, talk  # noqa: F401
play = pytest.importorskip('playwright.sync_api')

@pytest.fixture
def home(talk, tmp_path): d = tmp_path / 'in'; d.mkdir(); q = d / 'My talk.mp4'; q.write_bytes(talk.read_bytes()); k, url = app.serve(tmp_path / 'home'); return k, url, q
@pytest.fixture
def page(home):
    with play.sync_playwright() as p:
        b = p.chromium.launch(); g = b.new_page(viewport=dict(width=1400, height=900)); g.bad = []; g.on('pageerror', lambda e: g.bad.append(str(e))); g.goto(home[1]); yield g; assert g.bad == []; b.close()
def until(f, s=10):
    t = time.time()
    while not f():
        assert time.time() - t < s, 'did not happen'; time.sleep(.05)
def press(page, name, n=0, **k): page.get_by_role('button', name=name, exact=k.pop('exact', True)).nth(n).click(**k)
@pytest.fixture
def desk(page, home, monkeypatch):
    """the file is added and the words are written by a stand-in for the speech model"""
    monkeypatch.setattr(listen, 'installed', lambda: True); monkeypatch.setattr(listen, 'here', lambda n: True); monkeypatch.setattr(listen, 'write_down', lambda *a: (SAID, 'en')); page.reload()
    page.get_by_label('Path of a file or a folder').fill(str(home[2])); press(page, 'Add it'); page.locator('.desk').wait_for(timeout=40000); press(page, 'Write the subtitles'); page.get_by_text('2 words, 0 bleeped').wait_for(); return next(iter(home[0].all.values()))

def test_start_page(page, home):
    page.get_by_text('Nothing here yet').wait_for(); press(page, 'Add it'); page.get_by_text('Paste the path first').wait_for(); page.get_by_label('Path of').fill('/nowhere/x.mp4'); press(page, 'Add it'); page.get_by_text('was not found').wait_for()
    page.get_by_label('Also swear words').fill('great'); page.get_by_label('Silence').check(); page.get_by_label('How much it covers').select_option('0.2'); until(lambda: home[0].settings.d['pad'] == .2 and home[0].settings.d['sound'] == 'silence' and home[0].settings.find('great')); assert app.serve(home[0].root)[0].settings.d == home[0].settings.d
    page.get_by_label('Path of').fill(str(home[2].parent)); press(page, 'Add it'); page.locator('.desk').wait_for(timeout=40000); page.get_by_role('link', name='Remover').click(); press(page, 'Remove My talk from the list'); press(page, 'Keep it'); press(page, 'Remove My talk from the list'); press(page, 'Remove it'); page.get_by_text('Nothing here yet').wait_for(); assert home[2].exists() and not home[0].all
def test_words_and_bleeps(page, desk):
    L = lambda: desk.s['lines']; press(page, 'Bleep fucking, 0:00'); until(lambda: L()[0][2] == 'This is *fucking* great.'); page.get_by_text('2 words, 1 bleeped').wait_for(); press(page, 'Bleep all'); until(lambda: L()[1][2] == 'No *shit*!'); page.get_by_text('2 words, 2 bleeped').wait_for(); press(page, 'Take the bleep off shit, 0:03'); until(lambda: L()[1][2] == 'No shit!'); press(page, 'Undo'); until(lambda: L()[1][2] == 'No *shit*!')
    t = page.get_by_label('Line 1', exact=True); t.evaluate('e => { e.focus(); e.setSelectionRange(20, 20); }'); press(page, 'Bleep the word'); until(lambda: L()[0][2] == 'This is *fucking* *great*.')
    press(page, 'Bleep here'); until(lambda: len(desk.s['hand']) == 1); page.get_by_label('Start of bleep 1').fill('0:02.2'); page.get_by_label('Start of bleep 1').press('Tab'); until(lambda: desk.s['hand'] == [[2.2, 2.7]]); page.get_by_label('End of bleep 1').fill('0:02.4'); page.get_by_label('End of bleep 1').press('Tab'); until(lambda: desk.s['hand'] == [[2.2, 2.4]])
    press(page, 'Listen'); page.wait_for_function('E.tone === true'); page.wait_for_function('document.querySelector("#v").currentTime > 2.45 && !E.tone'); press(page, 'Delete', 0); until(lambda: desk.s['hand'] == [])
def test_lines(page, desk):
    L = lambda: desk.s['lines']; page.get_by_label('Line 2', exact=True).fill('No ship!'); until(lambda: L()[1][2] == 'No ship!'); page.get_by_text('1 word, 0 bleeped').wait_for(); page.get_by_label('Start of line 2').fill('0:02.5'); page.get_by_label('Start of line 2').press('Tab'); until(lambda: L()[1][0] == 2.5)
    page.get_by_label('Start of line 2').fill('soon'); page.get_by_label('Start of line 2').press('Tab'); page.get_by_text('Write the time like').wait_for(); assert L()[1][0] == 2.5
    press(page, 'Join with next'); until(lambda: len(L()) == 1 and L()[0][2] == 'This is fucking great. No ship!'); press(page, 'Split'); until(lambda: len(L()) == 2); page.get_by_label('Find').fill('ship'); page.get_by_label('Replace with').fill('way'); press(page, 'Replace all'); until(lambda: 'way' in L()[1][2])
    press(page, 'Delete', 1); until(lambda: len(L()) == 1); page.locator('#strip').focus(); page.keyboard.press('End'); page.keyboard.press('ArrowLeft'); page.wait_for_function('Math.abs(document.querySelector("#v").currentTime - 5) < .1'); press(page, 'New line here'); page.keyboard.type('The end'); until(lambda: L()[-1][2] == 'The end' and L()[-1][0] == pytest.approx(5, abs=.1))
def test_srt_file(page, desk, tmp_path):
    p = tmp_path / 'a.srt'; p.write_bytes('1\r\n00:00:01,000 --> 00:00:02,000\r\nŐrült szar\r\n'.encode('cp1250')); page.locator('#srt').set_input_files(p); until(lambda: desk.s['lines'] == [[1, 2, 'Őrült szar']]); page.get_by_text('1 line loaded').wait_for()      # the old Hungarian letters
    p.write_text('hello'); page.locator('#srt').set_input_files(p); page.get_by_text('no subtitles in this file').wait_for(); press(page, 'Write them again'); press(page, 'Write them again', 1); until(lambda: len(desk.s['lines']) == 2); assert desk.s['lang'] == 'en'
def test_the_clean_copy(page, desk, home):
    press(page, 'Bleep all'); page.get_by_label('Write f***').uncheck(); press(page, 'Make the clean copy'); page.get_by_role('button', name='Open the folder').wait_for(timeout=40000); r = desk.s['made']; d = Path(r['folder']); assert r['bleeps'] == 2 and media.probe(d / r['file']).tracks == 1 and 'fucking' in (d / r['srt']).read_text(encoding='utf-8-sig')
def test_the_file_is_gone(page, desk, home):
    page.evaluate("const v = document.querySelector('video'); v.removeAttribute('src'); v.load()")
    def gone():
        try: home[2].unlink(); return True
        except PermissionError: return False                                                      # Windows keeps a playing file
    until(gone); page.get_by_label('Line 1', exact=True).fill('Still here'); until(lambda: desk.s['lines'][0][2] == 'Still here'); press(page, 'Make the clean copy'); page.get_by_text('is not there any more').first.wait_for()
def test_only_with_the_key(home):
    u = home[1].split('?')[0]
    for a, h in ((u, {}), (u + 'api/files', {}), (home[1], {'Host': 'evil.example'})):
        with pytest.raises(urllib.error.HTTPError) as e: urllib.request.urlopen(urllib.request.Request(a, headers=h))
        assert e.value.code == 403
def test_after_a_restart(page, desk, home): press(page, 'Bleep all'); until(lambda: '*shit*' in (desk.dir / 'file.json').read_text(encoding='utf-8')); k, _ = app.serve(home[0].root); f = next(iter(k.all.values())); assert f.s['lines'] == desk.s['lines'] and f.spoken == SAID
