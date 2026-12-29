#!/usr/bin/env python3
"""Wire up the first-run Radarr, Sonarr, and Prowlarr settings."""

from __future__ import annotations

import copy
import getpass
import ipaddress
import json
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PORTS = {"prowlarr": 9696, "radarr": 7878, "sonarr": 8989}
TIMEOUT = 4


class SetupError(Exception):
    """An expected setup or API error that is safe to show to the user."""


class Api:
    def __init__(self, name: str, url: str, key: str):
        self.name = name
        self.url = url.rstrip("/")
        self.key = key

    def request(self, path: str, method: str = "GET", payload=None):
        data = None
        headers = {"X-Api-Key": self.key, "Accept": "application/json"}
        if payload is not None:
            data = json.dumps(payload).encode()
            headers["Content-Type"] = "application/json"
        request = urllib.request.Request(
            self.url + path, data=data, headers=headers, method=method
        )
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
                body = response.read()
        except urllib.error.HTTPError as error:
            raise SetupError(
                f"{self.name} returned HTTP {error.code} for {method} {path}."
            ) from None
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            reason = getattr(error, "reason", error)
            raise SetupError(f"Cannot reach {self.name}: {reason}.") from None
        if not body:
            return None
        try:
            return json.loads(body)
        except json.JSONDecodeError:
            return None


def load_lan_ip() -> str:
    env_file = ROOT / ".env"
    if not env_file.is_file():
        raise SetupError("Create .env from .env.example before running this script.")
    for line in env_file.read_text().splitlines():
        key, separator, value = line.partition("=")
        if separator and key.strip() == "LAN_BIND_IP":
            value = value.strip().strip("\"'")
            try:
                address = ipaddress.ip_address(value)
            except ValueError:
                break
            if address.version == 4:
                return value
            break
    raise SetupError("Set LAN_BIND_IP to the server's LAN IPv4 address in .env.")


def load_api_key(app: str) -> str:
    config_file = ROOT / "config" / app / "config.xml"
    if not config_file.is_file():
        raise SetupError(
            f"{app.capitalize()} has not created {config_file.relative_to(ROOT)}. "
            "Finish its first-run setup, then rerun this script."
        )
    try:
        key = ET.parse(config_file).getroot().findtext("ApiKey")
    except ET.ParseError:
        key = None
    if not key:
        relative_file = config_file.relative_to(ROOT)
        raise SetupError(f"Could not read the API key from {relative_file}.")
    return key


def wait_until_ready(api: Api) -> None:
    print(f"Waiting for {api.name}...", flush=True)
    deadline = time.monotonic() + 120
    while True:
        try:
            api.request("/system/status")
            print(f"{api.name} is ready.")
            return
        except SetupError as error:
            if " returned HTTP " in str(error):
                raise
            if time.monotonic() >= deadline:
                raise SetupError(f"Timed out waiting for {api.name}.") from error
            time.sleep(3)


def ensure_root_folder(api: Api, path: str) -> None:
    folders = api.request("/rootfolder") or []
    if any(str(folder.get("path", "")).rstrip("/") == path for folder in folders):
        print(f"{api.name}: root folder {path} already exists.")
        return
    api.request("/rootfolder", "POST", {"path": path})
    print(f"{api.name}: added root folder {path}.")


def find_schema(schemas, implementation: str):
    for schema in schemas or []:
        if schema.get("implementation", "").casefold() == implementation.casefold():
            return copy.deepcopy(schema)
    raise SetupError(f"The {implementation} setup schema was not found in the API.")


def set_schema_fields(schema, values: dict, required: set[str]) -> None:
    fields = schema.get("fields")
    if not isinstance(fields, list):
        raise SetupError("The app returned a setup schema with no fields.")
    found = set()
    for field in fields:
        if field.get("name") in values:
            field["value"] = values[field["name"]]
            found.add(field["name"])
    missing = required - found
    if missing:
        names = ", ".join(sorted(missing))
        raise SetupError(f"The app setup schema is missing expected fields: {names}.")


def has_download_client(api: Api) -> bool:
    clients = api.request("/downloadclient") or []
    for client in clients:
        if client.get("implementation", "").casefold() == "qbittorrent":
            print(f"{api.name}: existing qBittorrent client left unchanged.")
            return True
    return False


