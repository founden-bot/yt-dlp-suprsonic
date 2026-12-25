IMAGES=(ghcr.io/alexta69/metube:latest)
# MeTube fetches nothing from a private address, which is where the test's own helper sits: allowed here, needless elsewhere.
start() {
  docker run -d --name app -p 8081:8081 -e ALLOW_PRIVATE_ADDRESSES=true -v "$OUT/downloads:/downloads" "${PLUGIN[@]}" ghcr.io/alexta69/metube:latest > /dev/null
  curl -s --retry 40 --retry-all-errors --retry-delay 1 -o /dev/null http://localhost:8081/
}
ask() {
  curl -s -X POST http://localhost:8081/add -H 'Content-Type: application/json' \
    -d "{\"url\":\"$CHANNEL\",\"quality\":\"best\",\"format\":\"mp4\",\"download_type\":\"video\",\"codec\":\"auto\",\"auto_start\":true}"; echo
}
finished() { docker logs app 2>&1 | grep -q "not a bot\|Video unavailable"; }
logs() { docker logs app 2>&1; }
stop() { docker rm -f app; }
# As people run it, with its guard on, the plugin as published and a key that is none: Suprsonic itself has to answer.
also() {
  mkdir -p guarded; chmod 777 guarded
  docker run -d --name app -p 8081:8081 -v "$PWD/guarded:/downloads" -e SUPRSONIC_API_KEY=omk_none \
    -v "$PWD/yt-dlp-suprsonic.zip:/etc/yt-dlp/plugins/yt-dlp-suprsonic.zip:ro" ghcr.io/alexta69/metube:latest > /dev/null
  curl -s --retry 40 --retry-all-errors --retry-delay 1 -o /dev/null http://localhost:8081/
  ask
  for _ in $(seq 40); do docker logs app 2>&1 | grep -q "ERROR:ytdl:ERROR" && break; sleep 2; done
  docker logs app 2>&1 | grep -m 1 "ERROR:ytdl:ERROR" | cut -c1-420
  docker logs app 2>&1 | grep -q "ERROR:ytdl:ERROR.*refused the API key" && echo "GUARD: lets Suprsonic through" || { echo "GUARD: stops Suprsonic"; return 1; }
}
