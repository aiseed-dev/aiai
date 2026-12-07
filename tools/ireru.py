#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Installs programs written on the development machine onto this machine,
from the committed state of the git repository there, in seconds.

This machine fetches the repository's .git through the read-only key it
already has for the backups, takes the files listed in <folder>/ireru.txt
at the tip of the branch, puts each where the list says, runs the list's
"after" commands, and tells a person every time. The development machine
only says "now" and reads the result; it sends no files.

Installed as /usr/local/sbin/ireru and bound on this machine to a key of
the development machine in /root/.ssh/authorized_keys:

    command="/usr/local/sbin/ireru",restrict,from="192.0.2.5" ssh-ed25519 AAAA... ireru

Then, on the development machine:

    ssh -i ~/.ssh/ireru root@192.0.2.4 kanri/hikae                     # install or update
    ssh -i ~/.ssh/ireru root@192.0.2.4 miru kanri/hikae                # what is installed, timers, logs
    ssh -i ~/.ssh/ireru root@192.0.2.4 ugokasu kanri/hikae hikae-daily.service   # start a listed unit now

/etc/ireru.conf (key = value):

    moto = root@192.0.2.5:/home/dev/dev/aiai/.git/
    kagi = /root/.ssh/hikae
    eda = main
    shirase = /usr/local/sbin/hikae-shirase

<folder>/ireru.txt, one line each:

    kanri/hikae/kurabe.py   /usr/local/sbin/hikae-kurabe   755
    after   systemctl daemon-reload

