IMAGES=(ghcr.io/arabcoders/ytptube:latest)
start() {
  mkdir -p "$OUT/downloads/files" "$OUT/downloads/tmp"; chmod -R 777 "$OUT"
  docker run -d --name app --user "$(id -u):$(id -g)" -p 8081:8081 -e YTP_DISABLE_AUTH=true -e YTP_TEMP_PATH=/downloads/tmp \
    -e YTP_DOWNLOAD_PATH=/downloads/files -v "$OUT/config:/config" -v "$OUT/downloads:/downloads" "${PLUGIN[@]}" \
    ghcr.io/arabcoders/ytptube:latest > /dev/null
  curl -s --retry 40 --retry-all-errors --retry-delay 1 -o /dev/null http://localhost:8081/api/ping
}
ask() { curl -s -X POST http://localhost:8081/api/history -H 'Content-Type: application/json' -d "{\"url\":\"$CHANNEL\"}"; echo; }
finished() { docker logs app 2>&1 | grep -q "not a bot"; }
logs() { docker logs app 2>&1 | grep -v "database migration"; }
stop() { docker rm -f app; }
