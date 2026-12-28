#!/usr/bin/env bash
set -euo pipefail

repo_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$repo_dir"

if [[ -n "${DATA_DIR:-}" ]]; then
  data_dir="$DATA_DIR"
elif [[ -f .env ]]; then
  data_dir="$(awk -F= '$1 == "DATA_DIR" { sub(/^[^=]*=/, ""); sub(/\r$/, ""); print; exit }' .env)"
else
  data_dir=""
fi
data_dir="${data_dir:-/mnt/media}"

if [[ "$data_dir" != /* ]]; then
  printf 'DATA_DIR must be an absolute path: %s\n' "$data_dir" >&2
  exit 1
fi

mkdir -p \
  "$data_dir/downloads" \
  "$data_dir/movies" \
  "$data_dir/tv" \
  config/qbittorrent \
  config/prowlarr \
  config/radarr \
  config/sonarr \
  config/bazarr \
  config/jellyfin/config \
  config/jellyfin/cache \
  config/seerr

if [[ -f .env ]]; then
  chmod 600 .env
fi

printf 'Created application config directories and media folders in %s\n' "$data_dir"
printf 'Confirm PUID/PGID in .env match the owner of the media and config directories.\n'
