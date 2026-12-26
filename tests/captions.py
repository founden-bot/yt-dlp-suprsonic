"""The captions of the same public videos asked for on this machine without the plugin and with it, by yt-dlp itself and by
a program that runs yt-dlp for a transcript (Fabric, when it is installed). Run by hand, on a cloud server
(.github/workflows/captions.yml); each transcript through Suprsonic is one credit of SUPRSONIC_API_KEY."""

import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

VIDEOS = ['jNQXAC9IVRw', 'aircAruvnKk', 'UF8uR6Z6KLc', 'iG9CE55wbtY', 'dQw4w9WgXcQ']
OFF = ('--extractor-args', 'suprsonic:mode=never')


def words(text):
    return len(re.sub(r'<[^>]+>|WEBVTT|[\d:.]+ --> [^\n]+', ' ', text).split())


def why(output):
    said = [line for line in output.splitlines() if re.match(r'ERROR|WARNING: \[youtube|Error', line) or 'not a bot' in line]
    return f'nothing: {re.sub(r"^.*?: ", "", said[-1])[:100]}' if said else 'nothing'


def by_yt_dlp(video, *extra):
    with tempfile.TemporaryDirectory() as folder:
        began = time.monotonic()
        done = subprocess.run(
            [sys.executable, '-m', 'yt_dlp', '--write-auto-subs', '--write-subs', '--skip-download', '--sub-langs', 'en', '-o',
             f'{folder}/%(id)s.%(ext)s', *extra, f'https://www.youtube.com/watch?v={video}'],
            capture_output=True, text=True, timeout=240)
        files = list(Path(folder).glob('*.vtt'))
        if not files:
            return why(done.stderr)
        through = ' through Suprsonic' if 'through Suprsonic' in done.stdout else ''
        return f'{words(files[0].read_text())} words{through} in {time.monotonic() - began:.0f} s'


def by_fabric(video, *extra):
    began = time.monotonic()
    done = subprocess.run(
        ['fabric', '-y', f'https://www.youtube.com/watch?v={video}', '--transcript', *(['--yt-dlp-args', ' '.join(extra)] if extra else [])],
        capture_output=True, text=True, timeout=240)
    if done.returncode or not done.stdout.strip():
        return why(done.stderr + done.stdout)
    return f'{words(done.stdout)} words in {time.monotonic() - began:.0f} s'


rows = [('yt-dlp', video, by_yt_dlp(video, *OFF), by_yt_dlp(video)) for video in VIDEOS]
if shutil.which('fabric'):
    rows += [('Fabric', video, by_fabric(video, *OFF), by_fabric(video)) for video in VIDEOS[:2]]
table = '| Program | YouTube video | Without the plugin | With it |\n|---|---|---|---|\n' + '\n'.join(
    f'| {program} | `{video}` | {alone} | {helped} |' for program, video, alone, helped in rows)
print(table)
if summary := os.environ.get('GITHUB_STEP_SUMMARY'):
    Path(summary).write_text(table)
sys.exit(any(helped.startswith('nothing') for *_, helped in rows))
