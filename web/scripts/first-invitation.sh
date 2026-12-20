#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
folder="$HOME/.local/share/bioresearch"
mkdir -p "$folder"
file=$(mktemp "$folder/first-invitation.XXXXXX")
docker compose --env-file .env.local exec -T api python -m bootstrap > "$file"
test -s "$file"
mv "$file" "$folder/first-invitation.txt"
echo "Private first invitation written to $folder/first-invitation.txt"
