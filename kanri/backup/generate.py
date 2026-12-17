#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Writes rsnapshot.conf and ssh_config from targets.txt, so the tab-separated
file is never typed by hand. Lines of targets.txt: name address path [excluded path ...],
and one line "report name address" for the machine that receives the reports.

Each line gets its own key and ssh host name (backup-<name>-<path>). On the machine,
that key is bound to `rrsync -ro <path>`, so it can read that folder only; rrsync
shows the folder as "/", and the snapshot keeps the old layout (<name><path>).

    python3 kanri/backup/generate.py
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
HEAD = """# バックアップ機の /etc/rsnapshot.conf。targets.txt から generate.py が作る。手で直さない
config_version	1.2
snapshot_root	/srv/backup/rsnapshot/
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
ssh_args	-F /etc/backup/ssh_config -o BatchMode=yes -o StrictHostKeyChecking=yes
"""


def host(name, path):
    return "backup-" + "-".join([name] + [p for p in path.split("/") if p])


def main():
    lines, hosts = [HEAD.rstrip("\n")], ["# バックアップ機の /etc/backup/ssh_config。targets.txt から generate.py が作る。手で直さない"]
    keys = []
    with open(os.path.join(HERE, "targets.txt"), encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            parts = line.split()
            if not parts or parts[0].startswith("#"):
                continue
            if parts[0] == "report":
                if len(parts) != 3:
                    raise SystemExit(f"targets.txt {n} 行目: report ホスト名 IP アドレス の形式にしてください")
                h = f"backup-{parts[1]}-report"
                hosts += ["", f"Host {h}", f"    HostName {parts[2]}", "    User root",
                          f"    IdentityFile /root/.ssh/{h}", "    IdentitiesOnly yes"]
                keys.append(f'{parts[1]} の root の authorized_keys: command="/usr/local/sbin/backup-monitor receive",restrict,'
                            f'from="<バックアップ機の IP アドレス>" <バックアップ機の /root/.ssh/{h}.pub の中身>')
                continue
            if len(parts) < 3 or not all(p.startswith("/") for p in parts[2:]):
                raise SystemExit(f"targets.txt {n} 行目: ホスト名 IP アドレス /バックアップするパス [/除外するパス ...] の形式にしてください")
            name, addr, path = parts[0], parts[1], parts[2].rstrip("/") + "/"
            skip = []
            for s in parts[3:]:
                if not s.startswith(path):
                    raise SystemExit(f"targets.txt {n} 行目: 除外するパス {s} は {path} の中のパスにしてください")
                skip.append("/" + s[len(path):])
            h = host(name, path)
            row = ["backup", f"root@{h}:/", f"{name}{path}"]
            if skip:
                row.append(",".join(f"exclude={s}" for s in skip))
            lines.append("\t".join(row))
            hosts += ["", f"Host {h}", f"    HostName {addr}", "    User root",
                      f"    IdentityFile /root/.ssh/{h}", "    IdentitiesOnly yes"]
            keys.append(f'{name} の root の authorized_keys: command="/usr/bin/rrsync -ro {path.rstrip("/")}",restrict,'
                        f'from="<バックアップ機の IP アドレス>" <バックアップ機の /root/.ssh/{h}.pub の中身>')
    with open(os.path.join(HERE, "rsnapshot.conf"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    with open(os.path.join(HERE, "ssh_config"), "w", encoding="utf-8") as f:
        f.write("\n".join(hosts) + "\n")
    print(f"rsnapshot.conf と ssh_config を作りました({len(lines) - 1} 行のバックアップ対象)")
    print("\n".join(keys))


if __name__ == "__main__":
    main()
