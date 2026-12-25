"""Download a YouTube video in Python, with nothing to install:

    python download.py "https://www.youtube.com/watch?v=jNQXAC9IVRw" --quality 1080
    python download.py "https://youtu.be/jNQXAC9IVRw" --format mp3
"""

import argparse
import json
import os
import shutil
import time
import urllib.error
import urllib.request
from pathlib import Path

API = "https://suprsonic.ai/v1/video/download"


def call(address: str, body: dict) -> dict:
    """One request to the API. A refusal raises with the reason it gives."""
    request = urllib.request.Request(address, json.dumps(body).encode(), {
        "Authorization": f"Bearer {os.environ['SUPRSONIC_API_KEY']}",
        "Content-Type": "application/json",
        "User-Agent": "youtube-video-download-api/python",
    })
    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            return json.load(response)
    except urllib.error.HTTPError as refused:
        error = (json.load(refused).get("error") or {}) if "json" in refused.headers.get("Content-Type", "") else {}
        raise RuntimeError(error.get("message") or f"HTTP {refused.code}") from None


def file_of(url: str, quality: str = "720", format: str = "mp4", **more) -> dict:
    """The finished file: its download_url (good for an hour), filename, quality, duration_seconds and title."""
    data = call(API, {"url": url, "quality": quality, "format": format, **more})["data"]
    while data["status"] == "processing":  # a long video: asking again is free
        time.sleep(data["retry_after_seconds"])
        data = call(API, {"job_id": data["job_id"]})["data"]
    return data


def download(url: str, folder: str = ".", **options) -> Path:
    data = file_of(url, **options)
    path = Path(folder) / data["filename"]
    with urllib.request.urlopen(data["download_url"], timeout=120) as response, path.open("wb") as file:
        shutil.copyfileobj(response, file)
    return path


if __name__ == "__main__":
    asked = argparse.ArgumentParser()
    asked.add_argument("url")
    asked.add_argument("--quality", default="720", choices=["360", "480", "720", "1080", "best"])
    asked.add_argument("--format", default="mp4", choices=["mp4", "mp3", "m4a"])
    options = asked.parse_args()
    print(download(options.url, quality=options.quality, format=options.format))
