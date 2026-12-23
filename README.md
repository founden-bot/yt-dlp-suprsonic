# yt-dlp-suprsonic

A [yt-dlp](https://github.com/yt-dlp/yt-dlp) plugin for servers that YouTube blocks.

```
ERROR: [youtube] jNQXAC9IVRw: Sign in to confirm you're not a bot. Use --cookies-from-browser or --cookies ...
```

yt-dlp works on your laptop and then fails like this on AWS, Google Cloud, Hetzner, a VPS or a CI machine, because
YouTube, TikTok and Instagram turn away the addresses of cloud servers. With this plugin installed, your command and your
code stay as they are. When a site refuses yt-dlp, the same video comes through
[Suprsonic's video download API](https://suprsonic.ai/apis/video-download?utm_source=yt-dlp&utm_medium=readme), and yt-dlp
saves it as if it had fetched it itself: same file name, same `-f` and `-S` choice, same post-processing.

```
$ yt-dlp -S res:720 "https://www.youtube.com/watch?v=aqz-KE-bpKQ"
[youtube+suprsonic] aqz-KE-bpKQ: Sign in to confirm you’re not a bot. Fetching it through Suprsonic (3 credits if it arrives)
[youtube+suprsonic] aqz-KE-bpKQ: 720p delivered, 84.1 MB, 3 credits
[download] Destination: Big Buck Bunny 60fps 4K - Official Blender Foundation Short Film [aqz-KE-bpKQ].mp4
```

No cookies, no account that can be banned, no proxy to rent, no token server to run.

## Install

```bash
pip install yt-dlp-suprsonic
export SUPRSONIC_API_KEY=omk_...
```

A key comes with 25 free credits, enough for 8 videos, and needs no card:
[get a key](https://suprsonic.ai/get-api-key?utm_source=yt-dlp&utm_medium=readme). `yt-dlp -v` then lists
`Extractor Plugins: suprsonic (YoutubeIE), ...`.

For the standalone yt-dlp program, put
[the wheel](https://github.com/founden-bot/yt-dlp-suprsonic/releases/latest) in one of
[yt-dlp's plugin folders](https://github.com/yt-dlp/yt-dlp#installing-plugins) instead, for example
`~/.config/yt-dlp/plugins/`.

## In Python

Nothing to import. yt-dlp finds the plugin by itself:

```python
import yt_dlp

with yt_dlp.YoutubeDL({'format': 'bv*[height<=1080]+ba/b'}) as ydl:
    ydl.download(['https://www.youtube.com/watch?v=aqz-KE-bpKQ'])
```

In a Dockerfile: `RUN pip install yt-dlp yt-dlp-suprsonic`, with `SUPRSONIC_API_KEY` in the environment.

## What it costs

| | |
|---|---|
| A video yt-dlp gets by itself | nothing, Suprsonic is not asked |
| A video through Suprsonic | 3 credits, whatever its length (up to 3 hours and 2 GB) |
| Its sound only (`-x`, `-f bestaudio`) | 2 credits |
| A video that does not arrive | nothing |
| `-F`, `--simulate`, `--skip-download` | nothing |

500 credits are $9 once, and do not expire: about 166 videos. Monthly plans bring a video to about $0.03
([prices](https://suprsonic.ai/plans?utm_source=yt-dlp&utm_medium=readme)).

## Settings

All optional, given as `--extractor-args "suprsonic:NAME=VALUE;NAME=VALUE"`, or in Python as
`'extractor_args': {'suprsonic': {'NAME': ['VALUE']}}`.

| Name | What it does |
|---|---|
| `mode` | `fallback` (default) asks Suprsonic only after the site refused. `always` asks it first: for a server where YouTube lets yt-dlp read the page and then answers `HTTP Error 403: Forbidden` to the download. `never` turns it off. |
| `max_credits` | Stops asking once this run has used that many credits, so a long playlist cannot use more than you mean it to. |
| `quality` | `360`, `480`, `720`, `1080` or `best`, when it should not follow your `-f` and `-S`. |
| `api_key` | The key, when it is not in `SUPRSONIC_API_KEY`. |

## Which sites

YouTube (videos and Shorts, and every video of a playlist or channel), TikTok, Instagram, Facebook, X and Vimeo. Everything
else yt-dlp reads is untouched.

What you get is one MP4 (H.264 and AAC wherever the site has it) or an M4A. Private videos, members-only videos, live
streams that are still running and videos under copy protection are not delivered. Subtitles, thumbnails and metadata
are yt-dlp's own work: they are there when the site let it read them.

## Do you need it?

- **On your own computer, usually not.** Homes are rarely blocked. Update yt-dlp first (`pip install -U "yt-dlp[default]"`).
- **Cookies** of a signed-in account work for a while. yt-dlp's own wiki warns that YouTube can ban an account used this way,
  and on a server they stop working within days.
- **A PO token provider** such as [bgutil-ytdlp-pot-provider](https://github.com/Brainicism/bgutil-ytdlp-pot-provider) is
  free and can be enough when your address is not blocked itself. It runs beside this plugin: when it works, Suprsonic is
  not asked.
- **Residential proxies** work, at $4 to $8 per GB. Worth it at large volumes of small files.

This plugin is for when you want the file and none of that to look after.

## See it on a blocked server

The workflow [On a server YouTube blocks](https://github.com/founden-bot/yt-dlp-suprsonic/actions/workflows/blocked-server.yml)
asks for the same videos on one of GitHub's cloud machines twice, without the plugin and with it. Its last run shows both.

## Good to know

- The address of a refused video is sent to Suprsonic, with your key. Nothing else is.
- Download only what you have the right to. The sites' own terms apply to you as they do with yt-dlp.
- Not affiliated with the yt-dlp project. Made by [Suprsonic](https://suprsonic.ai/?utm_source=yt-dlp&utm_medium=readme);
  questions to support@suprsonic.ai or the [issues](https://github.com/founden-bot/yt-dlp-suprsonic/issues).

MIT license.
