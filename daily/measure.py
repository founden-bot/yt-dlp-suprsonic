"""Asks for a few videos, one after another, reads each file that arrives, and puts the times into README.md and history.csv:

    python daily/measure.py 2026-12-25

Every row is a real request on a paid key, made from one of GitHub's cloud machines."""

import csv
import json
import re
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE / "examples"))
from download import file_of  # noqa: E402

START, END = "<!-- times -->", "<!-- /times -->"
WATCH = "https://www.youtube.com/watch?v="
ASKED = [
    ("A 19-second video, best quality it has", {"url": WATCH + "jNQXAC9IVRw", "quality": "best"}),
    ("A Short", {"url": "https://www.youtube.com/shorts/k5Z7sFwFF7Q", "quality": "1080"}),
    ("10 minutes, 1080p", {"url": WATCH + "aqz-KE-bpKQ", "quality": "1080"}),
    ("15 seconds from the middle of it", {"url": WATCH + "aqz-KE-bpKQ", "quality": "1080", "start_seconds": 300, "end_seconds": 315}),
    ("14 minutes, sound only (MP3)", {"url": WATCH + "arj7oStGLkU", "format": "mp3"}),
    ("A 53-minute lecture, 720p", {"url": WATCH + "ZA-tUyM_y7s", "quality": "720"}),
]


def said(seconds: float) -> str:
    return f"{seconds:.0f} s" if seconds < 90 else f"{seconds / 60:.1f} minutes"


def read(url: str, name: str) -> dict:
    """What is really in the file: its size, its length and the height of its picture."""
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / name
        urllib.request.urlretrieve(url, path)
        probe = json.loads(subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_name,width,height", "-of", "json", str(path)]))
        picture = next((one for one in probe["streams"] if one.get("height")), None)
        return {"mb": path.stat().st_size / 1e6, "length": float(probe["format"]["duration"]),
                "picture": f"{picture['width']}x{picture['height']} {picture['codec_name']}" if picture else probe["streams"][0]["codec_name"]}


day = sys.argv[1]
rows = []
for what, asked in ASKED:
    started = time.monotonic()
    try:
        data = file_of(**asked)
        ready = time.monotonic() - started
        rows.append({"day": day, "asked": what, "ready_seconds": round(ready, 1), **read(data["download_url"], Path(data["filename"]).name)})
    except Exception as refused:  # a row of its own: a day on which one does not come is what this page is for
        rows.append({"day": day, "asked": what, "ready_seconds": None, "picture": str(refused)[:200]})
    print(rows[-1], flush=True)

table = ["| Asked for | Link ready after | What arrived |", "|---|---|---|"]
for row in rows:
    came = row["ready_seconds"] is not None
    table.append(f"| {row['asked']} | {said(row['ready_seconds']) if came else 'no file'} | "
                 + (f"{row['mb']:.1f} MB, {row['picture']}, {said(row['length'])}" if came else row["picture"]) + " |")
readme = HERE / "README.md"
text = readme.read_text()
text = re.sub(f"{START}.*?{END}", lambda _: f"{START}\nMeasured on {day}:\n\n" + "\n".join(table) + f"\n{END}", text, flags=re.S)
readme.write_text(text)

history = HERE / "daily" / "history.csv"
new = not history.exists()
with history.open("a", newline="") as file:
    kept = csv.DictWriter(file, ["day", "asked", "ready_seconds", "mb", "length", "picture"])
    if new:
        kept.writeheader()
    kept.writerows(rows)
sys.exit(0 if any(row["ready_seconds"] is not None for row in rows) else 1)
