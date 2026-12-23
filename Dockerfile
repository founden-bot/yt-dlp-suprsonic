# yt-dlp with everything it needs on a server: FFmpeg to merge, Deno for YouTube's JavaScript, curl_cffi to look like a
# browser, and the plugin that fetches a video through Suprsonic when the site refuses this machine.
FROM alpine:3.23

RUN apk add --no-cache deno ffmpeg python3 py3-pip \
    && adduser -D -u 1000 user \
    && mkdir /downloads && chown user /downloads
COPY dist/*.whl /tmp/
RUN pip install --no-cache-dir --break-system-packages "yt-dlp[default,curl-cffi]" /tmp/*.whl && rm /tmp/*.whl

USER user
WORKDIR /downloads
ENTRYPOINT ["yt-dlp"]
CMD ["--help"]
