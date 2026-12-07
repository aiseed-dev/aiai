#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Checks that the backups can really be put back: compares the newest daily
snapshot of rsnapshot with the machines it came from, reading the machines
only (rsync --checksum, dry run, through the same read-only key). A file
that differs and was changed on the machine after the snapshot is fine;
one that differs and was not is a problem. Run monthly. Only the standard
library and rsync are used.

    python3 kurabe.py [/etc/rsnapshot.conf]
"""
import datetime
import os
import shlex
import subprocess
import sys


def read_conf(path):
    conf, backups = {}, []
    with open(path, encoding="utf-8") as f:
        for line in f:
            parts = line.rstrip("\n").split("\t")
            if not parts[0] or parts[0].startswith("#"):
                continue
            if parts[0] == "backup" and len(parts) >= 3:
                backups.append((parts[1], parts[2]))
            elif len(parts) >= 2:
                conf[parts[0]] = parts[1]
    return conf, backups


def main():
    conf, backups = read_conf(sys.argv[1] if len(sys.argv) > 1 else "/etc/rsnapshot.conf")
    snap = os.path.join(conf["snapshot_root"], "daily.0")
    if not os.path.isdir(snap):
        print(f"NG: {snap} がありません")
        return 1
    since = datetime.datetime.fromtimestamp(os.stat(snap).st_mtime).strftime("%Y/%m/%d-%H:%M:%S")
    ssh = shlex.join(["ssh"] + shlex.split(conf.get("ssh_args", "")))
    bad = 0
    for src, dst in backups:
        if ":" not in src:
            continue
        r = subprocess.run(["rsync", "-rcn", "--delete", "--relative", "--out-format=%i|%M|%n", "-e", ssh,
                            src, os.path.join(snap, dst)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           text=True, errors="replace")
        if r.returncode not in (0, 24):
            bad += 1
            print(f"NG {src}: 比べられません(rsync {r.returncode}) {r.stdout.strip()[-300:]}")
            continue
        wrong, later = [], 0
        for line in r.stdout.splitlines():
            flags, mtime, name = (line.split("|", 2) + ["", ""])[:3]
            if not flags.startswith(">f"):
                continue
            if mtime >= since or "+++++++++" in flags:
                later += 1
            else:
                wrong.append(name)
        if wrong:
            bad += 1
            print(f"NG {src}: 控えが元と違うファイル {len(wrong)}: {', '.join(wrong[:20])}")
        else:
            print(f"OK {src}(控えの後に替わった物 {later})")
    print(f"daily.0({since})と元を比べました。{'NG ' + str(bad) if bad else 'すべて合っています'}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
