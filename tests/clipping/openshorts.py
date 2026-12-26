from main import download_youtube_video
import sys

# yt-dlp leaves its progress line open, so the answer starts a line of its own.
print('\nFILE', download_youtube_video(sys.argv[1], '/tmp'))
