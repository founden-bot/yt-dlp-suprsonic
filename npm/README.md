# yt-dlp-suprsonic for Node

For Node programs that start [yt-dlp](https://github.com/yt-dlp/yt-dlp) on a server YouTube blocks: with `youtube-dl-exec`,
`yt-dlp-wrap`, `ytdlp-nodejs`, `yt-dlp-exec` or `child_process`.

```
ERROR: [youtube] jNQXAC9IVRw: Sign in to confirm you're not a bot. Use --cookies-from-browser or --cookies ...
```

It works on your laptop and fails like this on AWS, Google Cloud, Railway, Render, a VPS or a CI machine, because YouTube, and at times
TikTok and Instagram, turn away the addresses of cloud servers. This is a yt-dlp plugin in an npm package. yt-dlp is asked first, as
always. When a site refuses it, the same video comes through
[Suprsonic's video download API](https://suprsonic.ai/apis/video-download?utm_source=yt-dlp-node&utm_medium=readme), and yt-dlp saves it
as if it had fetched it itself: same file name, same format choice, same post-processing.

No cookies, no account that can be banned, no proxy to rent.

## Install

```bash
npm install yt-dlp-suprsonic
export SUPRSONIC_API_KEY=omk_...
```

If a proxy ends long requests, set `SUPRSONIC_BACKGROUND=1` in the yt-dlp process.
The plugin starts a video or audio job and checks the same job ID in short requests until
the file is ready. Node still waits for yt-dlp to finish. On a credit refusal the process
returns a public sign-in link. Open it with the account that owns the key. After topping up, reuse the same key and yt-dlp
`--download-archive` to skip the files you already saved.

A key comes with 25 free credits, enough for 8 videos, and needs no card:
[get a key](https://suprsonic.ai/get-api-key?utm_source=yt-dlp-node&utm_medium=readme). The package has no dependencies and starts
nothing by itself.

## youtube-dl-exec

There is a package that is this change alone: replace `require("youtube-dl-exec")` by
[`require("youtube-dl-exec-suprsonic")`](https://www.npmjs.com/package/youtube-dl-exec-suprsonic). Or keep your own copy:

```js
const { withSuprsonic } = require("yt-dlp-suprsonic");
const youtubedl = withSuprsonic(require("youtube-dl-exec")); // yt-dlp-exec works the same way

await youtubedl("https://www.youtube.com/watch?v=aqz-KE-bpKQ", { format: "b", output: "video.mp4" });
```

## yt-dlp-wrap

```js
const { args } = require("yt-dlp-suprsonic");

await ytDlpWrap.execPromise([...args, "https://www.youtube.com/watch?v=aqz-KE-bpKQ", "-f", "b", "-o", "video.mp4"]);
```

`exec`, `execStream` and `getVideoInfo` take the same list.

## ytdlp-nodejs

```js
import { args } from "yt-dlp-suprsonic";

await ytdlp.execAsync("https://www.youtube.com/watch?v=aqz-KE-bpKQ", { rawArgs: [...args, "-f", "b", "-o", "video.mp4"] });
```

## child_process

```js
const { spawn } = require("node:child_process");
const { args } = require("yt-dlp-suprsonic");

spawn("yt-dlp", [...args, "-o", "video.mp4", "https://www.youtube.com/watch?v=aqz-KE-bpKQ"], { stdio: "inherit" });
```

If you give the process an `env` of its own, pass `SUPRSONIC_API_KEY` along in it. `args` is `--plugin-dirs` with this package's folder
and a word that says the request came from Node. `pluginDir` is that folder alone.

## Only the transcript

A run that saves captions and no video works the same way, for 1 credit a language:

```js
spawn("yt-dlp", [...args, "--write-auto-subs", "--skip-download", "--sub-langs", "en", "-o", "%(id)s",
  "https://www.youtube.com/watch?v=jNQXAC9IVRw"], { stdio: "inherit" }); // jNQXAC9IVRw.en.vtt
```

## What works on a server

On 25 December 2026 we asked for eight public YouTube videos from eight of GitHub's cloud machines, with the lines above and without
them. [The runs are public](https://github.com/founden-bot/youtube-dl-exec-suprsonic/actions/workflows/measure.yml):

| Package | Videos that arrived, of 64 | With `yt-dlp-suprsonic` |
|---|---|---|
| `youtube-dl-exec` | 8 | 64 |
| `yt-dlp-wrap` | 8 | 64 |
| `ytdlp-nodejs` | 8 | 64 |

The 8 are the same video on each machine. For the other 56, yt-dlp said "Sign in to confirm you're not a bot".

## Estimate a queue before spending credits

The Python companion can price a queue without running the downloader. With uv installed, run
`uvx yt-dlp-suprsonic --count 250` for 250 videos or add `--audio` for sound only.
The maximum is 750 credits for video or 500 for audio. Files yt-dlp gets itself cost zero.

If your program uses a yt-dlp download archive, check the remaining individual YouTube links
in a local text file, one per line.

```sh
uvx yt-dlp-suprsonic -a talks.txt --download-archive saved.txt
```

The check skips repeats and archived IDs locally. It uses your saved key or `SUPRSONIC_API_KEY`
to check the balance and a pack that could cover the difference. Only the credit count goes
to the account endpoint with your key. The check cannot start downloads or purchases.

## What it costs

| | |
|---|---|
| A video yt-dlp gets by itself, or one that does not arrive | nothing |
| A video, whatever its length (up to 12 hours and 2 GB) | 3 credits |
| Its sound only (`-f ba` or `-x`) | 2 credits |
| The same file again within an hour | nothing |

500 credits are $9 once (~166 videos), valid for 12 months, 2,500 credits are $29 (~833 videos), and the
[Pro Annual Pass](https://suprsonic.ai/get-api-key?buy_pack=annual_pro_290&utm_source=yt-dlp-node&utm_medium=readme) is $290 once for
24,000 credits valid for 12 months (+17% bonus, ~8,000 videos, saving $58 vs 12 months of Pro). Monthly plans bring a video to about $0.03
([prices](https://suprsonic.ai/plans?utm_source=yt-dlp-node&utm_medium=readme)). Try live without signing up in the
[Suprsonic API Playground](https://suprsonic.ai/playground?utm_source=yt-dlp-node&utm_medium=readme) or read
[Developer Briefs](https://suprsonic.ai/briefs?utm_source=yt-dlp-node&utm_medium=readme).

## Settings

Passed to yt-dlp as `--extractor-args "suprsonic:mode=always;max_credits=30"`: `mode` (`fallback`, `always` or `never`), `quality`
(`360`, `480`, `720`, `1080` or `best`; otherwise your own `-f` and `-S` decide) and `max_credits` for one run. They are described with
[the plugin itself](https://github.com/founden-bot/yt-dlp-suprsonic#settings).

## Good to know

- yt-dlp 2025.9.26 or newer. The programs above download the newest one when they are installed; an old copy is brought up to date
  with `yt-dlp -U`.
- Only a video a site refused has its address sent to Suprsonic, with your key.
- Download only what you have the right to. The sites' own terms apply to you.
- YouTube, TikTok, Instagram, Facebook, X and Vimeo. Python programs take [the same plugin from PyPI](https://pypi.org/project/yt-dlp-suprsonic/).
- No yt-dlp in your program at all? [ytdl-core-suprsonic](https://www.npmjs.com/package/ytdl-core-suprsonic) has the functions of
  ytdl-core and needs neither Python nor FFmpeg.
- Not affiliated with yt-dlp, with the packages named here or with YouTube. Made by
  [Suprsonic](https://suprsonic.ai/?utm_source=yt-dlp-node&utm_medium=readme); questions to support@suprsonic.ai or the
  [issues](https://github.com/founden-bot/yt-dlp-suprsonic/issues).

MIT license.
