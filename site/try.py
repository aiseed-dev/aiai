# SPDX-License-Identifier: AGPL-3.0-or-later
"""Runs the aiai site and app on this machine, with the tabs that read this PC
(the records, the server and the reading record). For trying only; never on
a real server.

    python site/make_assets.py
    python site/try.py [--port 8020]
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

if __name__ == "__main__":
    import uvicorn

    ap = argparse.ArgumentParser(description="aiai のサイトとアプリを、手元で試します")
    ap.add_argument("--port", type=int, default=8020)
    a = ap.parse_args()
    base = f"http://127.0.0.1:{a.port}"
    os.environ |= {"AIAI_SITE": base}
    os.environ.setdefault("AIAI_LOCAL", "1")  # trying on one's own PC: show the records tab
    sys.path.insert(0, HERE)
    import server as site

    print(f"{base}/ を開きます")
    uvicorn.run(site.create_app(), host="127.0.0.1", port=a.port)
