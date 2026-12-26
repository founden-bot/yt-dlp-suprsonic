from src.youtube_utils import download_youtube_video, get_youtube_video_info
import sys

print('LENGTH', (get_youtube_video_info(sys.argv[1]) or {}).get('duration'))
print('FILE', download_youtube_video(sys.argv[1]))
