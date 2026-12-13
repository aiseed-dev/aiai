#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Split one Caddyfile into one file per thing.

    /etc/caddy/Caddyfile              global options and the two imports only
    /etc/caddy/snippets/<name>.caddy  one file per snippet, e.g. (cf)
    /etc/caddy/sites/<name>.caddy     one file per site block

Files already in sites/ stay as they are. Before writing, the script adapts the
current config to JSON; after writing, it adapts the new one and compares the two.
If they differ, or caddy validate fails, it puts every file back.

Run as root on the server:  python3 wakeru.py
Try on a copy without caddy: python3 wakeru.py --etc DIR --no-caddy
Standard library only.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time

HEAD = "# Global options only. Snippets and sites are one file each (written by kanri/caddy/wakeru.py).\n"


def die(msg):
    sys.exit("wakeru: " + msg)


def parse(text):
    """Top-level pieces of a Caddyfile formatted the usual way (caddy fmt):
    a block opens on a line at column 0 that ends with '{' and closes at a line that is just '}'.
    Comments and blank lines just before a block go with it. Anything else stops the script."""
    pieces, pending, lines, i = [], [], text.splitlines(keepends=True), 0
    while i < len(lines):
        line = lines[i]
        s = line.strip()
        if not s or s.startswith("#"):
            pending.append(line)
            i += 1
            continue
        if line[0] in " \t":
            die(f"line {i + 1}: indented line outside a block: {s!r}")
        if s.startswith("import "):
            pieces.append(("import", s.split(None, 1)[1], "".join(pending) + line))
            pending = []
            i += 1
            continue
        if not s.endswith("{") or "}" in s:
            die(f"line {i + 1}: not the start of a block: {s!r}")
        head = s[:-1].strip()
        j = i + 1
        while j < len(lines) and lines[j].rstrip("\r\n") != "}":
            if lines[j][:1] not in ("", " ", "\t", "\n", "\r") and not lines[j].lstrip().startswith("#"):
                die(f"line {j + 1}: a line at column 0 inside the block that starts at line {i + 1}")
            j += 1
        if j == len(lines):
            die(f"line {i + 1}: the block is not closed")
        body = "".join(pending) + "".join(lines[i:j + 1])
        pending = []
        if head == "":
            kind, name = "global", ""
        elif head.startswith("(") and head.endswith(")"):
            kind, name = "snippet", head[1:-1]
        else:
            kind, name = "site", head
        pieces.append((kind, name, body))
        i = j + 1
    tail = "".join(pending)
    return pieces, tail


def file_name(address_line, taken):
    """sites/<first address>.caddy, e.g. 'seed.aiseed.dev', ':8550' -> '8550'."""
    first = re.split(r"[\s,]+", address_line.strip())[0]
    scheme = ""
    m = re.match(r"(https?)://(.*)", first)
    if m:
        scheme, first = m.group(1), m.group(2)
    name = re.sub(r"[^A-Za-z0-9.-]+", "_", first).strip("_.") or "site"
    if scheme == "http":
        name += "-http"
    base, n = name, 2
    while name in taken:
        name, n = f"{base}-{n}", n + 1
    taken.add(name)
    return name


def adapt(path):
    r = subprocess.run(["caddy", "adapt", "--config", path, "--adapter", "caddyfile"],
                       capture_output=True, text=True)
    if r.returncode:
        die("caddy adapt failed for " + path + ":\n" + r.stderr[-2000:])
    return json.loads(r.stdout)


AUTO = re.compile(r"(log|group|srv)\d+")  # names caddy numbers in the order it meets them


def normal(j, etc):
    """The adapted JSON with the order of sites taken out: sites now come from files in name
    order, which may change the order of routes and the numbered names caddy gives to
    servers (srv0), handle groups (group0) and loggers (log0). file_server also hides every
    config file caddy read, so its "hide" list grows with the new files; those are left out."""
    def walk(x):
        if isinstance(x, dict):
            if x and all(AUTO.fullmatch(k) for k in x):  # e.g. "servers": {"srv0": …}
                x = {"#": list(x.values())}
            return {k: walk([h for h in v if not str(h).startswith(etc + "/")] if k == "hide" and isinstance(v, list) else v)
                    for k, v in x.items()}
        if isinstance(x, list):
            return sorted((walk(v) for v in x), key=lambda v: json.dumps(v, sort_keys=True, ensure_ascii=False))
        if isinstance(x, str) and AUTO.fullmatch(x):
            return "#"
        return x
    logs = j.get("logging", {}).get("logs")
    if isinstance(logs, dict):
        j["logging"]["logs"] = {"default": logs.pop("default", None), "others": list(logs.values())}
    return walk(j)


