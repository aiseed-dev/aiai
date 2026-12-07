#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Nightly backups, pulled read-only by a backup machine from the others.
Only the standard library, rsync and ssh are used. The guide, which starts
from what backup software is for, is kanri/hikae/README.md.

A backup is there to put things back when the original is gone:

- It is checked by putting back: `kurabe` restores the latest day into a
  scratch folder and compares it with the machine it came from.
- It is not lost with the original: the backup machine logs in to each
  machine with a key tied to `rrsync -ro /` (read only), so a machine that
  is broken into cannot reach or delete the backups; `utsusu` copies the
  days to a disk kept in another place.
- It goes back in time: one folder a day, every day for two weeks, one a
  week up to two months, one a month after that. On btrfs each day is a
  read-only snapshot of one tree written in place, so a large file that
  changes a little shares the rest; elsewhere an unchanged file is a hard
  link to the day before.
- It runs unwatched and tells when it stops: each run writes a status file
  and can send it to report_url (tools/hikae_uketoru.py receives it); on a
  failure notify_command runs; `miru --max-age-hours` notices a silent stop.
- It opens on the worst day: the copies are plain files on an unencrypted
  disk, in the same paths as on the machine, with SHA256SUMS that
  `sha256sum -c` checks; nothing here is needed to put them back.
- The copies are sound: an empty copy or a broken SQLite file is a failure,
  and kiroku.json marks whether the day is complete; `kensa` reads the whole
  disk monthly. When the backup disk is not mounted, nothing is copied, so
  the system disk is never filled.
- Only what cannot be made again is copied, and the list is not here:
  whoever owns the data declares its places on the machine that holds it,
      /etc/hikae.d/<who>.txt                    any place on the machine
      /home/<user>/.config/hikae.d/<who>.txt    places under /home/<user> only
  one absolute path a line; "- pattern" under a path leaves it out; "#" is a note.
- It is small enough to read, as it can read everything.

    python3 hikae.py tameshi        # try: connect, read the declarations, measure; copies nothing
    python3 hikae.py toru           # the nightly run (as root, from a systemd timer)
    python3 hikae.py kurabe [--day D] [--machine M] [--path P]   # put a day back into a scratch folder and compare it with the machines
    python3 hikae.py modosu --machine M --path P --to DIR [--day D]   # put a place back into a folder
    python3 hikae.py miru [--dir DIR] [--max-age-hours 26] [--notify]  # the last results
    python3 hikae.py kensa              # read the whole disk: btrfs scrub, or sha256sum -c of every day (monthly)
    python3 hikae.py utsusu --to DIR    # copy the days to a disk kept in another place
    python3 hikae.py kagi --from ADDR   # the line for root's authorized_keys on each machine
