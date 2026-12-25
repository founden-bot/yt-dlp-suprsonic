IMAGES=(ghcr.io/alexta69/metube:latest)
start() {
  docker run -d --name app -p 8081:8081 -v "$OUT/downloads:/downloads" "${PLUGIN[@]}" ghcr.io/alexta69/metube:latest > /dev/null
  curl -s --retry 40 --retry-all-errors --retry-delay 1 -o /dev/null http://localhost:8081/
}
ask() {
  curl -s -X POST http://localhost:8081/add -H 'Content-Type: application/json' \
    -d "{\"url\":\"$CHANNEL\",\"quality\":\"best\",\"format\":\"mp4\",\"download_type\":\"video\",\"codec\":\"auto\",\"auto_start\":true}"; echo
}
finished() { docker logs app 2>&1 | grep -q "not a bot\|Video unavailable"; }
logs() { docker logs app 2>&1; }
stop() { docker rm -f app; }
