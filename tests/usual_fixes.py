"""What the usual fixes for "Sign in to confirm you're not a bot" do on this machine: eight public YouTube videos, asked
for with each fix. Run by hand on cloud servers (.github/workflows/usual-fixes.yml). yt-dlp's --test stops every download
after its first 10 KB, which is enough to see whether YouTube hands the video over; one stream is asked for, since two such
beginnings cannot be merged."""

import json
import os
import random
import subprocess
import sys
import tempfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

VIDEOS = [
    'jNQXAC9IVRw', 'aqz-KE-bpKQ', 'dQw4w9WgXcQ', 'k5Z7sFwFF7Q', 'UF8uR6Z6KLc', 'arj7oStGLkU', 'YE7VzlLtp-4', 'LXb3EKWsInQ',
]


def client(name):
    return ['--extractor-args', f'youtube:player_client={name}']


NO_TOKENS = ['--extractor-args', 'youtube:fetch_pot=never']
FIXES = {
    'client: tv': client('tv') + NO_TOKENS,
    'client: mweb': client('mweb') + NO_TOKENS,
    'client: web_embedded': client('web_embedded') + NO_TOKENS,
    'client: web_safari': client('web_safari') + NO_TOKENS,
    'client: android_vr': client('android_vr') + NO_TOKENS,
    'client: ios': client('ios') + NO_TOKENS,
    'looks like Chrome (--impersonate chrome)': ['--impersonate', 'chrome', *NO_TOKENS],
    'PO tokens (bgutil provider)': [],
    'PO tokens (bgutil provider), client: mweb': client('mweb'),
}


def ask(video, extra):
    with tempfile.TemporaryDirectory() as folder:
        try:
            done = subprocess.run(
                [sys.executable, '-m', 'yt_dlp', '--test', '--no-progress', '--no-warnings', '-f', 'bv*/b', '-S', 'res:360',
                 *(['--ffmpeg-location', os.environ['FFMPEG']] if os.environ.get('FFMPEG') else []),
                 '-o', f'{folder}/%(id)s.%(ext)s', *extra, '--', f'https://www.youtube.com/watch?v={video}'],
                capture_output=True, text=True, timeout=120)
        except subprocess.TimeoutExpired:
            return 'no answer in 2 minutes'
        if not done.returncode and any(f.stat().st_size for f in Path(folder).iterdir()):
            return 'arrived'
    said = ' '.join(line for line in done.stderr.splitlines() if line.startswith('ERROR'))
    if 'suprsonic:mode=never' not in extra:
        print(f'The plugin did not deliver {video}:', done.stdout[-1500:], done.stderr[-1500:])
    for known in ('not a bot', 'rate-limited by YouTube', 'HTTP Error 403', 'Requested format is not available'):
        if known in said:
            return known
    return said[:200] or 'no file'


def run(name, extra):
    with ThreadPoolExecutor(4) as pool:
        answers = dict(zip(VIDEOS, pool.map(lambda video: ask(video, extra), VIDEOS)))
    print(f'{sum(a == "arrived" for a in answers.values())} of {len(VIDEOS)}  {name}  {json.dumps(answers)}', flush=True)
    return name, Counter(answers.values())


alone = ['--extractor-args', 'suprsonic:mode=never']
order = list(FIXES)
random.shuffle(order)
rows = [run('yt-dlp alone, first', alone + NO_TOKENS)]
rows += [run(name, alone + FIXES[name]) for name in order]
rows += [run('yt-dlp alone, again at the end', alone + NO_TOKENS)]
if os.environ.get('SUPRSONIC_API_KEY'):
    rows += [run('yt-dlp-suprsonic', NO_TOKENS)]
if summary := os.environ.get('GITHUB_STEP_SUMMARY'):
    Path(summary).write_text(f'| What was tried | Arrived, of {len(VIDEOS)} | Otherwise |\n|---|---|---|\n' + '\n'.join(
        f'| {name} | {said.pop("arrived", 0)} | {", ".join(f"{n}x {what}" for what, n in said.items())} |' for name, said in rows))
