# Agent guidance

## Project scope

- Keep this repository generic. Do not add hardware or VPN-provider names,
  real credentials, `.env`, or generated `config/` data.
- Keep the README focused on the project purpose, setup, and operation for
  people maintaining the server.
- Use `compose.yaml` as the source of truth for services, ports, mounts, and image tags.

## Network model

- qBittorrent must use `network_mode: service:gluetun` so its network traffic
  goes through Gluetun.
- Bind web interfaces to `LAN_BIND_IP`. Do not add public exposure or router
  port forwarding.
- Prowlarr stays outside the VPN unless the user asks to route it through
  Gluetun's HTTP proxy.

## Security requirements

- Only Gluetun gets `NET_ADMIN` and `/dev/net/tun`. Do not add privileged
  containers or Docker socket mounts.
- Every service keeps `no-new-privileges:true`.
- Keep secrets out of Git and chat. `.env`, `config/`, and VPN configuration
  files stay untracked.

## Storage requirements

- Keep downloads, movies, and TV under one `DATA_DIR` filesystem so completed
  imports can use hardlinks.
- qBittorrent's media mount is only `${DATA_DIR}/downloads` at
  `/data/downloads`; its media mount must not include the library folders.
- Radarr, Sonarr, and Bazarr mount `${DATA_DIR}` at `/data`.
- Jellyfin's media mounts include only the movie and TV folders, read-only.

## Image and update policy

- Use a major-version alias when an image publishes one; otherwise use its
  stable `latest` tag.
- Check that changed image tags support both `linux/arm64` and `linux/amd64`.
- Keep image updates manual through `scripts/deploy.sh`. Do not add an
  automatic updater.

## First-run configuration

- `scripts/configure_apps.py` is a one-shot helper run after the apps' initial
  setup. It adds Radarr and Sonarr library roots and qBittorrent clients, then
  links both apps to Prowlarr.
- Keep API keys and qBittorrent passwords out of output and repository files.
  Read API keys from local app config and accept the qBittorrent password
  interactively without echoing it.
- Leave existing download clients and Prowlarr app connections unchanged.
  Keep Bazarr, Jellyfin, and Seerr setup manual.

## Change workflow

1. Check `git status` before editing and preserve existing user changes.
2. Update the README when setup or operation for server owners changes. Keep
   implementation constraints here.
3. Validate Compose with
   `docker compose --env-file .env.example config -q` and scripts with
   `bash -n scripts/*.sh`. Parse Python scripts with `python3 -m py_compile`.
4. Do not start or deploy containers unless the user asks for live operations.
   If Docker is unavailable, state which checks could not run.