def where(a, b, path="", out=None):
    """Paths (no values: configs may hold secrets) where two normalized configs differ."""
    out = [] if out is None else out
    if len(out) >= 15:
        return out
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                out.append(f"{path}/{k} ({'only before' if k in a else 'only after'})")
            elif a[k] != b[k]:
                where(a[k], b[k], f"{path}/{k}", out)
    elif isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        for i, (x, y) in enumerate(zip(a, b)):
            if x != y:
                where(x, y, f"{path}[{i}]", out)
    elif isinstance(a, list) and isinstance(b, list):
        out.append(f"{path} (list of {len(a)} before, {len(b)} after)")
    else:
        out.append(path or "/")
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--etc", default="/etc/caddy")
    ap.add_argument("--no-caddy", action="store_true", help="only write the files (to try on a copy)")
    a = ap.parse_args()
    etc = os.path.abspath(a.etc)
    main_file = os.path.join(etc, "Caddyfile")
    with open(main_file, encoding="utf-8") as f:
        text = f.read()
    pieces, tail = parse(text)
    if not any(k in ("snippet", "site") for k, _, _ in pieces):
        print("wakeru: the Caddyfile has no snippets or sites in it; nothing to split")
        return

    sites_dir, snip_dir = os.path.join(etc, "sites"), os.path.join(etc, "snippets")
    sites_glob, snip_glob = os.path.join(sites_dir, "*.caddy"), os.path.join(snip_dir, "*.caddy")
    taken = {n[:-6] for n in os.listdir(sites_dir) if n.endswith(".caddy")} if os.path.isdir(sites_dir) else set()
    snip_taken = {n[:-6] for n in os.listdir(snip_dir) if n.endswith(".caddy")} if os.path.isdir(snip_dir) else set()

    out, globals_, imports = {}, [], []
    for kind, name, body in pieces:
        if kind == "global":
            globals_.append(body)
        elif kind == "snippet":
            if name in snip_taken:
                die(f"snippets/{name}.caddy is there already")
            snip_taken.add(name)
            out[os.path.join(snip_dir, name + ".caddy")] = body.lstrip("\n")
        elif kind == "site":
            out[os.path.join(sites_dir, file_name(name, taken) + ".caddy")] = body.lstrip("\n")
        elif "sites/" in name or "snippets/" in name:
            continue  # replaced by the two imports below
        else:
            imports.append(body)
    new_main = HEAD + "".join(globals_) + f"\nimport {snip_glob}\n" + "".join(imports) + f"\nimport {sites_glob}\n" + tail

    before = None if a.no_caddy else normal(adapt(main_file), etc)
    keep = f"{etc}.mae-wakeru-{time.strftime('%Y%m%d-%H%M%S')}"
    subprocess.run(["cp", "-a", etc, keep], check=True)  # cp -a keeps the owners of the keys
    made, written = [], []
    try:
        for d in (sites_dir, snip_dir):
            if not os.path.isdir(d):
                os.mkdir(d)
                shutil.copymode(etc, d)
                made.append(d)
        st = os.stat(main_file)
        for path, body in out.items():
            with open(path, "x", encoding="utf-8") as f:
                written.append(path)
                f.write(body)
            os.chmod(path, st.st_mode & 0o7777)
            os.chown(path, st.st_uid, st.st_gid)
        with open(main_file, "w", encoding="utf-8") as f:
            f.write(new_main)
        if not a.no_caddy:
            after = normal(adapt(main_file), etc)
            if after != before:
                print("wakeru: where they differ (paths only):", file=sys.stderr)
                for w in where(before, after):
                    print("  " + w, file=sys.stderr)
                die("the split config is not the same as before; nothing kept")
    except BaseException:
        for path in written:
            os.remove(path)
        for d in made:
            os.rmdir(d)
        with open(main_file, "w", encoding="utf-8") as f:
            f.write(text)
        print(f"wakeru: put {etc} back as it was", file=sys.stderr)
        raise
    for path in sorted(out):
        print("wakeru: wrote", path)
    print("wakeru: Caddyfile now holds the global options and the imports; the old files are in", keep)


if __name__ == "__main__":
    main()