"""
import argparse
import datetime
import fcntl
import glob
import hashlib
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
    "daily_days": 14,      # every day for two weeks,
    "weekly_days": 60,     # then one a week up to two months,
    "monthly_days": 400,   # then one a month
    "min_free_pct": 10,
    "ssh_key": "/root/.ssh/hikae",
    "known_hosts": "/etc/hikae/known_hosts",
    "status_dir": "/var/lib/hikae",
    "link_days": 3,
    "layout": "auto",      # "btrfs" (snapshots), "hardlink", or "auto" (btrfs when dest is on btrfs)
    "require_mount": True,  # dest must be a disk of its own; when it is not mounted, nothing is copied
    "btrfs": "btrfs",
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


def check_copy(target, base, before):
    """Returns (problem, notes). Empty copies and broken SQLite files are problems.
    base is the machine's folder in the day, so paths are shown as on the machine;
    before is the same folder in the last day, where unchanged files were checked."""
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
        if before and same_stat(p, os.path.join(before, os.path.relpath(p, base))):
            continue  # unchanged since the last day, where it was checked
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


def new_record(kind, day=None):
    return {"kind": kind, "day": day or datetime.date.today().isoformat(),
            "started": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
            "machines": [], "problems": [], "notes": []}


def fs_type(path):
    r = subprocess.run(["stat", "-f", "-c", "%T", path], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    return r.stdout.strip()


def disk_problem(cfg, path):
    """A copy must not land on the system disk when the backup disk is missing or broken."""
    if cfg["require_mount"] and not os.path.ismount(path):
        return f"{path} に盤がつながっていません(マウントされていない)。OS の盤を埋めないよう、写しません"
    if cfg["layout"] == "btrfs" and fs_type(path) != "btrfs":
        return f"{path} が btrfs ではありません({fs_type(path) or '見えない'})。写しません"
    return ""


def toru(cfg, today=None):
    dest = cfg["dest"]
    record = new_record("toru", today)
    today = record["day"]
    problem = disk_problem(cfg, dest)
    if problem:
        record["problems"].append(problem)
        return finish(cfg, record, None)
    os.makedirs(dest, mode=0o700, exist_ok=True)
    lock = open(os.path.join(dest, ".lock"), "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        sys.exit("ほかの toru が動いています")
    if free_pct(dest) < cfg["min_free_pct"]:
        record["problems"].append(f"写し先の空きが {free_pct(dest)}% しかありません")
        return finish(cfg, record, None)
    snap = uses_btrfs(cfg)
    last = days_in(dest)[-1] if days_in(dest) else None
    if snap:  # one live tree, written in place; each night becomes a read-only snapshot
        work = os.path.join(dest, ".ima")
        if not os.path.isdir(work):
            subprocess.run([cfg["btrfs"], "subvolume", "create", work], check=True, stdout=subprocess.DEVNULL)
        earlier, extra = [], ["--inplace", "--no-whole-file"]
    else:  # a new tree each night; unchanged files are hard links to the earlier days
        work = prepare_work(dest, today)
        earlier, extra = [d for d in reversed(days_in(dest)) if d != today][: cfg["link_days"]], []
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
            irec = {"owner": it["owner"], "path": it["path"], "exclude": it["exclude"],
                    "declared_in": it["declared_in"], "result": "ok"}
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
            rc, tail, _ = rsync(cfg, ["-aHAX", "--numeric-ids", "--delete"] + extra + [f"--link-dest={p}" for p in link]
                                + excludes(it) + [remote(m, it["path"]), into.rstrip("/") + "/"])
            problem = ""
            if rc not in (0, VANISHED):
                problem = f"rsync {rc}: {tail}"
            else:
                problem, notes = check_copy(os.path.join(into, os.path.basename(it["path"])), base,
                                            os.path.join(dest, last, m["name"]) if last else None)
                record["notes"] += [f"{m['name']}: {n}" for n in notes]
            if problem:
                irec["result"] = problem
                record["problems"].append(f"{m['name']}:{it['path']}({it['owner']}): {problem}")
    write_sums(work, os.path.join(dest, last) if last else None)
    record["finished"] = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    record["ok"] = not record["problems"]
    with open(os.path.join(work, "kiroku.json"), "w", encoding="utf-8") as f:
        json.dump(record, f, ensure_ascii=False, indent=1)
    final = os.path.join(dest, today)
    if os.path.exists(final):
        remove_day(cfg, final, snap)
    if snap:
        subprocess.run([cfg["btrfs"], "subvolume", "snapshot", "-r", work, final], check=True, stdout=subprocess.DEVNULL)
    else:
        os.rename(work, final)
    if record["ok"]:
        for d in sorted(set(days_in(dest)) - days_to_keep(days_in(dest), today, cfg)):
            remove_day(cfg, os.path.join(dest, d), snap)
    return finish(cfg, record, dest)


def sums_line(digest, rel):
    if "\\" in rel or "\n" in rel:  # the escaping sha256sum -c reads
        return "\\" + digest + "  " + rel.replace("\\", "\\\\").replace("\n", "\\n") + "\n"
    return f"{digest}  {rel}\n"


def same_stat(a, b):
    """The test rsync itself uses: the same size and modification time."""
    try:
        x, y = os.lstat(a), os.lstat(b)
    except OSError:
        return False
    return x.st_size == y.st_size and x.st_mtime_ns == y.st_mtime_ns


def write_sums(day, before):
    """SHA256SUMS for every file of the day, so `sha256sum -c SHA256SUMS` checks it
    without this program. A file unchanged since the day before takes its sum from there."""
    known = {}
    if before and os.path.exists(os.path.join(before, "SHA256SUMS")):
        with open(os.path.join(before, "SHA256SUMS"), encoding="utf-8", errors="surrogateescape") as f:
            for line in f:
                if not line.startswith("\\") and "  " in line:
                    digest, rel = line.rstrip("\n").split("  ", 1)
                    known[rel] = digest
    with open(os.path.join(day, "SHA256SUMS.tmp"), "w", encoding="utf-8", errors="surrogateescape") as out:
        for d, dirs, files in os.walk(day):
            dirs.sort()
            for name in sorted(files):
                p = os.path.join(d, name)
                rel = os.path.relpath(p, day)
                if d == day and name in ("SHA256SUMS.tmp", "SHA256SUMS", "kiroku.json") or os.path.islink(p):
                    continue
                digest = known.get(rel)
                if digest is None or not same_stat(p, os.path.join(before, rel)):
                    h = hashlib.sha256()
                    with open(p, "rb") as f:
                        for chunk in iter(lambda: f.read(1 << 20), b""):
                            h.update(chunk)
                    digest = h.hexdigest()
                out.write(sums_line(digest, rel))
    os.replace(os.path.join(day, "SHA256SUMS.tmp"), os.path.join(day, "SHA256SUMS"))


def uses_btrfs(cfg):
    if cfg["layout"] != "auto":
        return cfg["layout"] == "btrfs"
    return fs_type(cfg["dest"]) == "btrfs"


def days_to_keep(days, today, cfg):
    """Every day for daily_days, the newest of each week up to weekly_days, the newest of
    each month up to monthly_days; and always the newest day. Run only after a good night."""
    t = datetime.date.fromisoformat(today)
    keep, weeks, months = set(days[-1:]), {}, {}
    for d in days:
        day = datetime.date.fromisoformat(d)
        age = (t - day).days
        if age < cfg["daily_days"]:
            keep.add(d)
        elif age < cfg["weekly_days"]:
            weeks[day.isocalendar()[:2]] = d
        elif age < cfg["monthly_days"]:
            months[(day.year, day.month)] = d
    return keep | set(weeks.values()) | set(months.values())


def remove_day(cfg, path, snap):
    if snap:
        subprocess.run([cfg["btrfs"], "subvolume", "delete", path], check=True, stdout=subprocess.DEVNULL)
    else:
        shutil.rmtree(path)


def finish(cfg, record, dest):
    """Writes <status_dir>/<kind>.json, prints, reports, and on a failure notifies."""
    record.setdefault("finished", datetime.datetime.now().astimezone().isoformat(timespec="seconds"))
    record["ok"] = not record["problems"]
    if dest:
        record["days_kept"] = len(days_in(dest))
        record["free_pct"] = free_pct(dest)
    os.makedirs(cfg["status_dir"], exist_ok=True)
    path = os.path.join(cfg["status_dir"], record["kind"] + ".json")
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(record, f, ensure_ascii=False, indent=1)
    os.chmod(path + ".tmp", 0o644)
    os.replace(path + ".tmp", path)
    text = summary(record)
    print(text)
    report(cfg, record)
    if not record["ok"]:
        notify(cfg, text)
    return 0 if record["ok"] else 1


def summary(record, stale=""):
    head = "OK" if record.get("ok") and not stale else "NG"
    what = {"kurabe": "戻して比べた", "kensa": "盤を調べた"}.get(record.get("kind"), "控え")
    lines = [f"{what} {head} {record.get('day', '?')}(終わり {record.get('finished', '?')})"]
    if stale:
        lines.append(stale)
    for m in record.get("machines", []):
        n_ok = sum(1 for i in m["items"] if i["result"] == "ok")
        if record.get("kind") == "kurabe":
            lines.append(f"  {m['name']}: 元と合った場所 {n_ok}/{len(m['items'])}")
        else:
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


# ---------- putting back, and checking by putting back ----------

def modosu(dest, day, machine, path, to):
    """Puts one place of a day back into the folder `to` (never onto the machine:
    the key there is read only). The same as plain rsync from the day's folder."""
    src = os.path.join(dest, day, machine, path.strip("/"))
    if not os.path.lexists(src):
        return 1, f"{day} の {machine} に {path} はありません"
    os.makedirs(to, exist_ok=True)
    r = subprocess.run(["rsync", "-aHAX", "--numeric-ids", src, to.rstrip("/") + "/"],
                       stderr=subprocess.PIPE, text=True, errors="replace")
    return r.returncode, r.stderr.strip()


