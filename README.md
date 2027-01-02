# yt-dlp-suprsonic

A [yt-dlp](https://github.com/yt-dlp/yt-dlp) plugin for servers that YouTube blocks.

```
ERROR: [youtube] jNQXAC9IVRw: Sign in to confirm you're not a bot. Use --cookies-from-browser or --cookies ...
```

yt-dlp works on your laptop and then fails like this on AWS, Google Cloud, Hetzner, a VPS or a CI machine, because
YouTube, and at times TikTok and Instagram, turn away the addresses of cloud servers. With this plugin installed, your command and your
code stay as they are. When a site refuses yt-dlp, the same video comes through
[Suprsonic's video download API](https://suprsonic.ai/apis/video-download?utm_source=yt-dlp&utm_medium=readme), and yt-dlp
saves it as if it had fetched it itself: same file name, same `-f` and `-S` choice, same post-processing.

```
$ yt-dlp -S res:720 "https://www.youtube.com/watch?v=aqz-KE-bpKQ"
[youtube+suprsonic] aqz-KE-bpKQ: Sign in to confirm you’re not a bot. Fetching it through Suprsonic (3 credits if it arrives)
[youtube+suprsonic] aqz-KE-bpKQ: 720p delivered, 170.9 MB, 3 credits
[download] Destination: Big Buck Bunny 60fps 4K - Official Blender Foundation Short Film [aqz-KE-bpKQ].mp4
```

No cookies, no account that can be banned, no proxy to rent, no token server to run.

Using **Cursor, VS Code, Claude Code, or Codex** for video downloads, captions, and frame analysis? Connect the same pay-on-success balance in one click via [Install in Cursor](https://suprsonic.ai/mcp?client=cursor), [Install in VS Code](https://suprsonic.ai/mcp?client=vscode), or `https://suprsonic.ai/v1/mcp/connect`. For unattended batch pipelines, enable optional single-checkout **Auto-Top-Up** (refills at 50 credits with a 30-day cap, pause anytime) on [suprsonic.ai/plans](https://suprsonic.ai/plans).

## Install

```bash
pip install yt-dlp-suprsonic
```

That is all in a terminal. The first time a site refuses you, yt-dlp shows a link: open it on any device, allow it, and the
download goes on. The key is then kept on this machine, so it asks once. In a script, a container or CI there is nobody to ask, so
run `uvx suprsonic login` there first, or set a key you made by hand:

```bash
export SUPRSONIC_API_KEY=omk_...
```

A key comes with 25 free credits, enough for 8 videos, and needs no card:
[get a key](https://suprsonic.ai/get-api-key?utm_source=yt-dlp&utm_medium=readme). `yt-dlp -v` then lists
`Extractor Plugins: suprsonic (YoutubeIE), ...`.

For the standalone yt-dlp program, put the plugin in its plugin folder instead:

```bash
mkdir -p ~/.config/yt-dlp/plugins
curl -L -o ~/.config/yt-dlp/plugins/yt-dlp-suprsonic.zip \
  https://github.com/founden-bot/yt-dlp-suprsonic/releases/latest/download/yt-dlp-suprsonic.zip
```

## Price the files still to download

Put one individual YouTube video link per line in `talks.txt`. Use the same download archive you
use for that format in yt-dlp. With the plugin installed by pip, run the following free check.

```bash
yt-dlp-suprsonic -a talks.txt --download-archive saved.txt --audio
```

With uv, use `uvx yt-dlp-suprsonic` in place of `yt-dlp-suprsonic`. Omit `--audio` for video.
For example, if 12 entries include two repeats and three distinct videos in your archive, seven
files remain. That takes at most 14 credits for audio or 21 for video. Each file yt-dlp gets on
its own costs zero. An archive records completed downloads even if you have since moved the files.

The check reads both files locally. With a saved key or `SUPRSONIC_API_KEY`, it sends only the
credit estimate with your key to Suprsonic. You see the balance and, if needed and available, a
one-time pack that covers the gap. A personal checkout link stays in your terminal. Review the
price in your browser and run the check again after paying. The check never downloads or buys anything.

The last line gives a separate command for a POSIX shell. It ignores yt-dlp config files, uses
your archive, and caps the run at the estimate or a lower `SUPRSONIC_MAX_CREDITS`. Keep your own
settings if you use a custom yt-dlp command. Without an explicit archive the check suggests
`talks.txt.m4a.archive` or `talks.txt.mp4.archive`. Use separate archives for audio and video.

For a playlist or another supported site, give the number of files you still need instead.
For example, `uvx yt-dlp-suprsonic --count 250 --audio` checks up to 500 credits.

## Resume a list after adding credits

For a list of recordings you have permission to save, put one link per line in `talks.txt`.

```bash
yt-dlp -f bestaudio -a talks.txt --download-archive saved.txt \
  --extractor-args "suprsonic:background=1;wait_for_credits=1"
```

In a terminal you see the balance after a paid file. If you have one credit left and the next
audio file needs two, the plugin shows where to add credits. When a request is refused for credits,
the command above pauses. Review the price and complete checkout in your browser if you want to
continue. Type `r` and press Enter to retry the same item. If the file was already in progress,
the plugin checks its original job ID. It never makes a purchase. Keep the checkout link private.

Enter alone declines the retry. If you close the terminal, repeat the command with the same archive
to skip files already saved. Scripts and programs using the plugin receive a sign-in link on a credit refusal.
Sign in to the account that owns the key, check the selected pack and run the same command after purchase.

## Save a playlist directly to S3 or R2

For a channel archive, [youtube-to-s3](https://github.com/founden-bot/youtube-to-s3#save-only-missing-recordings)
uses the same Suprsonic account. It checks the bucket for missing recordings and sends the files straight to storage.
Preview a playlist of talks without downloading anything or spending credits.

```bash
uvx youtube-to-s3 --collection "$PLAYLIST_URL" --format m4a --dry-run
```

## Only the transcript

A run that saves captions and no video works the same way. This is what most scripts, AI agents and tools such as
[Fabric](https://github.com/danielmiessler/fabric) do to read a video:

```
$ yt-dlp --write-auto-subs --skip-download --sub-langs en "https://www.youtube.com/watch?v=jNQXAC9IVRw"
[youtube+suprsonic] jNQXAC9IVRw: Sign in to confirm you’re not a bot. Fetching its "en" captions through Suprsonic (1 credit)
[youtube+suprsonic] jNQXAC9IVRw: 6 lines of "en" captions delivered, 1 credit
[info] Writing video subtitles to: Me at the zoo [jNQXAC9IVRw].en.vtt
```

It also steps in when YouTube lets yt-dlp read the video and then answers its captions with
`Unable to download video subtitles for 'en': HTTP Error 429: Too Many Requests`. You get VTT, SRT or JSON3, as `--sub-format` says,
each line once, without the repeats of YouTube's own automatic VTT. Each language in `--sub-langs` is one credit; with none
named, or with `all`, it is the language spoken in the video. YouTube and TikTok; no machine translations.

[A public run](https://github.com/founden-bot/yt-dlp-suprsonic/actions/runs/51883789788) on a GitHub cloud machine, 26 December 2026. YouTube
refused that machine four of the five videos:

| Program | Video | Without the plugin | With it |
|---|---|---|---|
| yt-dlp | `jNQXAC9IVRw` | nothing | the transcript, 39 words |
| yt-dlp | `aircAruvnKk` | nothing | the transcript, 3,357 words |
| yt-dlp | `UF8uR6Z6KLc` | nothing | the transcript, 2,298 words |
| yt-dlp | `iG9CE55wbtY` | nothing | the transcript, 3,170 words |
| yt-dlp | `dQw4w9WgXcQ` | the transcript | the transcript, from YouTube itself (no credit) |
| Fabric | `jNQXAC9IVRw` | nothing | the transcript, 39 words |
| Fabric | `aircAruvnKk` | nothing | the transcript, 3,357 words |

## An agent that watches videos

Skills that let Claude Code, Codex and other agents watch a video, such as
[claude-video](https://github.com/bradautomates/claude-video) (`/watch`), run yt-dlp for it. On a cloud machine the agent then gets
no pictures and no words: `Sign in to confirm you're not a bot`. Install the plugin beside the yt-dlp the skill uses, and leave the
skill as it is:

```bash
pip install -U "yt-dlp[default]" yt-dlp-suprsonic
export SUPRSONIC_API_KEY=omk_...
```

[A public run](https://github.com/founden-bot/yt-dlp-suprsonic/actions/runs/51976325001) on a GitHub cloud machine, 26 December 2026,
with claude-video 0.3.2 as its author ships it:

| Video | claude-video alone | With the plugin |
|---|---|---|
| `jNQXAC9IVRw` | nothing | 19 pictures, 39 words |
| `aqz-KE-bpKQ` (10 minutes) | nothing | 20 pictures, 35 words |
| `aircAruvnKk` (18 minutes) | nothing | 20 pictures, 3,357 words |
| `dQw4w9WgXcQ` | 20 pictures, 487 words | the same, from YouTube itself (no credit) |

A video is 3 credits and its captions 1. An agent without yt-dlp and FFmpeg can have the pictures and the transcript made for it
instead: [video-watch](https://suprsonic.ai/apis/video-watch?utm_source=yt-dlp&utm_medium=readme), 5 credits for 10 minutes.

**MCP servers that run yt-dlp**, such as [@anaisbetts/mcp-youtube](https://www.npmjs.com/package/@anaisbetts/mcp-youtube), give an
assistant a video's words from the yt-dlp they find on the machine. Put the plugin beside that yt-dlp and nothing else changes:
tried with its version 0.8.0 on 29 December 2026, the assistant got the same six lines of `jNQXAC9IVRw` through the plugin as from
YouTube. An assistant that takes a remote server needs nothing installed: `https://suprsonic.ai/v1/mcp/video`.

**[OpenBot](https://github.com/openbot-hub/openbot) on a server** reads videos with its own yt-dlp. It takes the plugin from its home
folder, which is its data and stays when you update it. Nothing has to be restarted (from 0.2.4):

```bash
docker exec openbot sh -c '
mkdir -p ~/.config/yt-dlp/plugins ~/.config/suprsonic
curl -fsSL -o ~/.config/yt-dlp/plugins/yt-dlp-suprsonic.zip \
  https://github.com/founden-bot/yt-dlp-suprsonic/releases/latest/download/yt-dlp-suprsonic.zip
echo omk_your_key > ~/.config/suprsonic/key'
```

[Tried in OpenBot's own image](https://github.com/founden-bot/yt-dlp-suprsonic/actions/runs/51981931601) on a GitHub cloud machine, with
the calls its `read_video` tool makes: refused alone, and the details, the captions and the video with the plugin.

## Programs that cut or dub videos

[OpenShorts](https://github.com/mutonby/openshorts), [SupoClip](https://github.com/FujiwaraChoki/supoclip),
[AI-Youtube-Shorts-Generator](https://github.com/Anil-matcha/AI-Youtube-Shorts-Generator) and
[VideoLingo](https://github.com/Huanshere/VideoLingo) take a YouTube link and download it with yt-dlp. On a rented server that is
where they stop. Leave the program as it is and put the plugin beside its yt-dlp:

- **In Docker** (OpenShorts, SupoClip): put
  [yt-dlp-suprsonic.zip](https://github.com/founden-bot/yt-dlp-suprsonic/releases/latest/download/yt-dlp-suprsonic.zip) and an
  override file next to the program's own `docker-compose.yml`, saved as `docker-compose.override.yml`:
  [for OpenShorts](tests/clipping/openshorts.yml), [for SupoClip](tests/clipping/supoclip.yml). Then `docker compose up -d`.
- **Without Docker**: put the zip in `~/.config/yt-dlp/plugins/`, still zipped, and set `SUPRSONIC_API_KEY`.

[A public run](https://github.com/founden-bot/yt-dlp-suprsonic/actions/runs/51980146536) of each program's own download code on a
GitHub cloud machine, 26 December 2026, with two public videos (19 seconds and 10 minutes):

| Program | As it ships | With the plugin | The 10-minute video, 280 MB in 1080p |
|---|---|---|---|
| OpenShorts | 0 of 2 | 2 of 2 | 13 seconds (48 in [the first run](https://github.com/founden-bot/yt-dlp-suprsonic/actions/runs/51978511089)) |
| SupoClip | 0 of 2 | 2 of 2 | 23 seconds (38) |
| AI-Youtube-Shorts-Generator | 0 of 2 | 2 of 2 | 16 seconds (16) |
| VideoLingo | 0 of 2 | 2 of 2 | 16 seconds (18) |

A video is 3 credits, however often the program asks for it within the hour. A program that reads a video's length first, as
SupoClip does, gets it for free (from 0.2.3).

## In Python

Nothing to import. yt-dlp finds the plugin by itself:

```python
import yt_dlp

with yt_dlp.YoutubeDL({'format': 'bv*[height<=1080]+ba/b'}) as ydl:
    ydl.download(['https://www.youtube.com/watch?v=aqz-KE-bpKQ'])
```

### LangChain's YoutubeAudioLoader

It calls yt-dlp, so with this plugin it works on a server again and its code stays as it is, here with Whisper on the same machine:

```python
from langchain_community.document_loaders.blob_loaders.youtube_audio import YoutubeAudioLoader
from langchain_community.document_loaders.generic import GenericLoader
from langchain_community.document_loaders.parsers.audio import FasterWhisperParser

loader = GenericLoader(YoutubeAudioLoader(["https://www.youtube.com/watch?v=jNQXAC9IVRw"], "sound"), FasterWhisperParser(device="cpu"))
documents = loader.load()   # 2 credits for a video YouTube refuses
```

faster-whisper 1.2.1 needs `pip install "av<19"`. Which Whisper model to take without a graphics card, measured:
[YouTube audio for Whisper on a server](https://suprsonic.ai/articles/youtube-audio-whisper-server-langchain).

## In Node

[yt-dlp-suprsonic on npm](https://www.npmjs.com/package/yt-dlp-suprsonic) is this plugin for programs that start yt-dlp from Node:
`yt-dlp-wrap`, `ytdlp-nodejs` or `child_process`.

```js
const { args } = require("yt-dlp-suprsonic");
spawn("yt-dlp", [...args, "-o", "video.mp4", "https://www.youtube.com/watch?v=aqz-KE-bpKQ"]);
```

For `youtube-dl-exec`, change its name in your code to
[`youtube-dl-exec-suprsonic`](https://www.npmjs.com/package/youtube-dl-exec-suprsonic).

## In PHP, Go, C# and other languages

A library that starts yt-dlp takes the plugin without a change to your code, because it is yt-dlp that loads it. We tried it with
[norkunas/youtube-dl-php](https://packagist.org/packages/norkunas/youtube-dl-php) and with
[go-ytdlp](https://github.com/lrstanley/go-ytdlp); YoutubeDLSharp in C# starts the same program. Once on the server:

```bash
sudo mkdir -p /etc/yt-dlp/plugins
sudo curl -L -o /etc/yt-dlp/plugins/yt-dlp-suprsonic.zip \
  https://github.com/founden-bot/yt-dlp-suprsonic/releases/latest/download/yt-dlp-suprsonic.zip
```

```php
$yt = new YoutubeDl\YoutubeDl();   // the same calls as before, with SUPRSONIC_API_KEY in the environment
$videos = $yt->download(YoutubeDl\Options::create()->downloadPath('/var/videos')->url('https://www.youtube.com/watch?v=jNQXAC9IVRw'));
```

yt-dlp has to see the key: PHP-FPM hands its own environment on only with `clear_env = no`, and Laravel stops reading `.env` once its
configuration is cached. On Windows the folder is `%APPDATA%\yt-dlp\plugins`.

PHP without yt-dlp on the server: [suprsonic/youtube-downloader](https://packagist.org/packages/suprsonic/youtube-downloader) for the
files, [suprsonic/youtube-transcript](https://packagist.org/packages/suprsonic/youtube-transcript) for the captions.

## In Docker

An image with the newest yt-dlp, rebuilt every morning, for amd64 and arm64. FFmpeg, Deno, curl_cffi and this plugin are inside:

```bash
docker run --rm -u "$(id -u)" -v "$PWD:/downloads" -e SUPRSONIC_API_KEY \
  ghcr.io/founden-bot/yt-dlp-suprsonic "https://www.youtube.com/watch?v=jNQXAC9IVRw"
```

To check a list in the container, mount the files read-only and use the estimate command.

```bash
docker run --rm -v "$PWD:/downloads:ro" -e SUPRSONIC_API_KEY \
  --entrypoint yt-dlp-suprsonic ghcr.io/founden-bot/yt-dlp-suprsonic \
  -a talks.txt --download-archive saved.txt --audio
```

In an image of your own: `RUN pip install yt-dlp yt-dlp-suprsonic`, with `SUPRSONIC_API_KEY` in the environment.

## In an app that has yt-dlp inside

yt-dlp also looks for plugins in `/etc/yt-dlp/plugins/`, so a program that runs it in a container takes the plugin as one file.
Put [the zip](https://github.com/founden-bot/yt-dlp-suprsonic/releases/latest/download/yt-dlp-suprsonic.zip) beside your
`docker-compose.yml` and add two things to the program's service, its key and that file:

```yaml
services:
  metube:
    image: ghcr.io/alexta69/metube
    ports: ["8081:8081"]
    environment:
      SUPRSONIC_API_KEY: ${SUPRSONIC_API_KEY}
    volumes:
      - ./downloads:/downloads
      - ./yt-dlp-suprsonic.zip:/etc/yt-dlp/plugins/yt-dlp-suprsonic.zip:ro
```

The same two lines work in these programs, in their one service (for Tube Archivist, the service named `tubearchivist`):
[Tube Archivist](https://github.com/tubearchivist/tubearchivist), [Pinchflat](https://github.com/kieraneglin/pinchflat),
[MeTube](https://github.com/alexta69/metube), [TubeSync](https://github.com/meeb/tubesync),
[ytdl-sub](https://github.com/jmbannon/ytdl-sub), [YTPTube](https://github.com/arabcoders/ytptube),
[ReClip](https://github.com/averygan/reclip) (the service named `reclip`) and [VidBee](https://github.com/nexmoe/VidBee) (the service
named `api`, which does the downloading). We ran each on a cloud machine without and with the plugin: YouTube refused the video to
the first, and the second saved it. The [test is public](https://github.com/founden-bot/yt-dlp-suprsonic/actions/workflows/apps.yml).

Each video such a program saves through Suprsonic is a file you pay for, and a channel can hold thousands. Set how far back the
program goes before you add one. The key is prepaid: when its credits are used up, videos are refused as before and nothing
more is charged, unless you switched on automatic refills in your account.

## What it costs

| | |
|---|---|
| A video yt-dlp gets by itself | nothing, Suprsonic is not asked |
| A video through Suprsonic | 3 credits, whatever its length (up to 12 hours and 2 GB) |
| A video your own `--match-filters` leaves out, such as `duration<600` | nothing: its length is read first, for free (from 0.2.3) |
| Its sound only (`-x`, `-f bestaudio`) | 2 credits |
| Its captions only (`--skip-download` with `--write-subs` or `--write-auto-subs`, or `--list-subs`) | 1 credit a language |
| A video that does not arrive, or one that has no captions | nothing |
| `-F`, `--simulate`, `--skip-download` without captions, and printing a video's title or date (`--print`) | nothing |
| Printing the link of the file itself (`-g`, `--print urls`) | as the video, since the file is made for it |

For video and audio files, [500 credits for $9](https://suprsonic.ai/get-api-key?buy_pack=starter_500&utm_source=yt-dlp&utm_medium=readme&utm_campaign=pack) cover 166 videos or 250 audio files. Buy once and use the same key. Credits are valid for 12 months. For a longer list, [2,500 credits for $29](https://suprsonic.ai/get-api-key?buy_pack=dev_29&utm_source=yt-dlp&utm_medium=readme&utm_campaign=pack) cover 833 videos. [Compare all packs and plans](https://suprsonic.ai/plans?utm_source=yt-dlp&utm_medium=readme).

The prepaid dollar balance can pay for caption lookups. Video and audio downloads require credits, even if you have dollars left.

## Settings

All optional, given as `--extractor-args "suprsonic:NAME=VALUE;NAME=VALUE"`, or in Python as
`'extractor_args': {'suprsonic': {'NAME': ['VALUE']}}`. In a program that passes no options on to yt-dlp, set them beside the key, in
capitals: `SUPRSONIC_MAX_CREDITS=300`, `SUPRSONIC_QUALITY=720` (from 0.2.4).

| Name | What it does |
|---|---|
| `mode` | `fallback` (default) asks Suprsonic only after the site refused: the page, or the file, with `HTTP Error 403: Forbidden` or a few bytes in its place. `always` asks it first, which saves the refused attempt where you know the site is blocked. `never` turns it off. |
| `max_credits` | Stops asking once this run has used that many credits, so a long playlist cannot use more than you mean it to. |
| `background` | `1` uses short requests to start and check a video or audio job. The command still waits for the file. Useful when a proxy cuts long requests short. |
| `wait_for_credits` | `1` lets you retry after adding credits in an interactive terminal. A run's own `max_credits` limit still applies. |
| `captions` | `alone` (default) asks for captions when the run saves nothing else. `always` asks for them beside a video too, for 1 credit more. `never` leaves them to yt-dlp. |
| `quality` | `360`, `480`, `720`, `1080` or `best`, when it should not follow your `-f` and `-S`. |
| `api_key` | The key, when it is neither in `SUPRSONIC_API_KEY` nor kept on this machine by a sign-in. |
| `via` | For a program that runs yt-dlp: its own name and version, such as `my-app/1.0`, sent along with the key. |

## Which sites

YouTube (videos and Shorts, and every video of a playlist or channel), TikTok, Instagram, Facebook, X and Vimeo. Everything
else yt-dlp reads is untouched.

What you get is one MP4 (H.264 and AAC wherever the site has it) or an M4A. Private videos, members-only videos, live
streams that are still running and videos under copy protection are not delivered. Thumbnails and metadata are yt-dlp's
own work: they are there when the site let it read them. Captions beside a video are as well, unless you set
`captions=always`.

## Do you need it?

- **On your own computer, usually not.** Homes are rarely blocked. Update yt-dlp first (`pip install -U "yt-dlp[default]"`).
- **Cookies** of a signed-in account work for a while. yt-dlp's own wiki warns that YouTube can ban an account used this way,
  and on a server they stop working within days.
- **Another player client, `--impersonate`, a PO token provider**: free, and worth trying where YouTube only asks for a token.
  Where it refuses the address itself they change nothing. We
  [measured it](https://github.com/founden-bot/yt-dlp-suprsonic/actions/workflows/usual-fixes.yml) on GitHub's cloud
  machines on 23 December 2026: of 8 videos yt-dlp got 1 by itself, and the same 1 with each of nine such settings,
  [bgutil-ytdlp-pot-provider](https://github.com/Brainicism/bgutil-ytdlp-pot-provider) included. What each gets now is in
  [yt-dlp-fixes-tested](https://github.com/founden-bot/yt-dlp-fixes-tested), which tries them again every Monday. The plugin
  runs beside a provider: when that works, Suprsonic is not asked.
- **Residential proxies** work, at $4 to $8 per GB. Worth it at large volumes of small files.

This plugin is for when you want the file and none of that to look after.

## See it on a blocked server

The workflow [On a server YouTube blocks](https://github.com/founden-bot/yt-dlp-suprsonic/actions/workflows/blocked-server.yml)
asks for the same videos on one of GitHub's cloud machines twice, without the plugin and with it. On 23 December 2026, with
yt-dlp 2026.12.12, three such machines gave the same answers:

| Video | yt-dlp alone | With the plugin |
|---|---|---|
| YouTube `jNQXAC9IVRw` | Sign in to confirm you're not a bot | 0.6 MB through Suprsonic in 16 s |
| YouTube `aqz-KE-bpKQ` (10 minutes, 720p60) | Sign in to confirm you're not a bot | 170.9 MB through Suprsonic in 26 s |
| YouTube `dQw4w9WgXcQ` | 21.0 MB in 8 s | 21.0 MB in 9 s, Suprsonic not asked |
| YouTube Short `k5Z7sFwFF7Q` | Sign in to confirm you're not a bot | 8.7 MB through Suprsonic in 29 s |
| TikTok | 1.5 MB in 2 s | 1.5 MB in 2 s, Suprsonic not asked |
| Instagram | 17.1 MB in 3 s | 17.1 MB in 2 s, Suprsonic not asked |

## Good to know

- The address of a refused video is sent to Suprsonic, with your key. Nothing else is.
- A list of links rather than a yt-dlp command? [bulk-video-downloader](https://github.com/founden-bot/bulk-video-downloader)
  takes a text file or a CSV. Downloads inside your own app? [video-download-api](https://github.com/founden-bot/video-download-api)
  is a small server that answers with the file. Both run on yt-dlp and this plugin.
- A program can read a video first and download it later, from that answer or from a file (`--load-info-json`). Reading costs
  nothing. The file is asked for, and charged, at the download, with the key from `SUPRSONIC_API_KEY`.
- Download only what you have the right to. The sites' own terms apply to you as they do with yt-dlp.
- Not affiliated with the yt-dlp project. Made by [Suprsonic](https://suprsonic.ai/?utm_source=yt-dlp&utm_medium=readme);
  questions to support@suprsonic.ai or the [issues](https://github.com/founden-bot/yt-dlp-suprsonic/issues).

MIT license.

## Direct S3 / R2 Delivery, 50 Clips for 3 Credits & Credit Packs

- **Direct S3 / Cloudflare R2 / GCS upload (`upload_url`):** Stream finished MP4, MP3, or M4A files straight into your bucket with zero local disk or server egress (`npm install youtube-to-s3` or `npm install youtube-to-r2` or `pip install youtube-to-s3`).
- **Frame-accurate clipping (`start_seconds` / `end_seconds`):** Cut up to **50 clips from one video within 24 hours for 3 credits total** (`npm install video-clip-suprsonic`).
- **Hosted Video MCP (Claude, Codex, Cursor, ChatGPT):** `https://suprsonic.ai/v1/mcp/video` ([Setup](https://suprsonic.ai/mcp?utm_source=github&utm_medium=readme&utm_campaign=yt-dlp-gh)).
- **Prepaid packs (valid 12 months, no subscription) & Pro plan (failed calls cost 0 credits):**
  - [Starter Pack ($9 once, 500 credits)](https://suprsonic.ai/get-api-key?buy_pack=starter_500&utm_source=github&utm_medium=readme&utm_campaign=yt-dlp-gh): ~166 MP4s or 250 audio files
  - [Builder Pack ($25 once, 2,000 credits)](https://suprsonic.ai/get-api-key?buy_pack=builder_2000&utm_source=github&utm_medium=readme&utm_campaign=yt-dlp-gh): ~666 MP4s or 1,000 audio files
  - [Pro Plan ($29/mo, 2,000 credits/mo, 7-day free trial)](https://suprsonic.ai/plans?plan=pro&utm_source=github&utm_medium=readme&utm_campaign=yt-dlp-gh)


## Developer & Creator Partner Program (Earn +500 Credits Per Paid Referral)

Building an n8n/Dify workflow template, open-source starter, MCP guide, or YouTube/TikTok developer tutorial with Suprsonic? Join the self-serve [Suprsonic Partner Program](https://suprsonic.ai/partners) (instant signup, zero manual review):

- **Your audience gets +250 bonus API credits** automatically on their first paid credit pack (starting at $9 for 500 + 250 = 750 credits) or first paid Pro subscription.
- **You earn +500 bonus API credits** automatically on every referred developer's first paid Stripe credit pack or Pro subscription (valid 12 months, no referral cap).
- Append `?sref=your-code` to any Suprsonic URL (`/mcp`, `/apis/video-download`, `/plans`, or `/`) with 90-day first-party attribution. Grab your instant link at [suprsonic.ai/partners](https://suprsonic.ai/partners).
