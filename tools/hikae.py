#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Nightly backups that a backup machine pulls, read-only, from the other
machines. Only the standard library is used (and rsync and ssh).

The backup machine logs in to each machine with a key that the machine
ties to `rrsync -ro /` (read only: it can neither write nor delete), so a
machine that is broken into cannot reach the backups. What is copied is not
written here or in the settings: whoever is in charge of a piece of data
that cannot be made again writes its place into a declaration file on the
machine that holds it, and only those places are copied:

    /etc/hikae.d/<who>.txt               any place on the machine
    /home/<user>/.config/hikae.d/<who>.txt   places under /home/<user> only

A declaration lists one absolute path per line; a line starting with "- "
leaves out a pattern (rsync's) under the path above it; "#" starts a note.

    python3 hikae.py tameshi [--config FILE]    # try: connect, read the declarations, measure; copies nothing
    python3 hikae.py toru    [--config FILE]    # the nightly run (as root, from a systemd timer)
    python3 hikae.py miru    [--config FILE]    # how the last run went, and the days kept
    python3 hikae.py miru --status FILE --max-age-hours 26 --notify   # elsewhere: warn when a report is missing
    python3 hikae.py kagi    [--config FILE] --from ADDR   # the line to put in root's authorized_keys on each machine
    python3 hikae.py uketoru --out DIR --token-file FILE [--port 8430]   # receive the reports over HTTP

Copies go to <dest>/<YYYY-MM-DD>/<machine>/<the same path>; a file that has
not changed since an earlier day is a hard link to it. A day is built under
<dest>/.incomplete-<day> and renamed when done, with kiroku.json in it (what
was declared, what was copied, what went wrong). The result is also written
to the status file, sent to report_url, and, when anything went wrong, given
to notify_command. The guide is kanri/hikae.md.
"""
import argparse
import datetime
import fcntl
import glob
import hmac
import http.server
import json
import os
import re
import shlex
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import tomllib
import urllib.request

DECLARE_DIRS = ["/etc/hikae.d/", "/home/*/.config/hikae.d/"]
DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")
NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")
DEFAULTS = {
    "dest": "/srv/hikae",
    "keep_days": 60,
    "min_free_pct": 10,
    "ssh_key": "/root/.ssh/hikae",
    "known_hosts": "/etc/hikae/known_hosts",
    "status": "/var/lib/hikae/status.json",
    "link_days": 3,
    "report_url": "",
    "report_token_file": "",
    "notify_command": [],
}
VANISHED = 24  # rsync: some files vanished while copying; something is always running, so not a failure


def load_config(path):
    cfg = dict(DEFAULTS)
    if path and os.path.exists(path):
        with open(path, "rb") as f:
            cfg.update(tomllib.load(f))
    elif path:
        sys.exit(f"設定のファイルがありません: {path}")
    for m in cfg.get("machine", []):
        if not NAME.match(m.get("name", "")) or not m.get("address"):
            sys.exit(f"machine には name(英数字)と address が要ります: {m}")
        m.setdefault("user", "root")
    return cfg


# ---------- declarations ----------

def parse_declaration(where, text):
    """Returns (items, errors). where is the declaration's path on its machine."""
    owner = os.path.splitext(os.path.basename(where))[0]
    home = re.match(r"^/home/([^/]+)/\.config/hikae\.d/", where)
    items, errors = [], []
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("- "):
            if not items:
                errors.append(f"{where}:{n}: 外す物の上に、場所がありません")
            else:
                items[-1]["exclude"].append(line[2:].strip())
            continue
        path = line.rstrip("/") or "/"
        if not path.startswith("/") or os.path.normpath(path) != path or path == "/":
            errors.append(f"{where}:{n}: 場所は / から始まる形で、/ そのものと .. は使えません: {line}")
            continue
        if home and not (path == f"/home/{home.group(1)}" or path.startswith(f"/home/{home.group(1)}/")):
            errors.append(f"{where}:{n}: /home/{home.group(1)} の中の宣言は、その中の場所だけです: {line}")
            continue
        items.append({"owner": owner, "path": path, "exclude": [], "declared_in": where})
    return items, errors


def read_declarations(root):
    """Reads the declaration files fetched into root (a copy of the machine's tree)."""
    items, errors, files = [], [], []
    for d in DECLARE_DIRS:
        for p in sorted(glob.glob(os.path.join(root, d.lstrip("/"), "*.txt"))):
            where = "/" + os.path.relpath(p, root)
            files.append(where)
            with open(p, encoding="utf-8", errors="replace") as f:
                i, e = parse_declaration(where, f.read())
            items += i
            errors += e
    return items, errors, files


# ---------- rsync ----------

def ssh_command(cfg):
    return shlex.join(["ssh", "-i", cfg["ssh_key"], "-o", "IdentitiesOnly=yes", "-o", "BatchMode=yes",
                       "-o", "StrictHostKeyChecking=yes", "-o", f"UserKnownHostsFile={cfg['known_hosts']}",
                       "-o", "ConnectTimeout=20", "-o", "ServerAliveInterval=30"])


def rsync(cfg, args, capture_stdout=False):
    cmd = [cfg.get("rsync", "rsync"), "-e", cfg.get("ssh", ssh_command(cfg))] + args
    r = subprocess.run(cmd, stdout=subprocess.PIPE if capture_stdout else subprocess.DEVNULL,
                       stderr=subprocess.PIPE, text=True, errors="replace")
    lines = [s for s in r.stderr.strip().splitlines()  # the protocol's own follow-up lines hide the reason
             if not s.startswith(("rsync: connection unexpectedly closed", "rsync error: error in rsync protocol"))]
    tail = "\n".join(lines[-5:]) or r.stderr.strip()
    return r.returncode, tail, r.stdout if capture_stdout else ""


def explain(tail, machine):
    """A hint for the common failures, so the reason can be seen from outside."""
    if "Host key verification failed" in tail or "No ED25519 host key is known" in tail:
        return (f"{machine['name']} の機械の鍵が known_hosts にありません。{machine['address']} の画面で "
                "`ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub` を打って出る指紋と、この機械で "
                f"`ssh-keyscan -t ed25519 {machine['address']} | ssh-keygen -lf -` の指紋が同じなら、"
                "ssh-keyscan の 1 行を known_hosts に足します")
    if "Permission denied" in tail:
        return f"{machine['name']} の root の authorized_keys に、取りに行く鍵がありません(hikae.py kagi の 1 行)"
    if "Connection timed out" in tail or "No route to host" in tail or "Connection refused" in tail:
        return f"{machine['address']} の 22 番に届きません(番地、防火壁、sshd)"
    return ""


def remote(machine, path):
    return f"{machine['user']}@{machine['address']}:{path}"


def fetch_declarations(cfg, machine, into, link=()):
    """Copies the declaration files of a machine into `into`, keeping their paths."""
    filters = ["--include=/etc/", "--include=/etc/hikae.d/", "--include=/etc/hikae.d/*.txt",
               "--include=/home/", "--include=/home/*/", "--include=/home/*/.config/",
               "--include=/home/*/.config/hikae.d/", "--include=/home/*/.config/hikae.d/*.txt", "--exclude=*"]
    os.makedirs(into, exist_ok=True)
    return rsync(cfg, ["-rtm", "--delete"] + [f"--link-dest={p}" for p in link] + filters
                 + [remote(machine, "/"), into.rstrip("/") + "/"])


def excludes(item):
    """Patterns are written relative to the declared path; rsync anchors them at its parent."""
    base = os.path.basename(item["path"])
    return [f"--exclude=/{base}{p}" if p.startswith("/") else f"--exclude={p}" for p in item["exclude"]]


# ---------- checks after copying ----------

def is_sqlite(p):
    try:
        with open(p, "rb") as f:
            return f.read(16) == b"SQLite format 3\x00"
    except OSError:
        return False


def check_copy(target, base):
    """Returns (problem, notes). Empty copies and broken SQLite files are problems.
    base is the machine's folder in the day, so paths are shown as on the machine."""
    if not os.path.lexists(target):
        return "写した物がありません", []
    if os.path.isdir(target) and not os.path.islink(target):
        files = [os.path.join(d, f) for d, _, fs in os.walk(target) for f in fs]
        if not files:
            return "中身が空です(盤が繋がっていない、場所が違う、など)", []
    else:
        files = [target]
    notes = []
    for p in files:
        if os.path.islink(p) or not os.path.isfile(p) or not is_sqlite(p):
            continue
        shown = "/" + os.path.relpath(p, base)
        wal = p + "-wal"
        if os.path.exists(wal) and os.path.getsize(wal) > 0:
            notes.append(f"{shown}: 書かれている途中の写しかもしれません(-wal がある)。持つ側で .backup を取った写しを宣言します")
        if os.lstat(p).st_nlink > 1:
            continue  # unchanged since an earlier day, where it was checked
        try:
            con = sqlite3.connect(f"file:{p}?mode=ro&immutable=1", uri=True)
            ok = con.execute("PRAGMA quick_check").fetchone()[0]
            con.close()
        except sqlite3.Error as e:
            ok = str(e)
        if ok != "ok":
            return f"SQLite のファイルが壊れています: {shown}({ok})", notes
    return "", notes


def free_pct(path):
    u = shutil.disk_usage(path)
    return int(u.free * 100 / u.total)


# ---------- the nightly run ----------

def days_in(dest):
    return sorted(d for d in os.listdir(dest) if DAY.match(d) and os.path.isdir(os.path.join(dest, d)))


def prepare_work(dest, today):
    work = os.path.join(dest, f".incomplete-{today}")
    if os.path.isdir(os.path.join(dest, today)) and not os.path.exists(work):
        os.rename(os.path.join(dest, today), work)  # a second run on the same day continues the day
    for old in sorted(glob.glob(os.path.join(dest, ".incomplete-*"))):
        if old == work:
            continue
        if os.path.exists(work):
            shutil.rmtree(old)
        else:
            os.rename(old, work)  # left by a power cut: its files make today's run short
    os.makedirs(work, exist_ok=True)
    return work


def toru(cfg, today=None):
    dest = cfg["dest"]
    os.makedirs(dest, mode=0o700, exist_ok=True)
    lock = open(os.path.join(dest, ".lock"), "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        sys.exit("ほかの toru が動いています")
    today = today or datetime.date.today().isoformat()
    started = datetime.datetime.now().astimezone()
    record = {"day": today, "started": started.isoformat(timespec="seconds"), "machines": [], "problems": [], "notes": []}
    if free_pct(dest) < cfg["min_free_pct"]:
        record["problems"].append(f"写し先の空きが {free_pct(dest)}% しかありません")
        return finish(cfg, record, None)
    work = prepare_work(dest, today)
    earlier = [d for d in reversed(days_in(dest)) if d != today][: cfg["link_days"]]
    for m in cfg.get("machine", []):
        mrec = {"name": m["name"], "declarations": [], "items": []}
        record["machines"].append(mrec)
        base = os.path.join(work, m["name"])
        rc, tail, _ = fetch_declarations(cfg, m, base, [os.path.join(dest, d, m["name"]) for d in earlier
                                                         if os.path.isdir(os.path.join(dest, d, m["name"]))])
        if rc not in (0, VANISHED):
            hint = explain(tail, m)
            record["problems"].append(f"{m['name']}: 宣言を読めません(rsync {rc}){' ' + hint if hint else ''}\n{tail}")
            continue
        items, errors, files = read_declarations(base)
        mrec["declarations"] = files
        record["problems"] += [f"{m['name']}: {e}" for e in errors]
        if not files:
            record["notes"].append(f"{m['name']}: 宣言がありません(写す物を決めた担当がいない)")
        for it in items:
            irec = {"owner": it["owner"], "path": it["path"], "declared_in": it["declared_in"], "result": "ok"}
            mrec["items"].append(irec)
            if free_pct(dest) < cfg["min_free_pct"]:
                irec["result"] = "空きがありません"
                record["problems"].append(f"{m['name']}:{it['path']}: 写し先の空きが {free_pct(dest)}% しかありません")
                continue
            parent = os.path.dirname(it["path"])
            into = os.path.join(base, parent.lstrip("/"))
            os.makedirs(into, exist_ok=True)
            link = [os.path.join(dest, d, m["name"], parent.lstrip("/")) for d in earlier]
            link = [p for p in link if os.path.isdir(p)]
            rc, tail, _ = rsync(cfg, ["-aHAX", "--numeric-ids", "--delete"] + [f"--link-dest={p}" for p in link]
                                + excludes(it) + [remote(m, it["path"]), into.rstrip("/") + "/"])
            problem = ""
            if rc not in (0, VANISHED):
                problem = f"rsync {rc}: {tail}"
            else:
                problem, notes = check_copy(os.path.join(into, os.path.basename(it["path"])), base)
                record["notes"] += [f"{m['name']}: {n}" for n in notes]
            if problem:
                irec["result"] = problem
                record["problems"].append(f"{m['name']}:{it['path']}({it['owner']}): {problem}")
    record["finished"] = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    record["ok"] = not record["problems"]
    with open(os.path.join(work, "kiroku.json"), "w", encoding="utf-8") as f:
        json.dump(record, f, ensure_ascii=False, indent=1)
    final = os.path.join(dest, today)
    if os.path.exists(final):
        shutil.rmtree(final)
    os.rename(work, final)
    if record["ok"]:
        prune(dest, cfg["keep_days"], today)
    return finish(cfg, record, dest)


def prune(dest, keep_days, today):
    """Only after a good day, and never the newest day."""
    limit = datetime.date.fromisoformat(today) - datetime.timedelta(days=keep_days)
    for d in days_in(dest)[:-1]:
        if datetime.date.fromisoformat(d) < limit:
            shutil.rmtree(os.path.join(dest, d))


def finish(cfg, record, dest):
    record.setdefault("finished", datetime.datetime.now().astimezone().isoformat(timespec="seconds"))
    record["ok"] = not record["problems"]
    if dest:
        record["days_kept"] = len(days_in(dest))
        record["free_pct"] = free_pct(dest)
    os.makedirs(os.path.dirname(cfg["status"]), exist_ok=True)
    tmp = cfg["status"] + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(record, f, ensure_ascii=False, indent=1)
    os.chmod(tmp, 0o644)
    os.replace(tmp, cfg["status"])
    text = summary(record)
    print(text)
    report(cfg, record)
    if not record["ok"]:
        notify(cfg, text)
    return 0 if record["ok"] else 1


def summary(record, stale=""):
    head = "OK" if record.get("ok") and not stale else "NG"
    lines = [f"控え {head} {record.get('day', '?')}(終わり {record.get('finished', '?')})"]
    if stale:
        lines.append(stale)
    for m in record.get("machines", []):
        n_ok = sum(1 for i in m["items"] if i["result"] == "ok")
        lines.append(f"  {m['name']}: 宣言 {len(m['declarations'])}、写した場所 {n_ok}/{len(m['items'])}")
    if "days_kept" in record:
        lines.append(f"  日数 {record['days_kept']}、空き {record['free_pct']}%")
    lines += ["  問題: " + p for p in record.get("problems", [])]
    lines += ["  注意: " + n for n in record.get("notes", [])]
    return "\n".join(lines)


def report(cfg, record):
    if not cfg.get("report_url"):
        return
    headers = {"Content-Type": "application/json", "User-Agent": "hikae"}
    if cfg.get("report_token_file"):
        with open(cfg["report_token_file"]) as f:
            headers["Authorization"] = "Bearer " + f.read().strip()
    req = urllib.request.Request(cfg["report_url"], data=json.dumps(record, ensure_ascii=False).encode(),
                                 headers=headers, method="POST")
    try:
        urllib.request.urlopen(req, timeout=30).read()
    except Exception as e:  # the backup itself is done; a report that cannot be sent is shown, not fatal
        print(f"報告を送れませんでした({cfg['report_url']}): {e}", file=sys.stderr)


def notify(cfg, text):
    cmd = cfg.get("notify_command") or []
    if not cmd:
        return
    sys.stdout.flush()
    try:
        subprocess.run(cmd, input=text, text=True, timeout=60, check=True)
    except Exception as e:
        print(f"知らせを出せませんでした({cmd[0]}): {e}", file=sys.stderr)


# ---------- trying it, before anything is narrowed ----------

def tameshi(cfg):
    if not cfg.get("machine"):
        print("設定に [[machine]] がありません")
        return 1
    for f in (cfg["ssh_key"], cfg["known_hosts"]):
        if not os.path.exists(f):
            print(f"ありません: {f}")
    bad = 0
    for m in cfg["machine"]:
        print(f"== {m['name']}({m['address']})")
        with tempfile.TemporaryDirectory() as tmp:
            rc, tail, _ = fetch_declarations(cfg, m, tmp)
            if rc not in (0, VANISHED):
                bad += 1
                print(f"  入れません(rsync {rc})\n  {tail}")
                hint = explain(tail, m)
                if hint:
                    print("  " + hint)
                continue
            items, errors, files = read_declarations(tmp)
            print(f"  入れました。宣言 {len(files)}: {', '.join(files) or 'なし'}")
            for e in errors:
                bad += 1
                print("  宣言の誤り: " + e)
            for it in items:
                empty = os.path.join(tmp, "empty")
                os.makedirs(empty, exist_ok=True)
                rc, tail, out = rsync(cfg, ["-aHAXn", "--stats", "--numeric-ids"] + excludes(it)
                                      + [remote(m, it["path"]), empty + "/"], capture_stdout=True)
                size = re.search(r"Total file size: ([\d,.]+)", out)
                count = re.search(r"Number of files: ([\d,.]+)", out)
                if rc not in (0, VANISHED):
                    bad += 1
                    print(f"  {it['path']}({it['owner']}): 読めません(rsync {rc}) {tail}")
                else:
                    print(f"  {it['path']}({it['owner']}): {count.group(1) if count else '?'} 個、"
                          f"{size.group(1) if size else '?'} バイト")
    dest = cfg["dest"]
    if os.path.isdir(dest):
        print(f"写し先 {dest}: 空き {free_pct(dest)}%")
    else:
        print(f"写し先 {dest} はまだありません(toru が作ります)")
    return 1 if bad else 0


# ---------- looking at the result ----------

def miru(cfg, status, max_age_hours, do_notify):
    try:
        with open(status, encoding="utf-8") as f:
            record = json.load(f)
    except (OSError, ValueError) as e:
        record, stale = {}, f"結果がありません({status}: {e})"
    else:
        stale = ""
    if record and max_age_hours:
        try:
            end = datetime.datetime.fromisoformat(record["finished"])
            age = (datetime.datetime.now().astimezone() - end).total_seconds() / 3600
            if age > max_age_hours:
                stale = f"最後の結果は {age:.0f} 時間前です(控えが止まっているかもしれません)"
        except (KeyError, ValueError):
            stale = "結果に終わった時刻がありません"
    text = summary(record, stale)
    print(text)
    dest = cfg.get("dest")
    if dest and os.path.isdir(dest) and status == cfg.get("status"):
        for d in days_in(dest)[-7:]:
            k = os.path.join(dest, d, "kiroku.json")
            try:
                with open(k, encoding="utf-8") as f:
                    mark = "そろった" if json.load(f).get("ok") else "欠けあり"
            except (OSError, ValueError):
                mark = "記録なし"
            print(f"  {d}: {mark}")
    ok = record.get("ok") and not stale
    if not ok and do_notify:
        notify(cfg, text)
    return 0 if ok else 2


# ---------- the key line for the machines ----------

def kagi(cfg, src):
    pub = cfg["ssh_key"] + ".pub"
    if not os.path.exists(pub):
        print(f"鍵がありません。作るときは: ssh-keygen -t ecdsa -b 384 -N '' -C hikae -f {cfg['ssh_key']}")
        return 1
    typ, blob = open(pub).read().split()[:2]
    print("各機械の root の ~/.ssh/authorized_keys に置く 1 行(公開してよい値):")
    print(f'command="/usr/bin/rrsync -ro /",restrict,from="{src}" {typ} {blob} hikae')
    print("各機械の sshd には PermitRootLogin forced-commands-only を置きます(kanri/hikae.md)。指紋:", flush=True)
    subprocess.run(["ssh-keygen", "-lf", pub])
    return 0


# ---------- receiving the reports ----------

def uketoru(out, token_file, host, port):
    with open(token_file) as f:
        token = f.read().strip()
    os.makedirs(out, exist_ok=True)

    class Handler(http.server.BaseHTTPRequestHandler):
        def allowed(self):
            got = self.headers.get("Authorization", "")
            return hmac.compare_digest(got.encode(), f"Bearer {token}".encode())

        def answer(self, code, body=b""):
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            if not self.allowed():
                return self.answer(403)
            n = int(self.headers.get("Content-Length") or 0)
            if n <= 0 or n > 1_000_000:
                return self.answer(413)
            try:
                record = json.loads(self.rfile.read(n))
                day = record["day"] if DAY.match(str(record.get("day", ""))) else None
            except (ValueError, KeyError):
                return self.answer(400)
            data = json.dumps(record, ensure_ascii=False, indent=1)
            for name in ["status.json"] + ([f"{day}.json"] if day else []):
                with open(os.path.join(out, name + ".tmp"), "w", encoding="utf-8") as f:
                    f.write(data)
                os.replace(os.path.join(out, name + ".tmp"), os.path.join(out, name))
            self.answer(200, b'{"ok":true}')

        def do_GET(self):
            if not self.allowed():
                return self.answer(403)
            try:
                with open(os.path.join(out, "status.json"), "rb") as f:
                    self.answer(200, f.read())
            except OSError:
                self.answer(404)

        def log_message(self, *a):
            pass

    print(f"報告を {host}:{port} で受け、{out} に書きます")
    http.server.ThreadingHTTPServer((host, port), Handler).serve_forever()


def main():
    ap = argparse.ArgumentParser(description="控えの機械が、ほかの機械から読むだけで取りに行く、夜ごとの控え")
    ap.add_argument("--config", default="/etc/hikae/hikae.toml", help="設定のファイル(TOML)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("tameshi", help="入れるか、宣言、写す量を見る。写さない")
    t = sub.add_parser("toru", help="夜ごとの控え")
    t.add_argument("--day", help="日付(試しに使う)")
    m = sub.add_parser("miru", help="最後の結果と、取ってある日")
    m.add_argument("--status", help="結果のファイル(既定は設定の status)")
    m.add_argument("--max-age-hours", type=float, default=0, help="これより古い結果は、止まっていると見る")
    m.add_argument("--notify", action="store_true", help="NG か古いときに notify_command を動かす")
    k = sub.add_parser("kagi", help="各機械の authorized_keys に置く 1 行")
    k.add_argument("--from", dest="src", required=True, help="この控えの機械の番地")
    u = sub.add_parser("uketoru", help="報告を HTTP で受ける")
    u.add_argument("--out", required=True)
    u.add_argument("--token-file", required=True)
    u.add_argument("--host", default="127.0.0.1")
    u.add_argument("--port", type=int, default=8430)
    a = ap.parse_args()
    if a.cmd == "uketoru":
        return uketoru(a.out, a.token_file, a.host, a.port)
    cfg = load_config(a.config if a.cmd != "miru" or os.path.exists(a.config) else None)
    if a.cmd == "tameshi":
        return tameshi(cfg)
    if a.cmd == "toru":
        return toru(cfg, a.day)
    if a.cmd == "miru":
        return miru(cfg, a.status or cfg["status"], a.max_age_hours, a.notify)
    if a.cmd == "kagi":
        return kagi(cfg, a.src)


if __name__ == "__main__":
    sys.exit(main())
