"""openbot.py <video> <folder>: the yt-dlp calls of OpenBot's read_video (src/main/video-reader.ts, 26 December 2026), made in
its own image: the details, the captions they list, and the video, with the release of yt-dlp that OpenBot downloads."""
import json
import subprocess
import sys
import time

RELEASE = 'https://github.com/yt-dlp/yt-dlp/releases/download/2026.12.12/yt-dlp_linux'
BASE = ['/tmp/yt-dlp', '--ignore-config', '--no-warnings', '--no-playlist']


def inside(*args, **options):
    done = subprocess.run(['docker', 'exec', '-i', 'app', *args], capture_output=True, text=True, check=False, **options)
    if done.returncode:
        sys.exit(done.stderr)
    return done.stdout


began = time.monotonic()
inside('sh', '-c', f'mkdir -p /tmp/out && curl -fsSL -o /tmp/yt-dlp {RELEASE} && chmod +x /tmp/yt-dlp')
details = inside(*BASE, '--dump-single-json', '--', sys.argv[1])
inside('sh', '-c', 'cat > /tmp/info.json', input=details)
info = json.loads(details)
# OpenBot takes the captions in the video's own language: those a person wrote, or else the ones named "...-orig".
written, heard = ([key for key in info.get(kind) or {} if key != 'live_chat'] for kind in ('subtitles', 'automatic_captions'))
print('DETAILS', info['title'], '|', info.get('duration'), 'seconds | captions:', *written, *(key for key in heard if key.endswith('-orig')))
own = [key for key in written if info.get('language') and key.split('-')[0] == info['language'].split('-')[0]]
original = [key for key in heard if key.endswith('-orig')]
if own or original:
    inside(*BASE, '--load-info-json', '/tmp/info.json', '--skip-download', '--write-subs' if own else '--write-auto-subs',
           '--sub-langs', (own or original)[0].replace('-', r'\-'), '--sub-format', 'vtt', '--output', '/tmp/out/captions.%(ext)s')
    print('CAPTIONS', inside('sh', '-c', 'cat /tmp/out/captions.*').partition('-->')[2][:160].replace('\n', ' '))
inside(*BASE, '--load-info-json', '/tmp/info.json', '--output', '/tmp/out/media.%(format_id)s.%(ext)s', '--no-progress', '--no-part',
       '--no-mtime', '--max-filesize', '500M')
print('VIDEO', inside('sh', '-c', 'ls -la /tmp/out/media.*'), f'after {time.monotonic() - began:.0f} s')
subprocess.run(['docker', 'cp', '-q', 'app:/tmp/out/.', sys.argv[2]], check=True)
