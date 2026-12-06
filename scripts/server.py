#!/usr/bin/env python3
"""Lokale previewserver met dezelfde URL's als de live site.

De site linkt zonder `.html` (bijvoorbeeld `/reeks-milaan`). De productieserver
van Cloudflare lost dat op; `python3 -m http.server` doet dat niet. Dit script
wel:

    python3 scripts/server.py            # http://127.0.0.1:8080
    python3 scripts/server.py 9000       # andere poort
"""

import sys
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class Handler(SimpleHTTPRequestHandler):
    def translate_path(self, path: str) -> str:
        pad = Path(super().translate_path(path))
        if not pad.exists() and not pad.suffix:
            met_extensie = Path(str(pad) + ".html")
            if met_extensie.is_file():
                return str(met_extensie)
        return str(pad)


def main() -> None:
    poort = int(sys.argv[1]) if len(sys.argv) > 1 else 8080
    server = ThreadingHTTPServer(
        ("127.0.0.1", poort), partial(Handler, directory=str(ROOT))
    )
    print(f"Preview: http://127.0.0.1:{poort}  (Ctrl+C om te stoppen)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
