#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Writes rsnapshot.conf from utsusu.txt, so the tab-separated file is never
typed by hand. Lines of utsusu.txt: name address path [excluded path ...].

    python3 kanri/hikae/tsukuru.py
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
HEAD = """# 控えの機械の /etc/rsnapshot.conf。utsusu.txt から tsukuru.py が作る。手で直さない
config_version	1.2
snapshot_root	/srv/hikae/rsnapshot/
no_create_root	1
cmd_cp	/bin/cp
cmd_rm	/bin/rm
cmd_rsync	/usr/bin/rsync
cmd_ssh	/usr/bin/ssh
cmd_logger	/usr/bin/logger
retain	daily	14
retain	weekly	8
retain	monthly	12
verbose	2
loglevel	3
lockfile	/var/run/rsnapshot.pid
link_dest	1
rsync_short_args	-aH
rsync_long_args	--delete --numeric-ids --relative --delete-excluded
ssh_args	-i /root/.ssh/backup_p384 -o IdentitiesOnly=yes -o BatchMode=yes -o StrictHostKeyChecking=yes
"""


def main():
    lines = [HEAD.rstrip("\n")]
    with open(os.path.join(HERE, "utsusu.txt"), encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            parts = line.split()
            if not parts or parts[0].startswith("#"):
                continue
            if len(parts) < 3 or not all(p.startswith("/") for p in parts[2:]):
                raise SystemExit(f"utsusu.txt {n} 行目: 機械の名前 番地 /写す道 [/外す道 ...] の形にしてください")
            name, addr, path, skip = parts[0], parts[1], parts[2].rstrip("/") + "/", parts[3:]
            row = ["backup", f"root@{addr}:{path}", f"{name}/"]
            if skip:
                row.append(",".join(f"exclude={s}" for s in skip))
            lines.append("\t".join(row))
    with open(os.path.join(HERE, "rsnapshot.conf"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print(f"rsnapshot.conf を作りました({len(lines) - 1} 行の写す物)")


if __name__ == "__main__":
    main()
