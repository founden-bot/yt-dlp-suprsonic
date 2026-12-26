"""Hermes Agent (https://github.com/NousResearch/hermes-agent) and a YouTube link, on a machine YouTube refuses.

First its own bundled skill, youtube-content, whose script reads the captions with youtube-transcript-api. Then the plugin
suprsonic-video for Hermes: the same question to the server its mcp.json names, with the header it sends.
"""
import functools
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request

SKILL = 'https://raw.githubusercontent.com/NousResearch/hermes-agent/main/skills/media/youtube-content/scripts/fetch_transcript.py'
PLUGIN = 'https://raw.githubusercontent.com/founden-bot/suprsonic-video-mcp/main/hermes-plugin/mcp.json'
VIDEOS = sys.argv[1:] or ['jNQXAC9IVRw', 'aqz-KE-bpKQ', 'aircAruvnKk', 'dQw4w9WgXcQ']


@functools.cache
def read(url):
    """A public file, once. GitHub answers a cloud machine with 503 now and then."""
    for wait in (5, 15, 30, None):
        try:
            return urllib.request.urlopen(url, timeout=60).read().decode()
        except urllib.error.HTTPError as error:
            if error.code < 500 or wait is None:
                raise
            time.sleep(wait)


def alone(video):
    done = subprocess.run([sys.executable, 'fetch_transcript.py', video, '--text-only'], capture_output=True, text=True, timeout=120)
    if done.returncode == 0:
        return f'{len(done.stdout.split())} words'
    said = json.loads(done.stdout)['error'] if done.stdout.startswith('{') else done.stderr
    return 'nothing: ' + ' '.join(said.split())[:230]


def helped(video):
    server = json.loads(read(PLUGIN))['mcpServers']['suprsonic']
    headers = {name: value.replace('${SUPRSONIC_API_KEY}', os.environ['SUPRSONIC_API_KEY']) for name, value in server['headers'].items()}
    ask = {'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call', 'params': {'name': 'video-info', 'arguments': {
        'url': f'https://www.youtube.com/watch?v={video}', 'captions': 'original'}}}
    request = urllib.request.Request(server['url'], json.dumps(ask).encode(), {
        **headers, 'Content-Type': 'application/json', 'Accept': 'application/json, text/event-stream'})
    try:
        answer = urllib.request.urlopen(request, timeout=150).read().decode()
    except urllib.error.HTTPError as error:
        return f'nothing: HTTP {error.code} {error.read().decode()[:200]}'
    told = json.loads(answer[answer.index('{'):].split('\n\n')[0])['result']
    text = ' '.join(part.get('text', '') for part in told['content'])
    captions = (told.get('structuredContent') or json.loads(text[text.index('{'):text.rindex('}') + 1]))
    captions = captions.get('data', captions).get('captions') or {}
    said = captions.get('transcript') or captions.get('text') or ' '.join(line.get('text') or '' for line in captions.get('lines') or [])
    return f'{len(said.split())} words' if said else f'nothing: {list(captions) or " ".join(text.split())[-300:]}'


if __name__ == '__main__':
    with open('fetch_transcript.py', 'w') as script:
        script.write(read(SKILL))
    for video in VIDEOS:
        print(f'{video} | alone: {alone(video)}\n{video} | plugin: {helped(video)}', flush=True)