Only the standard library, rsync and git are used.
"""
import difflib
import fcntl
import os
import re
import shlex
import subprocess
import sys

CONF = os.environ.get("IRERU_CONF", "/etc/ireru.conf")
STATE = os.environ.get("IRERU_STATE", "/var/lib/ireru")
NAME = re.compile(r"^[a-z0-9_-]+(/[a-z0-9_-]+)*$")
UNIT = re.compile(r"^[a-z0-9@_.-]+\.(service|timer)$")
out = []


def say(*lines):
    for line in lines:
        print(line, flush=True)
        out.append(line)


def read_conf():
    conf = {"eda": "main"}
    with open(CONF, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#"):
                k, _, v = line.partition("=")
                conf[k.strip()] = v.strip()
    return conf


def fetch(conf):
    repo = os.path.join(STATE, "repo.git")
    os.makedirs(repo, exist_ok=True)
    cmd = ["rsync", "-rlt", "--delete"]
    if ":" in conf["moto"]:
        cmd += ["-e", shlex.join(["ssh", "-i", conf["kagi"], "-o", "IdentitiesOnly=yes",
                                  "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=yes"])]
    subprocess.run(cmd + [conf["moto"].rstrip("/") + "/", repo + "/"], check=True)
    return repo


def git(repo, *args):
    return subprocess.run(["git", "--git-dir", repo, *args], check=True,
                          stdout=subprocess.PIPE).stdout


def read_list(repo, rev, name):
    files, after = [], []
    for line in git(repo, "show", f"{rev}:{name}/ireru.txt").decode().splitlines():
        parts = line.split()
        if not parts or parts[0].startswith("#"):
            continue
        if parts[0] == "after":
            after.append(shlex.split(line)[1:])
        elif len(parts) == 3 and parts[1].startswith("/"):
            files.append((parts[0], parts[1], int(parts[2], 8)))
        else:
            raise SystemExit(f"{name}/ireru.txt: 読めない行: {line}")
    return files, after


def put(path, data, mode):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".ireru"
    with open(tmp, "wb") as f:
        f.write(data)
    os.chmod(tmp, mode)
    os.replace(tmp, path)


def install(conf, name):
    repo = fetch(conf)
    rev = git(repo, "rev-parse", "--verify", f"refs/heads/{conf['eda']}^{{commit}}").decode().strip()
    files, after = read_list(repo, rev, name)
    mark = os.path.join(STATE, name.replace("/", "_"))
    before = open(mark).read().strip() if os.path.exists(mark) else ""
    say(f"{name}: {before[:12] or '(初めて)'} → {rev[:12]}")
    if before and before != rev:
        log = git(repo, "log", "--oneline", f"{before}..{rev}", "--", name, "tools/ireru.py").decode().strip()
        say(*(log.splitlines() or ["(このフォルダーのコミットは無し)"]))
    changed = 0
    for src, dst, mode in files:
        data = git(repo, "show", f"{rev}:{src}")
        old = open(dst, "rb").read() if os.path.exists(dst) else None
        if old == data and (os.stat(dst).st_mode & 0o7777) == mode:
            continue
        changed += 1
        say(f"入れる: {dst}" + ("(新しく)" if old is None else ""))
        if old is not None:
            diff = difflib.unified_diff(old.decode(errors="replace").splitlines(),
                                        data.decode(errors="replace").splitlines(), dst, src, lineterm="", n=1)
            say(*list(diff)[2:60])
        put(dst, data, mode)
    say(f"替えたファイル {changed}")
    bad = 0
    for cmd in after:
        r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
        say(f"{'OK' if r.returncode == 0 else 'NG'} {shlex.join(cmd)}", *r.stdout.strip().splitlines()[-20:])
        bad += r.returncode != 0
    with open(mark, "w") as f:
        f.write(rev + "\n")
    say(f"{name} を {rev[:12]} にしました" + (f"。NG {bad}" if bad else ""))
    return 1 if bad else 0


def units(conf, name):
    mark = os.path.join(STATE, name.replace("/", "_"))
    rev = open(mark).read().strip()
    files, _ = read_list(os.path.join(STATE, "repo.git"), rev, name)
    return rev, [os.path.basename(dst) for _, dst, _ in files if UNIT.match(os.path.basename(dst))]


def miru(conf, name):
    rev, us = units(conf, name)
    print(f"{name}: {rev[:12]} が入っています")
    timers = [u for u in us if u.endswith(".timer")]
    if timers:
        subprocess.run(["systemctl", "list-timers", "--all", "--no-pager", *timers])
    if us:
        subprocess.run(["journalctl", "--no-pager", "-n", "80", *sum((["-u", u] for u in us), [])])
    return 0


def ugokasu(conf, name, unit):
    _, us = units(conf, name)
    if unit not in us or not unit.endswith(".service"):
        raise SystemExit(f"{unit} は {name}/ireru.txt に無いサービスです")
    subprocess.run(["systemctl", "start", "--no-block", unit], check=True)
    print(f"{unit} を始めました。結果は miru {name} で見ます")
    return 0


def tell(conf, name, rc):
    cmd = conf.get("shirase")
    if cmd and os.access(cmd, os.X_OK):
        subprocess.run([cmd, f"ireru {name}: {'NG' if rc else 'OK'}"], input="\n".join(out) + "\n", text=True)


def main():
    args = shlex.split(os.environ["SSH_ORIGINAL_COMMAND"]) if "SSH_ORIGINAL_COMMAND" in os.environ else sys.argv[1:]
    verb = args[0] if args and args[0] in ("miru", "ugokasu") else "ireru"
    rest = args[1:] if verb != "ireru" else args
    if not rest or not NAME.match(rest[0]) or len(rest) != (2 if verb == "ugokasu" else 1) \
            or (verb == "ugokasu" and not UNIT.match(rest[1])):
        raise SystemExit("使い方: ireru <フォルダー> | miru <フォルダー> | ugokasu <フォルダー> <名前>.service")
    conf = read_conf()
    os.makedirs(STATE, exist_ok=True)
    with open(os.path.join(STATE, "lock"), "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if verb == "miru":
            return miru(conf, rest[0])
        if verb == "ugokasu":
            return ugokasu(conf, rest[0], rest[1])
        try:
            rc = install(conf, rest[0])
        except (subprocess.CalledProcessError, OSError, ValueError) as e:
            say(f"NG: {e}")
            rc = 1
        tell(conf, rest[0], rc)
        return rc


if __name__ == "__main__":
    sys.exit(main())
