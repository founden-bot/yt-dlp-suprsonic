"""Let yt-dlp register its handlers once before any test imports the plugin or the estimate command.

Loading a plugin again after a direct import creates two sets of handlers. Set up the tests the
same way as yt-dlp itself so the local service covers both direct and deferred downloads.
"""

from yt_dlp.plugins import load_all_plugins

load_all_plugins()
