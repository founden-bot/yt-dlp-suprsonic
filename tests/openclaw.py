"""OpenClaw and a video link, on a cloud machine that YouTube refuses.

First what OpenClaw has for this: its bundled skill `summarize`, run with the command its SKILL.md gives. Then Suprsonic's
video server, added with OpenClaw's own command and probed by OpenClaw, and asked for the words of the same videos.
"""

import json
import os
import subprocess
import sys
import urllib.request

VIDEOS = ["jNQXAC9IVRw", "aqz-KE-bpKQ", "aircAruvnKk", "dQw4w9WgXcQ"]
SERVER = "https://suprsonic.ai/v1/mcp/video"
KEY = os.environ.pop("SUPRSONIC_API_KEY")
TITLE_AND_PAGE = 60  # below this it is the page around a video, not what is said in it


def run(*command):
    done = subprocess.run(command, capture_output=True, text=True, timeout=170)
    return done.returncode, done.stdout.strip(), (done.stdout + "\n" + done.stderr).strip().replace(KEY, "[key]")


def words_of(video):
    ask = {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
           "params": {"name": "video-info", "arguments": {"url": f"https://www.youtube.com/watch?v={video}", "captions": "original"}}}
    request = urllib.request.Request(SERVER, json.dumps(ask).encode(), {
        "Content-Type": "application/json", "Accept": "application/json, text/event-stream", "Authorization": f"Bearer {KEY}"})
    with urllib.request.urlopen(request, timeout=120) as answer:
        text = json.load(answer)["result"]["content"][0]["text"]
    data, _ = json.JSONDecoder().raw_decode(text[text.find("{"):])
    return len(((data.get("captions") or {}).get("transcript") or "").split())


print("OpenClaw", run("openclaw", "--version")[1], "| summarize", run("summarize", "--version")[1], flush=True)
for video in VIDEOS:
    code, out, everything = run("summarize", f"https://youtu.be/{video}", "--youtube", "auto", "--extract")
    print(f"{video} | OpenClaw's own skill: exit {code}, {len(out.split())} words | {' '.join(everything.split())[:260]}", flush=True)

# As on a server: the key in OpenClaw's own .env, the config only names it, and nothing is asked of a running Gateway.
home = os.path.expanduser("~/.openclaw")
os.makedirs(home, exist_ok=True)
with open(f"{home}/.env", "a") as env:
    env.write(f"SUPRSONIC_API_KEY={KEY}\n")
code, _, said = run("openclaw", "mcp", "add", "suprsonic", "--url", SERVER, "--transport", "streamable-http",
                    "--timeout", "180", "--no-probe", "--header", "Authorization=Bearer ${SUPRSONIC_API_KEY}")
print(f"openclaw mcp add: exit {code} | {' '.join(said.split())[:300]}", flush=True)
config = open(f"{home}/openclaw.json").read()
print("the key is in the config:", KEY in config, flush=True)
code, out, said = run("openclaw", "mcp", "probe", "suprsonic", "--json")
names = [name for name in ("video-info", "video-watch", "video-download", "transcribe", "subtitle", "ad-breakdown") if name in said]
print(f"openclaw mcp probe: exit {code}, sees {len(names)} of 6 tools {names} | {' '.join(said.split())[:200]}", flush=True)
got = {video: words_of(video) for video in VIDEOS}
for video, count in got.items():
    print(f"{video} | through the server: {count} words", flush=True)
sys.exit(0 if len(names) == 6 and all(got.values()) else 1)