def latest_good_day(dest):
    for d in reversed(days_in(dest)):
        try:
            with open(os.path.join(dest, d, "kiroku.json"), encoding="utf-8") as f:
                if json.load(f).get("ok"):
                    return d
        except (OSError, ValueError):
            pass
    return None


def kurabe(cfg, day=None, only_machine=None, only_path=None):
    """Restores each place of a complete day into a scratch folder, checks the day with
    sha256sum -c, and compares the restored files with the machine they came from.
    A file that differs and was changed on the machine after that night is not a problem."""
    dest = cfg["dest"]
    problem = disk_problem(cfg, dest)
    day = day or (None if problem else latest_good_day(dest))
    record = new_record("kurabe", day)
    if problem or not day:
        record["problems"].append(problem or "そろった日がありません")
        return finish(cfg, record, None)
    with open(os.path.join(dest, day, "kiroku.json"), encoding="utf-8") as f:
        night = json.load(f)
    since = datetime.datetime.fromisoformat(night["started"])
    r = subprocess.run(["sha256sum", "--quiet", "--strict", "-c", "SHA256SUMS"], cwd=os.path.join(dest, day),
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    if r.returncode:
        record["problems"].append(f"{day} の SHA256SUMS と合いません: " + " ".join(r.stdout.split("\n")[:5]))
    machines = {m["name"]: m for m in cfg.get("machine", [])}
    scratch = os.path.join(dest, ".kurabe")
    shutil.rmtree(scratch, ignore_errors=True)
    for mrec in night["machines"]:
        m = machines.get(mrec["name"])
        out = {"name": mrec["name"], "declarations": mrec["declarations"], "items": []}
        record["machines"].append(out)
        for it in mrec["items"]:
            if it["result"] != "ok" or not m or (only_machine and mrec["name"] != only_machine) \
                    or (only_path and it["path"] != only_path.rstrip("/")):
                continue
            it.setdefault("exclude", [])
            irec = {"owner": it["owner"], "path": it["path"], "result": "ok"}
            out["items"].append(irec)
            into = os.path.join(scratch, mrec["name"], os.path.dirname(it["path"]).lstrip("/"))
            rc, err = modosu(dest, day, mrec["name"], it["path"], into)
            if rc:
                irec["result"] = f"戻せません: {err}"
            else:
                irec["result"], notes, irec["differ"] = compare(cfg, m, it, into, since)
                record["notes"] += [f"{mrec['name']}:{it['path']}: {n}" for n in notes]
            if irec["result"] != "ok":
                record["problems"].append(f"{mrec['name']}:{it['path']}({it['owner']}): {irec['result']}")
            shutil.rmtree(os.path.join(scratch, mrec["name"]), ignore_errors=True)
    shutil.rmtree(scratch, ignore_errors=True)
    return finish(cfg, record, None)


def compare(cfg, machine, item, restored_parent, since):
    """rsync --checksum, dry run: lists the files whose content differs from the machine."""
    rc, tail, out = rsync(cfg, ["-rcn", "--delete", "--out-format=%i|%M|%n"] + excludes(item)
                          + [remote(machine, item["path"]), restored_parent.rstrip("/") + "/"], capture_stdout=True)
    if rc not in (0, VANISHED):
        return f"元と比べられません(rsync {rc}): {tail}", [], []
    wrong, later, gone, new_old = [], 0, 0, []
    for line in out.splitlines():
        flags, mtime, name = (line.split("|", 2) + ["", ""])[:3]
        if flags.startswith("*deleting"):
            gone += 1
            continue
        if not flags.startswith(">f"):
            continue
        try:
            changed = datetime.datetime.strptime(mtime, "%Y/%m/%d-%H:%M:%S").astimezone()
        except ValueError:
            changed = None
        if changed and changed >= since:
            later += 1
        elif "+++++++++" in flags:
            new_old.append(name)
        else:
            wrong.append(name)
    notes = []
    if later or gone:
        notes.append(f"その夜の後に替わった {later}、消えた {gone}")
    if new_old:
        notes.append(f"控えに無く、日付がその夜より前の物 {len(new_old)}(例: {new_old[0]})")
    if wrong:
        return f"戻した物が元と違います {len(wrong)}(例: {', '.join(wrong[:3])})", notes, wrong[:500]
    return "ok", notes, []


# ---------- the copy kept in another place ----------

def utsusu(cfg, to):
    """Copies the days to a disk that is kept elsewhere (fire, theft), keeping the
    sharing between days: btrfs send/receive of the snapshots, or rsync -H of the tree.
    The same days are kept there as here."""
    dest = cfg["dest"]
    problem = disk_problem(cfg, dest)
    if problem:
        return 1, problem
    disk = to
    while not os.path.exists(disk):
        disk = os.path.dirname(disk)
    if os.stat(disk).st_dev in (os.stat("/").st_dev, os.stat(dest).st_dev):
        return 1, f"{to} は、別の盤の上にありません(つないで mount してから)"
    snap = uses_btrfs(cfg)
    if snap and fs_type(disk) != "btrfs":
        return 1, f"{to} の盤が btrfs ではありません"
    days = days_in(dest)
    os.makedirs(to, exist_ok=True)
    if snap:
        have, parent = set(days_in(to)), None
        for d in days:
            if d not in have:
                send = subprocess.Popen([cfg["btrfs"], "send", "-q"] + (["-p", os.path.join(dest, parent)] if parent else [])
                                        + [os.path.join(dest, d)], stdout=subprocess.PIPE)
                got = subprocess.run([cfg["btrfs"], "receive", to], stdin=send.stdout, stdout=subprocess.DEVNULL)
                send.stdout.close()
                if send.wait() or got.returncode:
                    return 1, f"{d} を写せませんでした(btrfs send/receive)"
            parent = d
    else:
        r = subprocess.run(["rsync", "-aHAX", "--numeric-ids", "--delete", "--exclude=/.*", dest.rstrip("/") + "/",
                            to.rstrip("/") + "/"], stderr=subprocess.PIPE, text=True, errors="replace")
        if r.returncode:
            return 1, r.stderr.strip()
    there = days_in(to)
    for d in sorted(set(there) - days_to_keep(there, there[-1], cfg)) if there else []:
        remove_day(cfg, os.path.join(to, d), snap)
    return 0, f"{len(days_in(to))} 日分を {to} に写しました(最後の日 {days_in(to)[-1] if days_in(to) else 'なし'})"


# ---------- reading the whole disk ----------

def kensa(cfg):
    """kurabe reads only the latest day, so a block that only old days hold could rot unseen.
    On btrfs, scrub reads every block against its checksum; elsewhere every day is checked
    with sha256sum -c. Run monthly."""
    dest, record = cfg["dest"], new_record("kensa")
    problem = disk_problem(cfg, dest)
    if problem:
        record["problems"].append(problem)
        return finish(cfg, record, None)
    if uses_btrfs(cfg):
        r = subprocess.run([cfg["btrfs"], "scrub", "start", "-B", dest], stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, text=True, errors="replace")
        lines = [x.strip() for x in r.stdout.splitlines() if x.strip()]
        if r.returncode or not any("no errors found" in x for x in lines):
            record["problems"].append("btrfs scrub で誤りがありました: " + " / ".join(lines[-6:]))
        else:
            record["notes"].append("btrfs scrub: " + " / ".join(x for x in lines if x.startswith(("Total to scrub", "Duration", "Error summary"))))
    else:
        for d in days_in(dest):
            r = subprocess.run(["sha256sum", "--quiet", "--strict", "-c", "SHA256SUMS"], cwd=os.path.join(dest, d),
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
            if r.returncode:
                record["problems"].append(f"{d} の SHA256SUMS と合いません: " + " ".join(r.stdout.split("\n")[:3]))
        record["notes"].append(f"{len(days_in(dest))} 日分を sha256sum -c で確かめました")
    return finish(cfg, record, dest)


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

def load(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f), ""
    except (OSError, ValueError) as e:
        return {}, f"結果がありません({path}: {e})"


def age_hours(record):
    try:
        end = datetime.datetime.fromisoformat(record["finished"])
    except (KeyError, ValueError):
        return None
    return (datetime.datetime.now().astimezone() - end).total_seconds() / 3600


def miru(cfg, folder, max_age_hours, kurabe_max_age_days, kensa_max_age_days, do_notify):
    """Shows toru.json and kurabe.json of a folder (the status folder here, or where the
    reports are received) and, with the limits, treats a result that is too old as a stop."""
    texts, ok = [], True
    for kind, limit, what in (("toru", max_age_hours, "控え"), ("kurabe", kurabe_max_age_days * 24, "戻して比べるの"),
                              ("kensa", kensa_max_age_days * 24, "盤を調べた")):
        record, stale = load(os.path.join(folder, kind + ".json"))
        if kind != "toru" and not record and not limit:
            continue
        age = age_hours(record) if record else None
        if record and limit and (age is None or age > limit):
            stale = f"最後の{what}結果は {age or 0:.0f} 時間前です(止まっているかもしれません)"
        texts.append(summary(record, stale) if record else stale)
        ok = ok and bool(record.get("ok")) and not stale
    dest = cfg.get("dest")
    if dest and os.path.isdir(dest) and folder == cfg.get("status_dir"):
        days = []
        for d in days_in(dest)[-7:]:
            k, err = load(os.path.join(dest, d, "kiroku.json"))
            days.append(f"  {d}: {'記録なし' if err else 'そろった' if k.get('ok') else '欠けあり'}")
        texts.append("\n".join(days))
    text = "\n".join(t for t in texts if t)
    print(text)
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
    print("各機械の sshd には PermitRootLogin forced-commands-only を置きます(kanri/hikae/README.md)。指紋:", flush=True)
    subprocess.run(["ssh-keygen", "-lf", pub])
    return 0


def main():
    ap = argparse.ArgumentParser(description="控えの機械が、ほかの機械から読むだけで取りに行く、夜ごとの控え")
    ap.add_argument("--config", default="/etc/hikae/hikae.toml", help="設定のファイル(TOML)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("tameshi", help="入れるか、宣言、写す量を見る。写さない")
    t = sub.add_parser("toru", help="夜ごとの控え")
    t.add_argument("--day", help="日付(試しに使う)")
    k = sub.add_parser("kurabe", help="そろった日を戻して、元と比べる")
    k.add_argument("--day", help="日付(既定は、そろった最後の日)")
    k.add_argument("--machine", help="この機械だけ")
    k.add_argument("--path", help="この場所だけ(宣言に書いた形)")
    r = sub.add_parser("modosu", help="1 つの場所を、フォルダーに戻す")
    r.add_argument("--day", help="日付(既定は、そろった最後の日)")
    r.add_argument("--machine", required=True)
    r.add_argument("--path", required=True, help="機械の上の場所")
    r.add_argument("--to", required=True, help="戻す先のフォルダー")
    m = sub.add_parser("miru", help="最後の結果と、取ってある日")
    m.add_argument("--dir", help="結果のフォルダー(既定は設定の status_dir。報告を受ける所でも使える)")
    m.add_argument("--max-age-hours", type=float, default=0, help="控えの結果がこれより古いと、止まっていると見る")
    m.add_argument("--kurabe-max-age-days", type=float, default=0, help="戻して比べた結果がこれより古いと、止まっていると見る")
    m.add_argument("--kensa-max-age-days", type=float, default=0, help="盤を調べた結果がこれより古いと、止まっていると見る")
    m.add_argument("--notify", action="store_true", help="NG か古いときに notify_command を動かす")
    sub.add_parser("kensa", help="盤の全部を読んで確かめる(btrfs scrub か sha256sum -c)。月に 1 度")
    o = sub.add_parser("utsusu", help="別の所に置く盤に、日々を写す")
    o.add_argument("--to", required=True, help="その盤の上のフォルダー")
    g = sub.add_parser("kagi", help="各機械の authorized_keys に置く 1 行")
    g.add_argument("--from", dest="src", required=True, help="この控えの機械の番地")
    a = ap.parse_args()
    cfg = load_config(a.config if a.cmd != "miru" or os.path.exists(a.config) else None)
    if a.cmd == "tameshi":
        return tameshi(cfg)
    if a.cmd == "toru":
        return toru(cfg, a.day)
    if a.cmd == "kurabe":
        return kurabe(cfg, a.day, a.machine, a.path)
    if a.cmd == "modosu":
        problem = disk_problem(cfg, cfg["dest"])
        if problem:
            print(problem)
            return 1
        day = a.day or latest_good_day(cfg["dest"])
        rc, err = modosu(cfg["dest"], day, a.machine, a.path, a.to)
        print(err or f"{day} の {a.machine}:{a.path} を {a.to} に戻しました")
        return rc
    if a.cmd == "miru":
        return miru(cfg, a.dir or cfg["status_dir"], a.max_age_hours, a.kurabe_max_age_days, a.kensa_max_age_days, a.notify)
    if a.cmd == "kensa":
        return kensa(cfg)
    if a.cmd == "utsusu":
        rc, text = utsusu(cfg, a.to)
        print(text)
        return rc
    if a.cmd == "kagi":
        return kagi(cfg, a.src)


if __name__ == "__main__":
    sys.exit(main())
