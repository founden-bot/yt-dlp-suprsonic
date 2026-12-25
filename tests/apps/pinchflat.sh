start() {
  docker run -d --name app -p 8945:8945 -e TZ=UTC -v "$OUT/config:/config" -v "$OUT/downloads:/downloads" "${PLUGIN[@]}" \
    ghcr.io/kieraneglin/pinchflat:latest > /dev/null
  curl -s --retry 60 --retry-all-errors --retry-delay 1 -o /dev/null http://localhost:8945/healthcheck
}
ask() {
  docker exec app /app/bin/pinchflat rpc '
    {:ok, p} = Pinchflat.Profiles.create_media_profile(%{name: "all", output_path_template: "/{{ source_custom_name }}/{{ title }} [{{ id }}].{{ ext }}"})
    IO.inspect(Pinchflat.Sources.create_source(%{original_url: "'"$CHANNEL"'", media_profile_id: p.id, index_frequency_minutes: 1440, fast_index: false, download_media: true}), limit: 8)'
}
finished() { false; }
logs() { docker logs app 2>&1 | grep -v "GET /healthcheck\|Sent 200"; }
stop() { docker rm -f app; }
