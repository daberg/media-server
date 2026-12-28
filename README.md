# Home media server

A Docker Compose stack for managing and streaming media on a private home network. Use it only with content you are allowed to download and keep.

## Services

| Service | LAN address | Purpose |
| --- | --- | --- |
| qBittorrent | `http://<server-lan-ip>:8080` | Downloads; shares Gluetun's network namespace |
| Prowlarr | `http://<server-lan-ip>:9696` | Indexer management |
| Radarr | `http://<server-lan-ip>:7878` | Movie library management |
| Sonarr | `http://<server-lan-ip>:8989` | TV library management |
| Bazarr | `http://<server-lan-ip>:6767` | Subtitle management |
| Jellyfin | `http://<server-lan-ip>:8096` | Streaming |
| Seerr | `http://<server-lan-ip>:5055` | Requests and discovery |

Gluetun provides the WireGuard tunnel and kill switch. qBittorrent uses Gluetun's network namespace, so its network traffic cannot bypass the tunnel. Prowlarr and the library apps use the normal Compose network. Prowlarr can optionally use Gluetun's HTTP proxy.

## Requirements

- A 64-bit Linux host (`arm64` or `amd64`) with Docker Engine and the Compose plugin.
- Wired network and storage mounted at a stable path.
- At least 4 GB RAM is recommended; the complete stack may feel tight at 4 GB or less.
- A single filesystem for `downloads/`, `movies/` and `tv/`. ext4 supports the hardlinks used for completed imports; exFAT does not.
- Direct-play capable clients are recommended. 1080p H.264 is a practical target on low-power systems; use HEVC only when all playback clients support it. Transcoding can use substantial CPU and memory.

## Image tags

The tags below were checked for `linux/arm64` and `linux/amd64` on 28 December 2026. Major aliases are used where the image publishes one; other services use their stable `latest` tag.

| Service | Image tag |
| --- | --- |
| Gluetun | `qmcgaw/gluetun:v3` |
| qBittorrent | `ghcr.io/linuxserver/qbittorrent:latest` |
| Prowlarr | `ghcr.io/linuxserver/prowlarr:latest` |
| Radarr | `ghcr.io/linuxserver/radarr:latest` |
| Sonarr | `ghcr.io/linuxserver/sonarr:latest` |
| Bazarr | `ghcr.io/linuxserver/bazarr:latest` |
| Jellyfin | `jellyfin/jellyfin:12` |
| Seerr | `seerr/seerr:v3` |

Image architecture and tag references: [Gluetun](https://hub.docker.com/r/qmcgaw/gluetun/tags), [qBittorrent](https://github.com/linuxserver/docker-qbittorrent/pkgs/container/qbittorrent), [Prowlarr](https://github.com/linuxserver/docker-prowlarr/pkgs/container/prowlarr), [Radarr](https://github.com/linuxserver/docker-radarr/pkgs/container/radarr), [Sonarr](https://github.com/linuxserver/docker-sonarr/pkgs/container/sonarr), [Bazarr](https://github.com/linuxserver/docker-bazarr/pkgs/container/bazarr), [Jellyfin](https://hub.docker.com/r/jellyfin/jellyfin/tags), and [Seerr](https://hub.docker.com/r/seerr/seerr/tags).

## Install

1. Clone this repository on the Linux host and enter the project directory.
2. Copy `.env.example` to `.env` and edit the values:

   ```sh
   cp .env.example .env
   ```

   Set `LAN_BIND_IP` to the host's LAN IPv4 address. Set `PUID` and `PGID` to the IDs of the account that owns the media and config folders (`id -u` and `id -g`). Set `TZ` to a [TZ database name](https://en.wikipedia.org/wiki/List_of_tz_database_time_zones). Set `DATA_DIR` to the mounted media filesystem.

   Fill the WireGuard fields from a configuration supplied by your VPN provider. Use the private key, server public key, interface address, endpoint IP and endpoint port. The endpoint must be an IP address. Keep `.env` private; it contains the VPN private key.

3. Create the folders and check the Compose configuration:

   ```sh
   scripts/setup.sh
   docker compose config -q
   ```

4. Pull the images and start the services:

   ```sh
   docker compose pull
   docker compose up -d
   docker compose ps
   ```

The setup script creates `downloads/`, `movies/` and `tv/` under `DATA_DIR`, plus per-service config directories under `./config`. Ensure the account IDs configured in `.env` can write to the data and config directories. App settings and `.env` are excluded from Git.

## Configure the apps

Complete the first-run setup on each web interface and set a strong password wherever the app offers local authentication. Keep the interfaces on the LAN and do not add router port forwards.

- **qBittorrent:** its first-run admin password is printed by `docker compose logs qbittorrent`. Sign in and change it. Keep UPnP/NAT-PMP disabled, leave the external-program options off, and add `*.exe`, `*.scr`, `*.bat`, `*.lnk` and `*.zipx` to the excluded file names setting. Use `/data/downloads` for downloads.
- **Radarr and Sonarr:** add qBittorrent as the download client at host `gluetun`, port `8080`, using the qBittorrent credentials. Set library roots to `/data/movies` and `/data/tv` respectively.
- **Prowlarr:** connect Radarr at `http://radarr:7878` and Sonarr at `http://sonarr:8989` using the API keys shown in those apps. Add and configure only indexers you are permitted to use.
- **Bazarr:** connect it to Radarr and Sonarr using their Compose service names, internal ports and API keys. Point its libraries at `/data/movies` and `/data/tv`.
- **Jellyfin:** add `/data/movies` and `/data/tv` as read-only libraries and finish the first-run account setup.
- **Seerr:** connect Jellyfin at `http://jellyfin:8096`, then connect Radarr and Sonarr using `http://radarr:7878` and `http://sonarr:8989` with their API keys.

To route Prowlarr requests through the VPN, set `HTTPPROXY=on` in `.env`, restart Gluetun with `docker compose up -d gluetun`, and configure an HTTP proxy in Prowlarr with host `gluetun` and port `8888`. Prowlarr otherwise stays outside the VPN.

## Updates and checks

There are no automatic image updates. Run `scripts/deploy.sh` by hand from the deployed Git checkout. It runs `git pull --ff-only`, `docker compose pull` and `docker compose up -d`.

After setup, check that all services remain healthy through a host reboot, and verify qBittorrent's public IP from its network path. Confirm that stopping the Gluetun tunnel prevents qBittorrent from reaching the internet before relying on the stack. Do not open router ports for these interfaces.

Back up `config/` and `.env` to a secure location away from the server, and test restoring them. Protect the backup because `.env` holds a private VPN key.
