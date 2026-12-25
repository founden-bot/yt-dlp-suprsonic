# It pauses before every download, up to 7 minutes and at random (MAX_RUN_TIME / 100 seconds).
IMAGES=(ghcr.io/meeb/tubesync:latest) WAIT=240
start() {
  docker run -d --name app -e PUID=1000 -e PGID=1000 -p 4848:4848 -v "$OUT/config:/config" -v "$OUT/downloads:/downloads" "${PLUGIN[@]}" \
    ghcr.io/meeb/tubesync:latest > /dev/null
  curl -s --retry 90 --retry-all-errors --retry-delay 1 -o /dev/null http://localhost:4848/healthcheck
}
ask() {
  docker exec app python3 /app/manage.py shell -c '
from sync.models import Source
s = Source(source_type="c", key="jawed", name="jawed", directory="jawed", source_resolution="720p", source_vcodec="AVC1", source_acodec="MP4A", prefer_60fps=False, fallback="h")
s.save()
from sync.tasks import index_source
print(s, s.pk, index_source.call_local(str(s.pk)))' 2>&1 | tail -12
}
finished() { docker logs app 2>&1 | grep -q "Unhandled exception in task"; }
logs() { docker logs app 2>&1 | grep -v 'healthcheck\|PermissionDenied\|^  File\|^    \|Traceback'; }
stop() { docker rm -f app; }
