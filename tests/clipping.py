"""Do the open source programs that cut and dub videos get a YouTube video on this machine? Each one's own code runs as its
author ships it: first the details it asks for (some refuse a video whose length they cannot read), then its download. Once
without the plugin and once with it. The AI libraries they load beside their downloader are stood in for, since nothing here
cuts or transcribes. Run by hand, on a cloud server (.github/workflows/clipping.yml): a video through Suprsonic is 3 credits
of SUPRSONIC_API_KEY."""

import importlib.abc
import importlib.machinery
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import MagicMock

HERE = Path(__file__).resolve()
PROGRAMS = {
    'OpenShorts': 'mutonby/openshorts',
    'SupoClip': 'FujiwaraChoki/supoclip',
    'AI-Youtube-Shorts-Generator': 'Anil-matcha/AI-Youtube-Shorts-Generator',
    'VideoLingo': 'Huanshere/VideoLingo',
}
VIDEOS = ['aqz-KE-bpKQ', 'jNQXAC9IVRw']


class Missing(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    """A library the program loads and this machine does not have: it can be imported, and does nothing."""

    def __init__(self, program):
        self.program, self.stood_in = str(program), set()

    def find_spec(self, name, path=None, target=None):
        asks = sys._getframe(1)
        while 'importlib' in asks.f_code.co_filename:
            asks = asks.f_back
        library = name.partition('.')[0]
        if library not in self.stood_in and (not asks.f_code.co_filename.startswith(self.program) or Path(self.program, library).exists()):
            return None  # what an installed library tries and can do without is its own affair
        self.stood_in.add(library)
        return importlib.machinery.ModuleSpec(name, self, is_package=True)

    def create_module(self, spec):
        module = MagicMock(name=spec.name)
        module.__path__, module.__spec__, module.__name__ = [], spec, spec.name
        return module

    def exec_module(self, module):
        pass


def openshorts(url, out):
    from quality_probe import main as details
    sys.argv = ['quality_probe.py', '--url', url]
    print('DETAILS', end=' ')
    details()
    from main import download_youtube_video
    return download_youtube_video(url, str(out))


def supoclip(url, out):
    os.environ['TEMP_DIR'] = str(out)
    from src.youtube_utils import download_youtube_video, get_youtube_video_info
    print('DETAILS', json.dumps({'duration': (get_youtube_video_info(url) or {}).get('duration')}))
    return download_youtube_video(url)


def shorts_generator(url, out):
    from shorts_generator.local.downloader import download_youtube_local
    return download_youtube_local(url, '1080', str(out))


def videolingo(url, out):
    from core._1_ytdlp import download_video_ytdlp
    return download_video_ytdlp(url, str(out), '1080')


RUN = {
    'OpenShorts': (openshorts, '.'), 'SupoClip': (supoclip, 'backend'),
    'AI-Youtube-Shorts-Generator': (shorts_generator, '.'), 'VideoLingo': (videolingo, '.'),
}


def run(program, folder, video, plugin):
    with tempfile.TemporaryDirectory() as out:
        began = time.monotonic()
        env = {**os.environ, 'PYTHONPATH': '', **({} if plugin else {'YTDLP_NO_PLUGINS': '1'})}
        done = subprocess.run(
            [sys.executable, HERE, '--one', program, f'https://www.youtube.com/watch?v={video}', out],
            cwd=Path(folder, program, RUN[program][1]), env=env, capture_output=True, text=True, timeout=600, check=False)
        seconds = time.monotonic() - began
        said = done.stdout + done.stderr
        files = [f for f in Path(out).rglob('*') if f.suffix in ('.mp4', '.mkv', '.webm') and f.stat().st_size > 20000]
        if '-v' in sys.argv or not (files or 'not a bot' in said):
            print(f'--- {program} {video} plugin={plugin}\n{said[-2500:]}', file=sys.stderr)
        read = re.search(r'DETAILS (\{.*?\})', done.stdout)
        details = read and json.loads(read[1])
        length = '' if details is None else f'; length read first: {details.get("duration") or "none"}'
        if not files:
            why = next((line.rpartition(': ')[2] for line in said.splitlines() if 'Sign in to confirm' in line), '')
            return f'nothing: {why.partition(". ")[0] or "see the log"}{length}'
        probe = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=height:format=duration',
                                '-of', 'json', max(files, key=lambda f: f.stat().st_size)], capture_output=True, text=True, check=True)
        found = json.loads(probe.stdout)
        size = max(f.stat().st_size for f in files) / 1024 / 1024
        return (f'{found["streams"][0]["height"]}p, {float(found["format"]["duration"]):.0f} s of video, {size:.1f} MB, '
                f'in {seconds:.0f} s{length}')


if __name__ == '__main__' and sys.argv[1] == '--one':
    sys.path.insert(0, os.getcwd())
    sys.meta_path.append(Missing(os.getcwd()))
    _, _, name, link, folder = sys.argv
    print('FILE', RUN[name][0](link, Path(folder)))
elif __name__ == '__main__' and sys.argv[1]:
    table = '| Program | YouTube video | As it ships | With the plugin |\n|---|---|---|---|\n'
    for program in PROGRAMS:
        for video in VIDEOS:
            row = f'| {program} | `{video}` | {run(program, sys.argv[1], video, False)} | {run(program, sys.argv[1], video, True)} |\n'
            print(row, end='', flush=True)
            table += row
    if summary := os.environ.get('GITHUB_STEP_SUMMARY'):
        Path(summary).write_text(table)
