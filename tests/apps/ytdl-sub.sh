IMAGES=(ghcr.io/jmbannon/ytdl-sub:latest) LINES_SHOWN=70
start() { :; }
ask() {
  docker run --rm -u "$(id -u):$(id -g)" -e HOME=/tmp -w /tmp -v "$OUT/downloads:/downloads" "${PLUGIN[@]}" --entrypoint ytdl-sub \
    ghcr.io/jmbannon/ytdl-sub:latest dl --preset "Jellyfin TV Show by Date" --overrides.tv_show_name jawed \
    --overrides.tv_show_directory /downloads --overrides.url "$CHANNEL" > "$OUT/log" 2>&1
}
finished() { true; }
logs() { grep -v "^ \|Sleeping" "$OUT/log"; }
stop() { :; }
