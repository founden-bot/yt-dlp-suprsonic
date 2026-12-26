# VidBee's self-hosted server, built from its own Dockerfile.
IMAGES=() WAIT=60
[ -d vidbee-source ] || { git clone -q --depth 1 https://github.com/nexmoe/VidBee vidbee-source && docker build -q -t vidbee -f vidbee-source/apps/api/Dockerfile vidbee-source > /dev/null; }
start() {
  docker run -d --name app -p 3100:3100 -v "$OUT/downloads:/data/downloads" "${PLUGIN[@]}" vidbee > /dev/null
  curl -s --retry 60 --retry-all-errors --retry-delay 1 -o /dev/null http://localhost:3100/health
}
ask() {
  curl -s -X POST http://localhost:3100/rpc/downloads/create -H 'Content-Type: application/json' \
    -d "{\"json\":{\"url\":\"https://www.youtube.com/watch?v=$VIDEO\",\"type\":\"video\"}}" | cut -c1-300; echo
}
listed() { curl -s -X POST http://localhost:3100/rpc/downloads/list -H 'Content-Type: application/json' -d '{}'; }
finished() { listed | grep -q "not a bot"; }
logs() { listed | tr ',' '\n' | grep -i "status\|error\|not a bot\|uprsonic" | head -20; docker logs app 2>&1 | tail -8; }
stop() { docker rm -f app; }
