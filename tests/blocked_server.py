"""The same public videos asked for on this machine twice: yt-dlp alone, then with the plugin. Run by hand, on a cloud
server (.github/workflows/blocked-server.yml); it uses the credits of SUPRSONIC_API_KEY."""

import os
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

VIDEOS = [
    'https://www.youtube.com/watch?v=jNQXAC9IVRw',
    'https://www.youtube.com/watch?v=aqz-KE-bpKQ',
    'https://www.youtube.com/watch?v=dQw4w9WgXcQ',
    'https://www.youtube.com/shorts/k5Z7sFwFF7Q',
    'https://www.tiktok.com/@scout2015/video/6718335390845095173',
    'https://www.instagram.com/reel/Dgp13DsOpLr/',
]


def fetch(url, folder, *extra):
    began = time.monotonic()
    done = subprocess.run(
        [sys.executable, '-m', 'yt_dlp', '--no-progress', '--no-warnings', '-S', 'res:720', '-o', f'{folder}/%(id)s.%(ext)s',
         *(['--ffmpeg-location', ffmpeg] if (ffmpeg := os.environ.get('FFMPEG')) else []), *extra, url], capture_output=True, text=True, timeout=600)
    files = [f for f in Path(folder).iterdir() if f.is_file()]
    if done.returncode or not files:
        said = [line for line in done.stderr.splitlines() if line.startswith('ERROR')] or ['no file']
        return f'refused: {said[-1].partition("] ")[2][:110]}'
    through = ' through Suprsonic' if 'Fetching it through Suprsonic' in done.stdout else ''
    return f'{files[0].stat().st_size / 1e6:.1f} MB{through} in {time.monotonic() - began:.0f} s'


def compare(video):
    with tempfile.TemporaryDirectory() as alone, tempfile.TemporaryDirectory() as helped:
        return video, fetch(video, alone, '--extractor-args', 'suprsonic:mode=never'), fetch(video, helped)


if not os.environ.get('SUPRSONIC_API_KEY'):
    print('No SUPRSONIC_API_KEY: the second column shows what the plugin says without one.\n')
with ThreadPoolExecutor(len(VIDEOS)) as pool:
    rows = list(pool.map(compare, VIDEOS))
for row in rows:
    print('\n   '.join(row))
table = '| Video | yt-dlp alone | With the plugin |\n|---|---|---|\n' + '\n'.join(f'| {" | ".join(row)} |' for row in rows)
if summary := os.environ.get('GITHUB_STEP_SUMMARY'):
    Path(summary).write_text(table)
