IMAGES=(ghcr.io/jmbannon/ytdl-sub:latest) LINES_SHOWN=90 WAIT=70
# As people run it: a container whose own timer starts it, here every minute.
start() {
  cat > "$OUT/config/subscriptions.yaml" <<Y
__preset__:
  overrides:
    tv_show_directory: "/downloads"
    enable_resolution_assert: False  # it takes 240p for a sign of throttling, and this video of 2005 has no more

Jellyfin TV Show by Date:
  "jawed": "$CHANNEL"
Y
  # A timer can start its job without the container's environment, so its own file names the key as well.
  cat > "$OUT/config/cron" <<'C'
echo "${SUPRSONIC_API_KEY:-none}" > /config/key-the-timer-saw
export SUPRSONIC_API_KEY=stays-outside
flock -n /tmp/one ytdl-sub sub
C
  docker run -d --name app -e PUID="$(id -u)" -e PGID="$(id -g)" -e CRON_SCHEDULE='* * * * *' -v "$OUT/config:/config" \
    -v "$OUT/downloads:/downloads" "${PLUGIN[@]}" ghcr.io/jmbannon/ytdl-sub:latest > /dev/null
}
ask() { :; }
finished() { docker logs app 2>&1 | grep -q "not a bot\|Video unavailable\|Failed to extract any player"; }
logs() { echo "The container's key as the timer sees it: $(cat "$OUT/config/key-the-timer-saw")"; docker logs app 2>&1 | grep -v "^ \|Sleeping\|^\[download\]\|^\s*$" | tail -60; }
stop() { docker rm -f app; }
