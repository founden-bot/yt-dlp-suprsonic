# ReClip as its README builds it.
IMAGES=() WAIT=60
[ -d reclip-source ] || { git clone -q --depth 1 https://github.com/averygan/reclip reclip-source && docker build -q -t reclip reclip-source > /dev/null; }
start() {
  docker run -d --name app -p 8899:8899 -v "$OUT/downloads:/app/downloads" "${PLUGIN[@]}" reclip > /dev/null
  curl -s --retry 60 --retry-all-errors --retry-delay 1 -o /dev/null http://localhost:8899/
}
# What its page does: fetch the details, take the best quality on the list, download it.
ask() {
  curl -s -X POST http://localhost:8899/api/info -H 'Content-Type: application/json' -d "{\"url\":\"https://www.youtube.com/watch?v=$VIDEO\"}" > details.json
  cut -c1-420 details.json; echo
  python3 - > ask.json <<PY
import json
details = json.load(open('details.json'))
print(json.dumps({'url': 'https://www.youtube.com/watch?v=$VIDEO', 'format': 'video', 'title': details.get('title', ''),
                  'format_id': next((offer['id'] for offer in details.get('formats', [])), None)}))
PY
  JOB=$(curl -s -X POST http://localhost:8899/api/download -H 'Content-Type: application/json' -d @ask.json | python3 -c 'import json, sys; print(json.load(sys.stdin)["job_id"])')
}
finished() { curl -s "http://localhost:8899/api/status/$JOB" | grep -q '"error":"'; }
logs() { curl -s "http://localhost:8899/api/status/$JOB"; echo; docker logs app 2>&1 | tail -5; }
stop() { docker rm -f app; }
