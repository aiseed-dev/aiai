#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Watches the backups from deb2, the machine that is always on.

    hikae-mimamori uketoru   forced command of the backup machine's report key:
                             stdin is one report (first line "hikae-daily: success 0",
                             then the run's log). Kept in the record; a report that is
                             not a success is mailed at once.
    hikae-mimamori miru      every morning at 5 (hikae-mimamori.timer): if no successful
                             hikae-daily came in since yesterday 5:00, mail. On Mondays,
                             mail the week, so a silent watcher is noticed too.

The address to mail is the one line of /etc/hikae/ate. Mail goes through the local
Postfix (/usr/sbin/sendmail), so it stays on this server.

The same reports go to the owner's AI as well: the record and the last log of each unit
are readable by everyone on deb2 (they hold times, results and rsync's log, no secrets),
and ai-readonly lets the AI's ssh `cat` them. The morning check adds its own row
("hikae-mimamori ok" or "alert"), so the AI also sees that the watcher ran.
"""
import datetime as dt
import os
import re
import subprocess
import sys
import traceback
from email.message import EmailMessage

DIR = "/var/lib/hikae-mimamori"
KIROKU = DIR + "/houkoku.tsv"
ATE = "/etc/hikae/ate"
MAX_IN = 64 * 1024
KEEP = 400
SUBJECT = re.compile(r"^(hikae-[a-z]+)(?:\.service)?: ([a-z-]+)")
UNITS = ("hikae-daily", "hikae-weekly", "hikae-monthly", "hikae-kurabe")
MANUAL = "aiai の kanri/hikae/docs/manual.adoc の 2"


def now():
    return dt.datetime.now().astimezone().replace(microsecond=0)


def mail(subject, body):
    with open(ATE, encoding="utf-8") as f:
        ate = f.read().strip()
    msg = EmailMessage()
    msg["To"] = ate
    msg["Subject"] = "控え: " + subject
    msg.set_content(body)
    subprocess.run(["/usr/sbin/sendmail", "-t", "-oi"], input=msg.as_bytes(), check=True)


def read_kiroku():
    rows = []
    try:
        with open(KIROKU, encoding="utf-8") as f:
            for line in f:
                parts = line.rstrip("\n").split("\t")
                if len(parts) == 3:
                    rows.append((dt.datetime.fromisoformat(parts[0]), parts[1], parts[2]))
    except FileNotFoundError:
        pass
    return rows


def write_file(path, text):
    os.makedirs(DIR, exist_ok=True)
    os.chmod(DIR, 0o755)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
    os.chmod(tmp, 0o644)
    os.replace(tmp, path)


def write_row(when, unit, result):
    rows = [f"{w.isoformat()}\t{u}\t{r}\n" for w, u, r in read_kiroku()[-(KEEP - 1):]]
    rows.append(f"{when.isoformat()}\t{unit}\t{result}\n")
    write_file(KIROKU, "".join(rows))


def uketoru():
    data = sys.stdin.buffer.read(MAX_IN).decode("utf-8", "replace")
    first, _, body = data.partition("\n")
    m = SUBJECT.match(first.strip())
    if not m:
        write_row(now(), "unknown", "bad-report")
        mail("読めない報告が来ました", "控えの機械から、形の違う報告が来ました。\n\n" + data[:2000])
        return 0
    unit, result = m.group(1), m.group(2)
    t = now()
    write_row(t, unit, result)
    if unit in UNITS:
        write_file(f"{DIR}/{unit}.txt", f"{t.isoformat()}\n{data}")
    if result != "success":
        mail(f"{unit} が {result} で終わりました",
             f"{first.strip()}\n\n控えの機械の記録:\n\n{body}\n\n見方は {MANUAL}。\n")
    return 0


def nights(rows, since):
    return [(w, u, r) for w, u, r in rows if w >= since]


def miru():
    t = now()
    rows = read_kiroku()
    since = (t - dt.timedelta(days=1)).replace(hour=5, minute=0, second=0)
    last = nights(rows, since)
    good = any(u == "hikae-daily" and r == "success" for _, u, r in last)
    write_row(t, "hikae-mimamori", "ok" if good else "alert")
    if not good:
        seen = "\n".join(f"{w:%m-%d %H:%M} {u} {r}" for w, u, r in rows[-8:]) or "(報告がまだ一度もありません)"
        mail("昨夜の写しがありません",
             f"{since:%m-%d %H:%M} からあと、hikae-daily の success の報告が来ていません。\n"
             "控えの機械が起きなかった、HDD がつながっていない、deb2 に繋がらない、のどれかです。\n\n"
             f"最近の報告:\n{seen}\n\n見方は {MANUAL}。\n")
    if t.weekday() == 0:
        week = nights(rows, t - dt.timedelta(days=7))
        ok = sum(1 for _, u, r in week if u == "hikae-daily" and r == "success")
        kurabe = [w for w, u, r in rows if u == "hikae-kurabe" and r == "success"]
        lines = [f"{w:%m-%d %H:%M} {u} {r}" for w, u, r in week]
        note = f"最後に比べて合っていたのは {kurabe[-1]:%Y-%m-%d} です。" if kurabe else "比べて合っていた報告は、まだありません。"
        if kurabe and t - kurabe[-1] > dt.timedelta(days=35):
            note += "35 日より前なので、hikae-kurabe を見てください。"
        mail(f"週の報告(7 夜のうち {ok} 夜 写せた)",
             "このメールは毎週月曜に届きます。届かない週は、deb2 の見張り(hikae-mimamori)が止まっています。\n\n"
             f"{note}\n\n" + ("\n".join(lines) or "(この 7 日、報告がありません)") + "\n")
    return 0


def main():
    what = sys.argv[1] if len(sys.argv) > 1 else ""
    if what not in ("uketoru", "miru"):
        print(__doc__)
        return 2
    try:
        return uketoru() if what == "uketoru" else miru()
    except Exception:
        err = traceback.format_exc()
        print(err, file=sys.stderr)
        try:
            mail("見張りが止まりました", f"hikae-mimamori {what} が誤りで止まりました。\n\n{err}")
        except Exception:
            pass
        return 1


if __name__ == "__main__":
    sys.exit(main())
