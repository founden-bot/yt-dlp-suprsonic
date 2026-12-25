#!/usr/bin/env bash
# Runs one example against the live API and reads the file it saved:  daily/check.sh <name> <command...>
set -euo pipefail
name=$1; shift
examples=$(cd "$(dirname "$0")/../examples" && pwd)
found=$(mktemp -d)
cd "$found"
"${@//EXAMPLES/$examples}"
file=$(find . -type f -name '*.mp4' | head -1)
seconds=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$file")
awk -v s="$seconds" 'BEGIN { exit !(s > 17 && s < 21) }' || { echo "$name: a file of $seconds s in place of 19 s"; exit 1; }
echo "$name: $(basename "$file"), $seconds s, $(wc -c < "$file" | tr -d ' ') bytes"
