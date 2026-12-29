# Home media server

Small Docker-based service stack to request, organise and stream movies and TV
series on a home Linux server.

**Service stack:**

- Seerr — browse and request movies and TV series.
- Radarr — manage movie requests and the movie library.
- Sonarr — manage TV requests and the TV library.
- Prowlarr — manage indexers used by Radarr and Sonarr.
- Gluetun — provide the WireGuard tunnel and kill switch for qBittorrent.
- qBittorrent — download requested media through the tunnel.
- Bazarr — manage subtitles for the libraries.
- Jellyfin — stream the movie and TV libraries.

Use the services only with media you are allowed to obtain and keep.

## Get the project

Clone the repository on the server and enter the project directory:

```sh
git clone https://github.com/daberg/media-server.git
cd media-server
```

## Configure

Create the private environment file:

```sh
cp .env.example .env
```

Edit `.env` before starting the stack:

- Set `LAN_BIND_IP` to the server's LAN IPv4 address.
- Set `PUID` and `PGID` to the IDs of the account that owns the media and
  config folders (`id -u` and `id -g`).
- Set `TZ` to your timezone's
  [TZ database name](https://en.wikipedia.org/wiki/List_of_tz_database_time_zones).
- Set `DATA_DIR` to the mounted media filesystem. The default is `/mnt/media`.
- Fill in the WireGuard private key, server public key, interface address,
  endpoint IP, and endpoint port from your VPN configuration. The endpoint
  must be an IP address.

Keep `.env` private. It contains a VPN private key and is excluded from Git.
Do not copy real credentials into this repository.

## Prepare and start

Run the setup script once. It creates media folders under `DATA_DIR` and
application settings folders under `config/`:

```sh
scripts/setup.sh
```

Check the Compose file, pull the images, and start the services:

```sh
docker compose config -q
docker compose pull
docker compose up -d
docker compose ps
```

The interfaces use the server's LAN IP and these ports:

| App | Port |
| --- | ---: |
| qBittorrent | 8080 |
| Prowlarr | 9696 |
| Radarr | 7878 |
| Sonarr | 8989 |
| Bazarr | 6767 |
| Jellyfin | 8096 |
| Seerr | 5055 |

These are the apps' default HTTP interface ports. Keeping those defaults avoids
extra app-side changes, and each service has a distinct host port. Compose binds
them to `LAN_BIND_IP` for LAN access. qBittorrent's web interface is published
through Gluetun because qBittorrent shares its network namespace. Its peer
listening port, `6881`, is not published.

## First-time app setup

- In qBittorrent, find the temporary admin password with
  `docker compose logs qbittorrent`, then change it. Set the download path to
  `/data/downloads`. Keep UPnP/NAT-PMP and external-program actions disabled.
  Exclude `*.exe`, `*.scr`, `*.bat`, `*.lnk`, and `*.zipx`.
- Finish first-run setup in Radarr, Sonarr, and Prowlarr. Then run the helper.
  It reads their API keys from local config files and asks for the qBittorrent
  password without displaying it:

  ```sh
  python3 scripts/configure_apps.py
  ```

  The helper adds `/data/movies` and `/data/tv` as library roots, adds
  qBittorrent at `gluetun:8080` as the download client, and connects Radarr and
  Sonarr to Prowlarr. It asks which quality profile to use for each Prowlarr
  connection. Existing download clients and Prowlarr connections are left
  unchanged.
- Connect Bazarr to Radarr and Sonarr, and set its libraries to
  `/data/movies` and `/data/tv`.
- In Jellyfin, add `/data/movies` and `/data/tv` as libraries and finish
  account setup.
- In Seerr, connect Jellyfin at `http://jellyfin:8096`, Radarr at
  `http://radarr:7878`, and Sonarr at `http://sonarr:8989`.
- Set strong passwords wherever an app offers local authentication. Keep the
  interfaces on the LAN and do not add router port forwards.

Prowlarr runs outside the VPN by default. To send its searches through Gluetun,
set `HTTPPROXY=on` in `.env`, run `docker compose up -d gluetun`, then set
Prowlarr's HTTP proxy to `gluetun:8888`.

## Run the scripts

- `scripts/setup.sh` prepares the media and app settings directories. Run it
  after setting `DATA_DIR` in `.env`.
- `scripts/deploy.sh` updates an existing Git checkout: it pulls fast-forward
  changes, pulls images, and recreates changed services. Run it manually when
  you want to apply an update:

  ```sh
  scripts/deploy.sh
  ```
- `scripts/configure_apps.py` performs the first-run Radarr, Sonarr, and
  Prowlarr wiring described above. It needs Python 3 and uses only its standard
  library.

Useful checks and maintenance commands:

```sh
docker compose ps
docker compose logs -f
```

Back up `config/` and `.env` to a secure location away from the server, and test
restoring them. Protect the backup because `.env` contains a private key.
