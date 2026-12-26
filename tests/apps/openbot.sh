# OpenBot (https://github.com/openbot-hub/openbot) gives an agent a video with its read_video tool. That tool starts the yt-dlp
# program it brings along, three times. openbot.py makes the same three calls, on a machine with nothing else on it.
IMAGES=(python:3.12-slim) WAIT=60
start() { docker run -d --name app -v "$HERE/openbot.py:/openbot.py:ro" -v "$OUT/downloads:/out" "${PLUGIN[@]}" python:3.12-slim python /openbot.py "https://www.youtube.com/watch?v=$VIDEO" > /dev/null; }
ask() { :; }
finished() { docker logs app 2>&1 | grep -q "not a bot"; }
logs() { docker logs app 2>&1; }
stop() { docker rm -f app; }
