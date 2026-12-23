#!/bin/sh
# Brings the server to the last version of its branch, after a backup.
#
#   sudo sh deploy/update.sh
set -eu
cd "$(dirname "$0")/.."
docker compose run --rm -T backup
git pull --ff-only
docker compose up -d --build --wait --wait-timeout 300
docker image prune -f >/dev/null
echo "Up to date."
