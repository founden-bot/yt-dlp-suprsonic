# OpenBot (https://github.com/openbot-hub/openbot) gives an agent a video with its read_video tool. That tool starts yt-dlp three
# times. openbot.py makes the same three calls inside OpenBot's own image, where the plugin and the key are put as people put
# them: in the home folder, which is OpenBot's data and stays when it is updated.
IMAGES=(ghcr.io/openbot-hub/openbot:latest) WAIT=20
IN='mkdir -p ~/.config/yt-dlp/plugins ~/.config/suprsonic
curl -fsSL -o ~/.config/yt-dlp/plugins/yt-dlp-suprsonic.zip https://github.com/founden-bot/yt-dlp-suprsonic/releases/latest/download/yt-dlp-suprsonic.zip
echo omk_your_key > ~/.config/suprsonic/key'
start() {
  docker run -d --name app --entrypoint sleep -v "$ZIP:/tmp/for-the-test.zip:ro" ghcr.io/openbot-hub/openbot:latest infinity > /dev/null
  [ $WHO = helped ] && docker exec app sh -c "$IN" && docker exec app sh -c 'cp /tmp/for-the-test.zip ~/.config/yt-dlp/plugins/yt-dlp-suprsonic.zip; ls -la ~/.config/yt-dlp/plugins ~/.config/suprsonic'
}
ask() { python3 "$HERE/openbot.py" "https://www.youtube.com/watch?v=$VIDEO" "$OUT/downloads" > said.txt 2>&1; }
finished() { grep -q "not a bot" said.txt; }
logs() { cat said.txt; }
stop() { docker rm -f app; }
# The plugin as published, put there by the same three lines: yt-dlp has to name it.
also() {
  docker run --rm --entrypoint sh ghcr.io/openbot-hub/openbot:latest -c "$IN
curl -fsSL -o /tmp/yt-dlp https://github.com/yt-dlp/yt-dlp/releases/download/2026.12.12/yt-dlp_linux && chmod +x /tmp/yt-dlp
/tmp/yt-dlp --ignore-config -v 2>&1 | grep -i 'plugin'" | tee named.txt
  grep -q "suprsonic (YoutubeIE)" named.txt
}
