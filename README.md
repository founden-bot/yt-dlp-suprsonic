# YouTube video download API

Send a YouTube link, get the file. A hosted REST API that answers with an MP4 up to the best quality the video has, or its sound
as MP3 or M4A. Nothing to install or keep running, no cookies, no proxies, no Google API key. It works the same from your laptop
and from a cloud server, where YouTube turns most downloaders away with "Sign in to confirm you're not a bot".

```bash
curl https://suprsonic.ai/v1/video/download \
  -H "Authorization: Bearer $SUPRSONIC_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"url": "https://www.youtube.com/watch?v=jNQXAC9IVRw", "quality": "1080", "format": "mp4"}'
```

```json
{
  "success": true,
  "data": {
    "status": "done",
    "download_url": "https://...",
    "expires_at": "2026-12-25T11:04:31+00:00",
    "filename": "Me_at_the_zoo.mp4",
    "filesize_mb": 0.6,
    "duration_seconds": 19,
    "quality": "240p",
    "format": "mp4",
    "title": "Me at the zoo",
    "job_id": "vdl_3f9c2a71b04e8d5c6a1f0e92"
  },
  "error": null,
  "credits_used": 3
}
```

[Get a key](https://suprsonic.ai/get-api-key?utm_source=youtube-video-download-api&utm_medium=readme): 25 free credits once your
email is confirmed, enough for 8 videos, and no card. Or
[see a video arrive first](https://suprsonic.ai/apis/video-download?utm_source=youtube-video-download-api&utm_medium=readme),
without an account.

## Examples

Each is one file that uses only what the language brings, waits for long videos and saves the file. Every one of them runs
[every day](https://github.com/founden-bot/youtube-video-download-api/actions/workflows/daily.yml) against the live API.

| | |
|---|---|
| curl | [`examples/download.sh`](examples/download.sh) |
| Python | [`examples/download.py`](examples/download.py) |
| Node.js | [`examples/download.mjs`](examples/download.mjs) |
| PHP | [`examples/download.php`](examples/download.php) |
| Go | [`examples/download.go`](examples/download.go) |
| C# | [`examples/Download.cs`](examples/Download.cs) |
| Java | [`examples/Download.java`](examples/Download.java) |
| Ruby | [`examples/download.rb`](examples/download.rb) |

```bash
export SUPRSONIC_API_KEY=omk_...
python examples/download.py "https://www.youtube.com/watch?v=jNQXAC9IVRw" --quality 1080
```

And three for what comes next: [a whole playlist or channel](examples/playlist.py), [one part of a video](examples/clip.py) and
[a webhook that receives the file](examples/webhook.py).

For Postman, Insomnia or Bruno import [`postman_collection.json`](postman_collection.json). To generate a client, or to give the API to
an AI agent as a tool, use [`openapi.json`](openapi.json).

## How fast it is

<!-- times -->
The first measurement is on its way.
<!-- /times -->

Every row is a real request on a paid key from one of GitHub's machines, repeated each morning. A day on which one does not come
stays in [`daily/history.csv`](daily/history.csv) like any other.

## The request

`POST https://suprsonic.ai/v1/video/download`

| Field | |
|---|---|
| `url` | The video, a Short or the recording of a live stream. |
| `quality` | `360`, `480`, `720` (default), `1080` or `best`. You get the best the video has up to that. |
| `format` | `mp4` (default), `mp3` or `m4a`. |
| `start_seconds`, `end_seconds` | Only this part, up to 180 seconds, cut on the exact picture. |
| `webhook_url` | An https address of yours. The call answers at once, and the file's link is sent there when it is ready. |
| `job_id` | In place of `url`: collects a download that was still in progress. |

**Long videos.** Most videos are in the first answer. When one takes longer than about a minute and a half, the answer says
`"status": "processing"` with a `job_id` and `retry_after_seconds`. Send `{"job_id": "..."}` after that many seconds until it says `done`. Asking is
free. A video of an hour takes 1 to 15 minutes.

**The file.** `download_url` is good for one hour, and the same request within that hour gives the file again at no charge. An MP4 holds H.264 video
and AAC sound whenever YouTube has the chosen quality in H.264, so it plays everywhere. Up to 12 hours and 2 GB.

**No file.** The answer says why, costs nothing, and names a fixed `error.code` for your program:

```json
{
  "success": false,
  "error": {
    "code": "video_not_found",
    "message": "YouTube has no video at this link: it was deleted or made private, or the link is wrong.",
    "is_retriable": false
  },
  "credits_used": 0
}
```

`video_not_found`, `video_private`, `age_restricted`, `members_only`, `paid_video`, `region_blocked` and `drm_protected` will not come
later either. `not_ready` is a live stream that has not ended. `site_refused` and `download_failed` are worth another try. All of
them are in [`openapi.json`](openapi.json).

**Webhooks.** Signed as [Standard Webhooks](https://www.standardwebhooks.com) describes, and sent again for about 19 hours when your server does not
answer. [`examples/webhook.py`](examples/webhook.py) checks the signature and saves the file.

## Playlists and channels

`POST https://suprsonic.ai/v1/video/info` with `{"url": "<playlist or channel>", "max_videos": 200}` lists the videos, each with its
link, title, length and date, for 1 credit. Then ask for the files you want. [`examples/playlist.py`](examples/playlist.py) does both and
continues where it stopped. The same call on one video gives its details and formats, and with `"captions": "en"` its transcript.

## What it costs

| | |
|---|---|
| A video | 3 credits, whatever its length and quality |
| Its sound only | 2 credits |
| Up to 50 parts of one video in a day | 3 credits together |
| The details of a video, or the list of a playlist or channel | 1 credit |
| No file, or asking whether it is ready | nothing |

500 credits are $9 once, without a subscription: 166 videos at about $0.05 each. $25 buys 2,000, and larger packs and monthly plans bring a
video to about $0.03 ([prices](https://suprsonic.ai/plans?utm_source=youtube-video-download-api&utm_medium=readme)). An agent
can also [pay per call](https://suprsonic.ai/pay-per-call?utm_source=youtube-video-download-api&utm_medium=readme), $0.08, without an account.

## Questions

**Can the official YouTube Data API download videos?** No. It gives titles, statistics, playlists and comments, and has no method that returns a
video file.

**What does this do that yt-dlp or ytdl-core does not?** From your own computer, little: [yt-dlp](https://github.com/yt-dlp/yt-dlp) is free and
excellent. On a server YouTube refuses the address itself, and then you look after proxies, cookies and updates. This API does
that part. Which free libraries still work today, on a server and at home, is in our daily
[YouTube library status](https://github.com/founden-bot/youtube-library-status).

**I already have code on yt-dlp, ytdl-core, youtubei.js or pytube.** Keep it. [yt-dlp-suprsonic](https://github.com/founden-bot/yt-dlp-suprsonic)
and [its siblings](https://suprsonic.ai/integrations?utm_source=youtube-video-download-api&utm_medium=readme) take the videos YouTube refuses through this API, and leave the rest free.

**Can I host it myself?** [video-download-api](https://github.com/founden-bot/video-download-api) is an open-source server on yt-dlp, with this API as
its fallback.

**Only YouTube?** The same call takes TikTok, Instagram, Facebook, X, Vimeo and [more than 1,000 other sites](https://suprsonic.ai/apis/video-download?utm_source=youtube-video-download-api&utm_medium=readme).

**May I download any video?** Download what you have the right to: your own videos, those under a free licence, or those whose owner agreed. YouTube's
terms apply to you. Private, members-only, paid and copy-protected videos are not delivered.

Made by [Suprsonic](https://suprsonic.ai/?utm_source=youtube-video-download-api&utm_medium=readme), not affiliated with YouTube or Google. Questions: support@suprsonic.ai or the
[issues](https://github.com/founden-bot/youtube-video-download-api/issues). The examples are under the MIT license.
