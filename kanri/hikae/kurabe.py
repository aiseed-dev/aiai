#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Checks that the backups can really be put back: compares the newest daily
snapshot of rsnapshot with the machines it came from, reading the machines
only (rsync --checksum, dry run, through the same read-only key). A file
that differs and was changed on the machine after the snapshot is fine;
one that differs and was not is a problem, and so is
one missing from the snapshot although it is older than it (unless it was only renamed), and an empty snapshot. Run monthly. Only the standard
library and rsync are used.

    python3 kurabe.py [/etc/rsnapshot.conf]
"""
import datetime
import os
import shlex
import subprocess
import sys


def read_conf(path):
    """Returns the settings, the global excludes, and (source, dest, excludes) per backup line."""
    conf, excludes, backups = {}, [], []
    with open(path, encoding="utf-8") as f:
        for line in f:
            parts = line.rstrip("\n").split("\t")
            if not parts[0] or parts[0].startswith("#"):
                continue
            if parts[0] == "backup" and len(parts) >= 3:
                opts = parts[3].split(",") if len(parts) > 3 else []
                backups.append((parts[1], parts[2], [o[len("exclude="):] for o in opts if o.startswith("exclude=")]))
            elif parts[0] == "exclude" and len(parts) >= 2:
                excludes.append(parts[1])
            elif len(parts) >= 2:
                conf[parts[0]] = parts[1]
    return conf, excludes, backups


def key(name):
    """The file name without its folder and Maildir flags, so a mail moved from new/ to cur/ or marked read is the same."""
    return os.path.basename(name).split(":2,")[0]


def has_files(path):
    for _, _, files in os.walk(path):
        if files:
            return True
    return False


def main():
    conf, excludes, backups = read_conf(sys.argv[1] if len(sys.argv) > 1 else "/etc/rsnapshot.conf")
    snap = os.path.join(conf["snapshot_root"], "daily.0")
    if not os.path.isdir(snap):
        print(f"NG: {snap} がありません")
        return 1
    since = datetime.datetime.fromtimestamp(os.stat(snap).st_mtime).strftime("%Y/%m/%d-%H:%M:%S")
    ssh = shlex.join(["ssh"] + shlex.split(conf.get("ssh_args", "")))
    bad = 0
    for src, dst, own in backups:
        if ":" not in src:
            continue
        skip = [f"--exclude={x}" for x in excludes + own]
        r = subprocess.run(["rsync", "-rcn", "--delete", "--relative", "--out-format=%i|%M|%n", *skip, "-e", ssh,
                            src, os.path.join(snap, dst)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           text=True, errors="replace")
        if r.returncode not in (0, 24):
            bad += 1
            print(f"NG {src}: 照合できません(rsync {r.returncode}) {r.stdout.strip()[-300:]}")
            continue
        wrong, missing, later, gone = [], [], 0, set()
        lines = [(line.split("|", 2) + ["", ""])[:3] for line in r.stdout.splitlines()]
        for flags, _, name in lines:
            if flags.startswith("*deleting"):
                gone.add(key(name))
        for flags, mtime, name in lines:
            if not flags.startswith(">f"):
                continue
            if mtime >= since:
                later += 1
            elif "+++++++++" not in flags:
                wrong.append(name)
            elif key(name) in gone:
                later += 1  # renamed after the snapshot (a Maildir file read or moved)
            else:
                missing.append(name)
        if not has_files(os.path.join(snap, dst)):
            bad += 1
            print(f"NG {src}: バックアップが空です")
        elif wrong or missing:
            bad += 1
            if missing:
                print(f"NG {src}: バックアップに無いか、バックアップのほうが古いファイル {len(missing)}: {', '.join(missing[:20])}")
            if wrong:
                print(f"NG {src}: バックアップと元で内容が違うファイル {len(wrong)}: {', '.join(wrong[:20])}")
        else:
            print(f"OK {src}(バックアップの後に変更された物 {later})")
    print(f"daily.0({since})と元を照合しました。{'NG ' + str(bad) if bad else 'すべて一致しています'}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
