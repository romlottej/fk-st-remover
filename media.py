"""Facts about a media file, and the one place that starts ffmpeg."""
import json, os, shutil, subprocess
from dataclasses import dataclass
from pathlib import Path

FLAGS = {'creationflags': 0x08000000} if os.name == 'nt' else {}     # no black console window on Windows
VIDEO = {'.mp4', '.mov', '.m4v', '.mkv', '.avi', '.mts', '.m2ts', '.mxf', '.webm', '.mpg', '.mpeg', '.wmv'}
SOUND = {'.wav', '.mp3', '.m4a', '.aac', '.flac', '.ogg', '.opus', '.aif', '.aiff', '.wma'}

class Unreadable(ValueError): pass
class Stopped(Exception): pass

@dataclass
class Media:
    seconds: float
    width: int                  # 0 for a sound file
    height: int
    channels: int
    rate: int                   # samples in a second
    tracks: int                 # sound tracks in the file
    video: str                  # codec names
    audio: str
    plain: bool                 # a browser can play it as it is

def tool(name):
    found = shutil.which(name)
    if not found: raise FileNotFoundError(f'{name} is missing. Install ffmpeg first, see README.md.')
    return found

def run(args, **k):
    r = subprocess.run([tool(args[0]), *map(str, args[1:])], capture_output=True, stdin=subprocess.DEVNULL, **FLAGS, **k)
    if r.returncode: raise ValueError(r.stderr.decode('utf-8', 'replace').strip()[-400:] or f'{args[0]} failed')
    return r.stdout

def probe(path):
    path = Path(path)
    if not path.is_file(): raise Unreadable(f'{path.name}: the file is not there')
    try: d = json.loads(run(['ffprobe', '-v', 'error', '-show_streams', '-show_format', '-of', 'json', path], timeout=120))
    except ValueError: raise Unreadable(f'{path.name}: it is damaged, or not a video or sound file')
    streams = d.get('streams', []); sounds = [s for s in streams if s['codec_type'] == 'audio']
    v = next((s for s in streams if s['codec_type'] == 'video' and not s.get('disposition', {}).get('attached_pic')), None)
    if not sounds: raise Unreadable(f'{path.name}: there is no sound in it')
    a = sounds[0]; seconds = float(d['format'].get('duration') or a.get('duration') or 0)
    if seconds <= 0: raise Unreadable(f'{path.name}: its length cannot be read')
    w, h = (v['width'], v['height']) if v else (0, 0)
    turn = next((x['rotation'] for x in (v or {}).get('side_data_list', []) if 'rotation' in x), 0)
    if abs(int(turn)) % 180 == 90: w, h = h, w
    easy_sound = a['codec_name'] in ('aac', 'mp3') or path.suffix.lower() in ('.wav', '.flac') and a['codec_name'] in ('pcm_s16le', 'flac')
    easy = easy_sound and (not v or v['codec_name'] == 'h264' and v.get('pix_fmt') in ('yuv420p', 'yuvj420p') and path.suffix.lower() in ('.mp4', '.mov', '.m4v') and h <= 1080)
    return Media(seconds, w, h, int(a['channels']), int(a['sample_rate']), len(sounds), v['codec_name'] if v else '', a['codec_name'], bool(easy))

def can_burn(): return b' subtitles ' in run(['ffmpeg', '-hide_banner', '-filters'])
