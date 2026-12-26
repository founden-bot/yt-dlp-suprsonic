"""The yt-dlp calls of OpenBot's read_video (src/main/video-reader.ts, 26 December 2026): the details, the captions they list,
and the video, from the release of yt-dlp that OpenBot downloads."""
import json
import pathlib
import subprocess
import sys
import urllib.request

RELEASE = 'https://github.com/yt-dlp/yt-dlp/releases/download/2026.12.12/yt-dlp_linux'
PROGRAM, OUT = pathlib.Path('/tmp/yt-dlp'), pathlib.Path('/out')
urllib.request.urlretrieve(RELEASE, PROGRAM)
PROGRAM.chmod(0o755)


def run(*args):
    done = subprocess.run([PROGRAM, '--ignore-config', '--no-warnings', '--no-playlist', *args], capture_output=True, text=True, check=False)
    if done.returncode:
        sys.exit(done.stderr)
    return done.stdout


details = run('--dump-single-json', '--', sys.argv[1])
info, saved = json.loads(details), pathlib.Path('/tmp/info.json')
saved.write_text(details)
print('DETAILS', info['title'], info.get('duration'), 'seconds, captions in', *(info.get('subtitles') or {}), '; from YouTube itself',
      len(info.get('automatic_captions') or {}))
language = next((key for key in info.get('subtitles') or {} if key.split('-')[0] == (info.get('language') or 'en')), None)
if language:
    run('--load-info-json', str(saved), '--skip-download', '--write-subs', '--sub-langs', language, '--sub-format', 'vtt',
        '--output', str(OUT / 'captions.%(ext)s'))
    print('CAPTIONS', len(next(OUT.glob('captions.*')).read_text().split()), 'words')
run('--load-info-json', str(saved), '--output', str(OUT / 'media.%(format_id)s.%(ext)s'), '--no-progress', '--no-part', '--no-mtime',
    '--max-filesize', '500M')
for file in OUT.glob('media.*'):
    print('VIDEO', file.name, f'{file.stat().st_size / 1024 ** 2:.1f} MB')
