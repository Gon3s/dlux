"""Capture les pages du frontend construit, connexion comprise.

Relaie les lectures vers un backend DLux local en ajoutant le jeton de test, puis prend
une capture par page et par largeur avec Chrome headless. Seul GET est relayé : une page
capturée ne peut rien écrire. Les WebSockets ne sont pas relayées.

Exemple : API_TOKEN=verify python3 scripts/capture_ui.py /search /downloads --out /tmp/x
"""

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import urllib.error
import urllib.request
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

CHROMES = ("google-chrome", "chromium", "chromium-browser")
WIDTHS = {"desktop": (1280, 1000), "mobile": (390, 1200)}


class Relay(BaseHTTPRequestHandler):
    def __init__(self, *args, api: str, token: str, **kwargs):
        self.api = api
        self.token = token
        super().__init__(*args, **kwargs)

    def do_GET(self) -> None:
        if self.path.startswith("/ws/"):
            self.send_error(404)
            return
        request = urllib.request.Request(
            self.api + self.path, headers={"Authorization": f"Bearer {self.token}"}
        )
        content_type = "text/plain"
        try:
            with urllib.request.urlopen(request, timeout=15) as response:
                status, body = response.status, response.read()
                content_type = response.headers.get("Content-Type", content_type)
        except urllib.error.HTTPError as error:
            status, body = error.code, error.read()
        except OSError as error:
            status, body = 502, str(error).encode()
        if status >= 400:
            print(f"Backend {status} : {self.path}", file=sys.stderr)
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        if status != 204:
            self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args) -> None:
        """Silence : seules les erreurs du backend sont utiles."""


def capture(chrome: str, url: str, target: Path, size: tuple[int, int]) -> bool:
    target.unlink(missing_ok=True)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
        subprocess.run(
            [
                chrome,
                "--headless=new",
                "--no-first-run",
                "--hide-scrollbars",
                f"--user-data-dir={profile}",
                f"--window-size={size[0]},{size[1]}",
                "--virtual-time-budget=8000",
                f"--screenshot={target}",
                url,
            ],
            capture_output=True,
            timeout=60,
            check=False,
        )
    return target.is_file()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("pages", nargs="+", help="routes à capturer, ex. /search")
    parser.add_argument("--api", default="http://127.0.0.1:8010", help="backend isolé")
    parser.add_argument("--out", type=Path, required=True, help="dossier des captures")
    args = parser.parse_args()

    token = os.environ.get("API_TOKEN")
    if not token:
        print("API_TOKEN absent : reprendre celui du backend isolé.", file=sys.stderr)
        return 1
    chrome = next((path for name in CHROMES if (path := shutil.which(name))), None)
    if chrome is None:
        print(f"Aucun navigateur parmi : {', '.join(CHROMES)}.", file=sys.stderr)
        return 1

    args.out.mkdir(parents=True, exist_ok=True)
    handler = partial(Relay, api=args.api.rstrip("/"), token=token)
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    failed = False
    for page in args.pages:
        name = re.sub(r"[^a-z0-9]+", "-", page.lower()).strip("-") or "accueil"
        url = f"http://127.0.0.1:{server.server_port}/{page.lstrip('/')}"
        for label, size in WIDTHS.items():
            target = (args.out / f"{name}-{label}.png").resolve()
            ok = capture(chrome, url, target, size)
            print(target if ok else f"ÉCHEC {page} ({label})")
            failed = failed or not ok
    server.shutdown()
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
