IMAGES=(bbilly1/tubearchivist-es redis bbilly1/tubearchivist)
start() {
  sudo sysctl -q -w vm.max_map_count=262144; docker network create ta > /dev/null 2>&1
  docker run -d --name es --network ta --ulimit memlock=-1:-1 -e ELASTIC_PASSWORD=verysecret -e "ES_JAVA_OPTS=-Xms1g -Xmx1g" \
    -e xpack.security.enabled=true -e discovery.type=single-node -e path.repo=/usr/share/elasticsearch/data/snapshot \
    bbilly1/tubearchivist-es > /dev/null
  docker run -d --name redis --network ta redis > /dev/null
  docker run -d --name app --network ta -p 8000:8000 -e ES_URL=http://es:9200 -e REDIS_CON=redis://redis:6379 \
    -e TA_HOST=http://localhost:8000 -e TA_USERNAME=ta -e TA_PASSWORD=verysecret -e ELASTIC_PASSWORD=verysecret -e TZ=UTC \
    -v "$OUT/downloads:/youtube" -v "$OUT/config:/cache" "${PLUGIN[@]}" bbilly1/tubearchivist > /dev/null
  curl -s --retry 150 --retry-all-errors --retry-delay 1 -o /dev/null http://localhost:8000/api/health/
}
ask() {
  J=$(mktemp); curl -s -c "$J" -X POST http://localhost:8000/api/user/login/ -H 'Content-Type: application/json' -d '{"username":"ta","password":"verysecret"}' -o /dev/null
  CSRF=$(awk '$6=="csrftoken"{print $7}' "$J")
  curl -s -b "$J" -X POST "http://localhost:8000/api/download/?autostart=true" -H "X-CSRFToken: $CSRF" -H 'Referer: http://localhost:8000' \
    -H 'Content-Type: application/json' -d "{\"data\":[{\"youtube_id\":\"$VIDEO\",\"status\":\"pending\"}]}"; echo
}
finished() { docker logs app 2>&1 | grep -q "bot detection, abort"; }
logs() { docker logs app; }
stop() { docker rm -f app es redis; }