def add_download_client(api: Api, category_field: str, category: str,
                        username: str, password: str) -> None:
    schema = find_schema(api.request("/downloadclient/schema"), "QBittorrent")
    values = {
        "host": "gluetun",
        "port": 8080,
        "useSsl": False,
        "urlBase": "",
        "username": username,
        "password": password,
        category_field: category,
    }
    set_schema_fields(
        schema, values, {"host", "port", "username", "password", category_field}
    )
    schema.update({
        "name": "qBittorrent",
        "enable": True,
        "protocol": "torrent",
        "priority": 1,
        "tags": [],
    })
    api.request("/downloadclient/test", "POST", schema)
    api.request("/downloadclient", "POST", schema)
    print(f"{api.name}: added qBittorrent download client.")


def has_application(api: Api, implementation: str) -> bool:
    apps = api.request("/applications") or []
    for app in apps:
        if app.get("implementation", "").casefold() == implementation.casefold():
            print(f"Prowlarr: existing {implementation} connection left unchanged.")
            return True
    return False


def choose_quality_profile(target: Api) -> int:
    profiles = target.request("/qualityprofile") or []
    if not profiles:
        raise SetupError(
            f"{target.name} has no quality profiles to select in Prowlarr."
        )
    profiles.sort(key=lambda profile: profile.get("id", 0))
    print(f"Choose the quality profile Prowlarr will use for {target.name}:")
    for number, profile in enumerate(profiles, start=1):
        print(f"  {number}. {profile.get('name', 'Unnamed profile')}")
    answer = input("Profile [1]: ").strip()
    if not answer:
        return profiles[0]["id"]
    if not answer.isdecimal() or not 1 <= int(answer) <= len(profiles):
        raise SetupError("Enter one of the listed profile numbers.")
    return profiles[int(answer) - 1]["id"]


def add_application(prowlarr: Api, target: Api, service: str,
                    root_path: str, api_key: str, profile_id: int) -> None:
    schema = find_schema(
        prowlarr.request("/applications/schema"), target.name
    )
    values = {
        "prowlarrUrl": f"http://prowlarr:{PORTS['prowlarr']}",
        "baseUrl": f"http://{service}:{PORTS[service]}",
        "apiKey": api_key,
        "rootFolderPath": root_path,
        "qualityProfileId": profile_id,
    }
    set_schema_fields(
        schema,
        values,
        {"prowlarrUrl", "baseUrl", "apiKey", "rootFolderPath", "qualityProfileId"},
    )
    schema.update({"name": target.name, "enable": True, "tags": []})
    prowlarr.request("/applications/test?forceTest=true", "POST", schema)
    prowlarr.request("/applications", "POST", schema)
    print(f"Prowlarr: linked {target.name} using the selected quality profile.")


def main() -> None:
    lan_ip = load_lan_ip()
    apps = {}
    for name in ("radarr", "sonarr", "prowlarr"):
        url = f"http://{lan_ip}:{PORTS[name]}/api/v{3 if name != 'prowlarr' else 1}"
        apps[name] = Api(name.capitalize(), url, load_api_key(name))
    for api in apps.values():
        wait_until_ready(api)

    radarr_needs_client = not has_download_client(apps["radarr"])
    sonarr_needs_client = not has_download_client(apps["sonarr"])
    username = "admin"
    password = ""
    if radarr_needs_client or sonarr_needs_client:
        entered_username = input("qBittorrent username [admin]: ").strip()
        username = entered_username or "admin"
        password = getpass.getpass("qBittorrent password: ")
        if not password:
            raise SetupError("A qBittorrent password is required to add its client.")

    ensure_root_folder(apps["radarr"], "/data/movies")
    ensure_root_folder(apps["sonarr"], "/data/tv")
    if radarr_needs_client:
        add_download_client(
            apps["radarr"], "movieCategory", "radarr", username, password
        )
    if sonarr_needs_client:
        add_download_client(apps["sonarr"], "tvCategory", "sonarr", username, password)

    for service, path in (("radarr", "/data/movies"), ("sonarr", "/data/tv")):
        target = apps[service]
        if not has_application(apps["prowlarr"], target.name):
            profile_id = choose_quality_profile(target)
            add_application(
                apps["prowlarr"], target, service, path, target.key, profile_id
            )

    print("Setup complete. Configure Bazarr, Jellyfin, and Seerr manually.")


if __name__ == "__main__":
    try:
        main()
    except (SetupError, KeyboardInterrupt) as error:
        if isinstance(error, KeyboardInterrupt):
            print("\nSetup cancelled.", file=sys.stderr)
        else:
            print(f"Error: {error}", file=sys.stderr)
        raise SystemExit(1)
