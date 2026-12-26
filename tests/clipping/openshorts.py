from main import download_youtube_video
import sys

print('FILE', download_youtube_video(sys.argv[1], '/tmp'))
