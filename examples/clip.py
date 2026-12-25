"""One part of a YouTube video, cut on the exact picture, without fetching the rest:

    python clip.py "https://www.youtube.com/watch?v=aqz-KE-bpKQ" 60 75

The video is charged once. Up to 50 parts of it are free for the rest of the day.
"""

import sys

from download import download

url, start, end = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
print(download(url, quality="1080", start_seconds=start, end_seconds=end))
