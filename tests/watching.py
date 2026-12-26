"""Can an AI agent watch these videos from this machine? claude-video (https://github.com/bradautomates/claude-video) is the
skill that gives Claude Code and other agents a video as pictures and words. It runs yt-dlp. Here its own script runs as it
is, once without the plugin and once with it. Run by hand, on a cloud server (.github/workflows/watching.yml): a video through
Suprsonic is 3 credits of SUPRSONIC_API_KEY and its captions 1."""

import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

WATCH = Path(sys.argv[1]).resolve()
VIDEOS = ['jNQXAC9IVRw', 'aqz-KE-bpKQ', 'aircAruvnKk', 'dQw4w9WgXcQ']


def watched(video, plugin):
    """The report the agent reads, as (pictures, words, what the program said when it got neither)."""
    with tempfile.TemporaryDirectory() as home:
        settings = Path(home, 'yt-dlp', 'config')
        settings.parent.mkdir()
        settings.write_text('' if plugin else '--extractor-args "suprsonic:mode=never"')
        began = time.monotonic()
        done = subprocess.run(
            [sys.executable, WATCH, f'https://www.youtube.com/watch?v={video}', '--engine', 'local', '--no-whisper',
             '--max-frames', '20', '--out-dir', home],
            capture_output=True, text=True, timeout=400, check=False, env={**os.environ, 'XDG_CONFIG_HOME': home})
        report = done.stdout
        pictures = sum(Path(path).is_file() and Path(path).stat().st_size > 0 for path in set(re.findall(r'`([^`]+\.jpg)`', report)))
        said = report.partition('## Transcript')[2].partition('\n## ')[0]
        words = sum(len(line.split()) - 1 for line in said.splitlines() if re.match(r'\W*\d+:\d\d', line))
        refusal = next((line for line in (done.stderr + report).splitlines() if 'ERROR' in line), '')
        return pictures, words, re.sub(r'^.*?ERROR:\s*(\[[^]]*]\s*)?\S+:\s*', '', refusal)[:70], time.monotonic() - began


def told(pictures, words, refusal, seconds):
    if not pictures and not words:
        return f'nothing: {refusal}'
    return f'{pictures} pictures, {words:,} words in {seconds:.0f} s'


rows = [(video, watched(video, False), watched(video, True)) for video in VIDEOS]
table = '| YouTube video | claude-video alone | With the plugin |\n|---|---|---|\n' + '\n'.join(
    f'| `{video}` | {told(*alone)} | {told(*helped)} |' for video, alone, helped in rows)
print(table)
if summary := os.environ.get('GITHUB_STEP_SUMMARY'):
    Path(summary).write_text(table)
sys.exit(any(not helped[0] for *_, helped in rows))
