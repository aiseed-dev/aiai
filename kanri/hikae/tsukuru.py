#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Writes rsnapshot.conf and ssh_config from utsusu.txt, so the tab-separated
file is never typed by hand. Lines of utsusu.txt: name address path [excluded path ...],
and one line "houkoku name address" for the machine that receives the reports.

Each line gets its own key and ssh host name (hikae-<name>-<path>). On the machine,
that key is bound to `rrsync -ro <path>`, so it can read that folder only; rrsync
shows the folder as "/", and the snapshot keeps the old layout (<name><path>).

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
ssh_args	-F /etc/hikae/ssh_config -o BatchMode=yes -o StrictHostKeyChecking=yes
"""


def host(name, path):
    return "hikae-" + "-".join([name] + [p for p in path.split("/") if p])


def main():
    lines, hosts = [HEAD.rstrip("\n")], ["# 控えの機械の /etc/hikae/ssh_config。utsusu.txt から tsukuru.py が作る。手で直さない"]
    keys = []
    with open(os.path.join(HERE, "utsusu.txt"), encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            parts = line.split()
            if not parts or parts[0].startswith("#"):
                continue
            if parts[0] == "houkoku":
                if len(parts) != 3:
                    raise SystemExit(f"utsusu.txt {n} 行目: houkoku 機械の名前 番地 の形にしてください")
                h = f"hikae-{parts[1]}-houkoku"
                hosts += ["", f"Host {h}", f"    HostName {parts[2]}", "    User root",
                          f"    IdentityFile /root/.ssh/{h}", "    IdentitiesOnly yes"]
                keys.append(f'{parts[1]} の root の authorized_keys: command="/usr/local/sbin/hikae-mimamori uketoru",restrict,'
                            f'from="<控えの機械の番地>" <控えの機械の /root/.ssh/{h}.pub の中身>')
                continue
            if len(parts) < 3 or not all(p.startswith("/") for p in parts[2:]):
                raise SystemExit(f"utsusu.txt {n} 行目: 機械の名前 番地 /写す道 [/外す道 ...] の形にしてください")
            name, addr, path = parts[0], parts[1], parts[2].rstrip("/") + "/"
            skip = []
            for s in parts[3:]:
                if not s.startswith(path):
                    raise SystemExit(f"utsusu.txt {n} 行目: 外す道 {s} は {path} の中の道にしてください")
                skip.append("/" + s[len(path):])
            h = host(name, path)
            row = ["backup", f"root@{h}:/", f"{name}{path}"]
            if skip:
                row.append(",".join(f"exclude={s}" for s in skip))
            lines.append("\t".join(row))
            hosts += ["", f"Host {h}", f"    HostName {addr}", "    User root",
                      f"    IdentityFile /root/.ssh/{h}", "    IdentitiesOnly yes"]
            keys.append(f'{name} の root の authorized_keys: command="/usr/bin/rrsync -ro {path.rstrip("/")}",restrict,'
                        f'from="<控えの機械の番地>" <控えの機械の /root/.ssh/{h}.pub の中身>')
    with open(os.path.join(HERE, "rsnapshot.conf"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    with open(os.path.join(HERE, "ssh_config"), "w", encoding="utf-8") as f:
        f.write("\n".join(hosts) + "\n")
    print(f"rsnapshot.conf と ssh_config を作りました({len(lines) - 1} 行の写す物)")
    print("\n".join(keys))


if __name__ == "__main__":
    main()
