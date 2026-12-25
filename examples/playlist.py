"""Every video of a YouTube playlist or channel, one after another:

    python playlist.py "https://www.youtube.com/playlist?list=PLUl4u3cNGP63EdVPNLG3ToM6LaEUuStEY" --first 3 --format m4a

The list costs 1 credit, up to 200 videos. A file that is already in the folder is not asked for again.
"""

import argparse
from pathlib import Path

from download import call, download

asked = argparse.ArgumentParser()
asked.add_argument("url")
asked.add_argument("--first", type=int, default=20)
asked.add_argument("--quality", default="720")
asked.add_argument("--format", default="mp4")
asked.add_argument("--folder", default="videos")
options = asked.parse_args()

folder = Path(options.folder)
folder.mkdir(exist_ok=True)
done = folder / "done.txt"
have = set(done.read_text().split()) if done.exists() else set()

found = call("https://suprsonic.ai/v1/video/info", {"url": options.url, "max_videos": options.first})["data"]
print(f"{found['title']}: {len(found['videos'])} videos")
for video in found["videos"]:
    if video["url"] in have:
        continue
    try:
        print(download(video["url"], str(folder), quality=options.quality, format=options.format))
    except RuntimeError as refused:  # private, deleted, not started yet: it costs nothing
        print(video["title"], "did not come:", refused)
        continue
    with done.open("a") as names:
        names.write(video["url"] + "\n")
