"""What yt-dlp still tells of a video on a machine YouTube refuses, with the plugin and nothing downloaded (free)."""
import sys

import yt_dlp

with yt_dlp.YoutubeDL({'quiet': True, 'no_warnings': True, 'skip_download': True}) as ydl:
    info = ydl.extract_info(sys.argv[1], download=False)
for name in ('title', 'channel', 'channel_id', 'uploader_id', 'duration', 'upload_date', 'timestamp', 'view_count',
             'like_count', 'thumbnail', 'live_status', 'availability', 'categories', 'tags', 'format_id'):
    print(f'{name}: {str(info.get(name))[:80]}')
