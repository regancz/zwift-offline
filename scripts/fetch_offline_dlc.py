#!/usr/bin/env python
# Fetch the official DLC config and asset-patching manifest and mirror them
# under storage/serve_root so zoffline can serve them to the game offline.
#
# Authentication reuses zoffline's real-account login (online_sync); the
# access token is used in memory only and never written to disk.
# Credentials come from ZWIFT_USER/ZWIFT_PASS or an interactive prompt.
import contextlib
import getpass
import json
import os
import socket
import subprocess
import sys

SCRIPT_DIR = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(SCRIPT_DIR, "..")))

import requests

import online_sync  # shared real-account login (post_credentials)

STORAGE = os.path.abspath(os.path.join(SCRIPT_DIR, "..", "storage"))
SERVE_ROOT = os.path.join(STORAGE, "serve_root")
API_HOST = "us-or-rly101.zwift.com"
AUTH_HOST = "secure.zwift.com"


def real_ip(host):
    out = subprocess.run(["dig", "+short", host, "@8.8.8.8"], capture_output=True, text=True, timeout=15).stdout
    ip = out.strip().split("\n")[0]
    if not ip:
        raise RuntimeError("cannot resolve %s" % host)
    return ip


@contextlib.contextmanager
def bypass_hosts():
    # Resolve the real Zwift IPs once and pin them so the local /etc/hosts
    # zoffline hijack does not loop these requests back to this server.
    mapping = {host: real_ip(host) for host in (API_HOST, AUTH_HOST)}
    real_getaddrinfo = socket.getaddrinfo

    def pinned(host, *args, **kwargs):
        return real_getaddrinfo(mapping.get(host, host), *args, **kwargs)

    socket.getaddrinfo = pinned
    try:
        yield
    finally:
        socket.getaddrinfo = real_getaddrinfo


def download(url, token):
    response = requests.get(url, headers={"Authorization": "Bearer %s" % token}, timeout=60)
    return response.status_code, response.content


def dlc_build_id():
    # DLC build id currently configured in our variants
    with open(os.path.join(SCRIPT_DIR, "..", "data", "variants.txt")) as f:
        variants = json.load(f)
    for variant in variants["variants"]:
        if variant["name"] == "game_dlc":
            return variant["values"]["fields"]["build_id"]["stringValue"]


def mirror(relpath, body):
    path = os.path.join(SERVE_ROOT, relpath)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(body)
    print("mirrored ->", path)


def main():
    build_id = dlc_build_id()
    print("dlc build_id:", build_id)
    user = os.environ.get("ZWIFT_USER") or input("Zwift account (email): ")
    password = os.environ.get("ZWIFT_PASS") or getpass.getpass("Zwift password: ")

    with bypass_hosts():
        session = requests.Session()
        token = online_sync.post_credentials(session, user, password)[0]

        code, body = download("https://%s/api/assetcms/delivery/tenant/production/static/asset/dlc_asset/zwift/dlc/%s/dlc_config.json/download" % (API_HOST, build_id), token)
        print("dlc_config:", code, len(body))
        if code == 200 and len(body) > 2:
            mirror("api/assetcms/delivery/tenant/production/static/asset/dlc_asset/zwift/dlc/%s/dlc_config.json" % build_id, body)

        code, body = download("https://%s/api/game-asset-patching-service/manifest" % API_HOST, token)
        print("patch_manifest:", code, len(body))
        if code == 200 and len(body) > 2:
            mirror("api/game-asset-patching-service/manifest", body)


if __name__ == "__main__":
    main()
