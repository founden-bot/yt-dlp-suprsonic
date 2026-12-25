#!/usr/bin/env bash
# run.sh <app>: a program that has yt-dlp inside keeps up with a YouTube channel on this machine, first alone and then with
# the plugin given to it as one file and one key. The channel is YouTube's first: one video of 19 seconds.
set -u
APP=$1 HERE=$(cd "$(dirname "$0")" && pwd)
export CHANNEL=https://www.youtube.com/@jawed VIDEO=jNQXAC9IVRw
export ZIP=${ZIP:-$PWD/yt-dlp-suprsonic.zip}
found() { find "$1" -type f \( -name '*.mp4' -o -name '*.mkv' -o -name '*.webm' \) -size +50k 2> /dev/null; }
. "$HERE/$APP.sh"
for image in "${IMAGES[@]}"; do docker pull -q "$image"; done
for WHO in alone helped; do
  export WHO OUT=$PWD/$WHO; mkdir -p "$OUT/config" "$OUT/downloads"; chmod -R 777 "$OUT"
  PLUGIN=(); [ $WHO = helped ] && PLUGIN=(-e SUPRSONIC_API_KEY -v "$ZIP:/etc/yt-dlp/plugins/yt-dlp-suprsonic.zip:ro")
  echo "== $APP, $WHO"; start; ask
  for _ in $(seq "${WAIT:-60}"); do [ -n "$(found "$OUT")" ] && break; finished && break; sleep 3; done
  sleep 3; found "$OUT" | xargs -r -d '\n' ls -la; logs 2>&1 | grep -v '^\s*$' | tail -"${LINES_SHOWN:-30}" | cut -c1-420
  stop > /dev/null 2>&1
done
[ -z "$(found alone)" ] && echo "ALONE: refused" || echo "ALONE: got it"
[ -n "$(found helped)" ] && echo "HELPED: saved" || { echo "HELPED: nothing"; exit 1; }
