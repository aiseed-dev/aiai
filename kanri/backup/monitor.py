#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Watches the backups from deb2, the machine that is always on.

    backup-monitor receive   forced command of the backup machine's report key:
                             stdin is one report (first line "backup-daily: success 0",
                             then the run's log). Kept in the record; a report that is
                             not a success is mailed at once. backup-forgejo-db.service on
                             deb2 itself sends its report the same way, through a pipe.
    backup-monitor check     every morning at 5 (backup-monitor.timer): mail whether a
                             successful backup-daily came in since yesterday 5:00, every
                             day, so a missing mail shows the watcher or the mail is down.
                             On Mondays, also mail the week.
    backup-monitor weekly    print the week's report (what Monday's mail says), mail nothing.

The week's report also says who got into deb2 and how often (mail, SFTP, SSH), how many
tries were refused, and how the web sites were asked (Caddy's access logs), so the
person sees the server's security and its backups in one mail. Only counts and account
names go in, no addresses of the other side.

The address to mail is the one line of /etc/backup/mail-to. Mail goes through the local
Postfix (/usr/sbin/sendmail), so it stays on this server.

The same reports go to the owner's AI as well: the record and the last log of each unit
are readable by everyone on deb2 (they hold times, results and rsync's log, no secrets),
and ai-readonly lets the AI's ssh `cat` them. The morning check adds its own row
("backup-monitor ok" or "alert"), so the AI also sees that the watcher ran.
"""
import collections
import datetime as dt
import glob
import grp
import gzip
import ipaddress
import json
import os
import re
import subprocess
import sys
import traceback
from email.message import EmailMessage

DIR = "/var/lib/backup-monitor"
RECORD = DIR + "/reports.tsv"
MAIL_TO = "/etc/backup/mail-to"
MAX_IN = 64 * 1024
KEEP = 400
SUBJECT = re.compile(r"^(backup-[a-z-]+)(?:\.service)?: ([a-z-]+)")
UNITS = ("backup-daily", "backup-weekly", "backup-monthly", "backup-verify", "backup-forgejo-db")
MANUAL = "aiai の kanri/backup/docs/manual.adoc の 2"
# what each job is, in the words of the person who reads the mail
NAMES = {
    "backup-daily": "毎晩のバックアップ",
    "backup-weekly": "週のバックアップ(日曜)",
    "backup-monthly": "月のバックアップ(1 日)",
    "backup-verify": "バックアップと元の照合(月の最初の日曜)",
    "backup-forgejo-db": "Forgejo のデータベースの書き出し(deb2、2:45)",
}
RESULTS = {
    "success": "成功しました",
    "timeout": "タイムアウトしました",
    "signal": "途中で停止されました",
}


def name(unit):
    return NAMES.get(unit, unit)


def outcome(result):
    return RESULTS.get(result, "失敗しました")


def line(w, u, r):
    return f"{w:%m-%d %H:%M} {name(u)}: {outcome(r)}"


def now():
    return dt.datetime.now().astimezone().replace(microsecond=0)


def mail(subject, body, prefix="バックアップ: "):
    with open(MAIL_TO, encoding="utf-8") as f:
        to = f.read().strip()
    msg = EmailMessage()
    msg["To"] = to
    msg["Subject"] = prefix + subject
    msg.set_content(body)
    subprocess.run(["/usr/sbin/sendmail", "-t", "-oi"], input=msg.as_bytes(), check=True)


def read_record():
    rows = []
    try:
        with open(RECORD, encoding="utf-8") as f:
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
    rows = [f"{w.isoformat()}\t{u}\t{r}\n" for w, u, r in read_record()[-(KEEP - 1):]]
    rows.append(f"{when.isoformat()}\t{unit}\t{result}\n")
    write_file(RECORD, "".join(rows))


def receive():
    data = sys.stdin.buffer.read(MAX_IN).decode("utf-8", "replace")
    first, _, body = data.partition("\n")
    m = SUBJECT.match(first.strip())
    if not m:
        write_row(now(), "unknown", "bad-report")
        mail("解析できない通知が来ました", "バックアップ機から、形式の違う通知が来ました。\n\n" + data[:2000])
        return 0
    unit, result = m.group(1), m.group(2)
    t = now()
    write_row(t, unit, result)
    if unit in UNITS:
        write_file(f"{DIR}/{unit}.txt", f"{t.isoformat()}\n{data}")
    if result != "success":
        mail(f"{name(unit)}が失敗しました",
             f"「{name(unit)}」が、{outcome(result)}。\n"
             f"対処の方法は {MANUAL} にあります。下は、そのジョブのログです。\n\n"
             f"{first.strip()}\n{body}\n")
    return 0


def nights(rows, since):
    return [(w, u, r) for w, u, r in rows if w >= since]


def backup_part(t, rows):
    start = t - dt.timedelta(days=7)
    week = [(w, u, r) for w, u, r in nights(rows, start) if u in NAMES]
    done = [w for w, u, r in week if u == "backup-daily" and r == "success"]
    bad = [(w, u, r) for w, u, r in week if r != "success"]
    first = [w for w, u, r in rows if u == "backup-daily"]
    verified = [w for w, u, r in rows if u == "backup-verify" and r == "success"]

    out = ["■ バックアップ(メールボックス、共有ファイル、Forgejo を、バックアップ機が毎晩 3 時にバックアップします)"]
    days = "、".join(f"{w:%m-%d}" for w in done)
    out.append(f"毎晩のバックアップ: {len(done)} 回成功しました" + (f"({days})。" if done else "。"))
    if first and first[0] > start:
        out.append(f"バックアップを始めたのは {first[0]:%m-%d} です。それより前の夜は数えていません。")
    if bad:
        out.append("失敗したジョブ:")
        out += ["  " + line(w, u, r) for w, u, r in bad]
        out.append(f"対処の方法は {MANUAL} にあります。")
    if verified:
        out.append(f"バックアップと元の照合: 最後は {verified[-1]:%m-%d} で、一致していました。")
        if t - verified[-1] > dt.timedelta(days=35):
            out.append("35 日より前なので、照合が動いているかを確かめてください。")
    else:
        out.append("バックアップと元の照合: まだ一度もしていません(月の最初の日曜にします)。")
    return len(done), len(bad), out


# ---- access: who got in, what was refused, how the sites were asked ----

CADDY_LOGS = "/var/log/caddy"
SFTP_GROUP = "shared"
# Paths that only probes ask for (the same list as tools/attacks.py)
PROBE = re.compile(r"\.(env|git|aws|ssh|php|asp|aspx|jsp|cgi|bak|sql|yml|yaml)(\?|$)|/(wp-|xmlrpc|phpmyadmin|admin|console|actuator|"
                   r"cgi-bin|config|\.well-known/(?!acme)|server-status|telescope|_catalog|login\.action|owa/|ecp/|vendor/|"
                   r"\.vscode|CLAUDE\.md|AGENTS\.md|copilot-instructions|boaform|HNAP1|manager/html|solr/|jenkins|druid|geoserver)", re.I)
SSH_OK = re.compile(r"Accepted \S+ for (\S+) from (\S+)")
SSH_NG = re.compile(r"Invalid user|authenticating user|Failed (?:password|publickey)|Unable to negotiate")
# Dovecot 2.4 writes "Logged in:", 2.3 wrote "Login:"
IMAP_OK = re.compile(r"imap-login: Log(?:ged in|in): user=<([^>]*)>.*?rip=([^,\s]+)")
IMAP_NG = re.compile(r"imap-login: .*auth[ _]failed.*?rip=([^,\s]+)")
# a refused try also carries sasl_username=, so a success is the line with client=
SASL_OK = re.compile(r"client=\S*\[([^\]]+)\].*?sasl_username=(\S+)")
SASL_NG = re.compile(r"\[([^\]]+)\]: SASL \S+ authentication failed")


def first_ip(text):
    for tok in text.split():
        try:
            return str(ipaddress.ip_address(tok.strip("[](),")))
        except ValueError:
            continue
    return ""


def inside(ip):
    try:
        return ipaddress.ip_address(ip).is_private
    except ValueError:
        return False


def journal(since):
    """(unit, identifier, message) of the journal since `since`."""
    out = subprocess.run(["journalctl", "--since", f"@{int(since.timestamp())}", "-o", "json", "--no-pager",
                          "--output-fields=_SYSTEMD_UNIT,SYSLOG_IDENTIFIER,MESSAGE"],
                         capture_output=True, timeout=600).stdout
    for raw in out.splitlines():
        try:
            d = json.loads(raw)
        except ValueError:
            continue
        m = d.get("MESSAGE", "")
        if isinstance(m, list):
            m = bytes(m).decode("utf-8", "replace")
        yield d.get("_SYSTEMD_UNIT", ""), d.get("SYSLOG_IDENTIFIER", ""), m or ""


def logins(since):
    sftp = set(grp.getgrnam(SFTP_GROUP).gr_mem) if SFTP_GROUP in {g.gr_name for g in grp.getgrall()} else set()
    ok = {k: collections.defaultdict(set) for k in ("imap", "smtp", "sftp", "ssh")}
    n = {k: collections.Counter() for k in ok}
    ng = {k: [0, set()] for k in ("mail", "ssh")}
    mails = collections.Counter()
    why = {"refused": collections.Counter(), "suspicious": collections.Counter()}
    for unit, ident, m in journal(since):
        if ident.startswith("sshd"):
            g = SSH_OK.search(m)
            if g:
                k = "sftp" if g[1] in sftp else "ssh"
                who = "root(バックアップ機がバックアップを取りに来る)" if g[1] == "root" else g[1]
                n[k][who] += 1
                ok[k][who].add(g[2])
            elif SSH_NG.search(m):
                ng["ssh"][0] += 1
                ng["ssh"][1].add(first_ip(m))
        elif ident.startswith("dovecot"):
            g = IMAP_OK.search(m)
            if g:
                n["imap"][g[1]] += 1
                ok["imap"][g[1]].add(g[2])
            else:
                g = IMAP_NG.search(m)
                if g:
                    ng["mail"][0] += 1
                    ng["mail"][1].add(g[1])
        elif ident.startswith("postfix/"):
            g = SASL_NG.search(m)
            if g:
                ng["mail"][0] += 1
                ng["mail"][1].add(g[1])
            elif g := SASL_OK.search(m):
                n["smtp"][g[2]] += 1
                ok["smtp"][g[2]].add(g[1])
            elif ident == "postfix/smtp" and "status=sent" in m:
                mails["sent"] += 1
        elif unit == "mail-inbound.service":
            if m.startswith("渡した"):
                mails["in"] += 1
            elif m.startswith(("添付ファイルを拒否: ", "添付を断った: ")):
                mails["refused"] += 1
                why["refused"][refusal(m.split(": ", 1)[1])] += 1
            elif m.startswith("疑わしい: "):
                why["suspicious"][m.split(": ", 1)[1]] += 1
            elif "宛先を拒否した" in m or "宛先を断った" in m:
                mails["no-one"] += 1
            elif m.startswith(("mail-inbound の内部エラー", "同時処理数の上限", "受け口の中の誤り", "同時の数の上限")):
                mails["error"] += 1
    return ok, n, ng, mails, why


def refusal(text):
    """A refusal reason as the weekly mail says it: the attachment kinds the receiver logged in brackets
    become their endings only (.exe), as a kind's name is written by the sender and is kept in the log only."""
    head, _, kinds = text.partition("(")
    if not kinds:
        return head[:40]
    ends = {k.rsplit(" ", 1)[-1] for k in kinds.rstrip(")").split("、")}
    return head[:40] + "(" + "、".join(sorted(e if re.fullmatch(r"\.[a-z0-9]{1,10}|-", e) else "?" for e in ends)) + ")"


def where(ips):
    out = sum(1 for ip in ips if ip and not inside(ip))
    return f"家の外の {out} か所の IP アドレスから" if out else "家の LAN からだけ"


def access_part(t):
    since = t - dt.timedelta(days=7)
    ok, n, ng, mails, why = logins(since)
    out = ["■ ログインに成功したユーザー(回数)"]
    names = (("imap", "メールの受信(IMAP)"), ("smtp", "メールの送信(SMTP)"), ("sftp", "ファイル共有(SFTP)"), ("ssh", "管理用の SSH"))
    look = []
    for k, label in names:
        if not n[k]:
            out.append(f"{label}: ログインはありません。")
            continue
        out.append(f"{label}: " + "、".join(f"{u} {c} 回({where(ok[k][u])})" for u, c in n[k].most_common()))
        if k == "ssh":
            look += [u for u in n[k] if any(ip and not inside(ip) for ip in ok[k][u])]
    if look:
        out.append("要確認: 家の外から管理用の SSH にログインしたユーザーがいます(" + "、".join(look) + ")。"
                   "家の外からはログインできない設定なので、本人の作業か確かめてください。")
    out += ["", "■ ログインの失敗(パスワードや鍵が違い、拒否した回数)",
            f"メール: {ng['mail'][0]:,} 回({len(ng['mail'][1]):,} 個の IP アドレスから)",
            f"SSH と SFTP: {ng['ssh'][0]:,} 回({len(ng['ssh'][1]):,} 個の IP アドレスから)",
            "", "■ メールの送受信",
            f"受信したメール: {mails['in']:,} 通(添付ファイルで拒否 {mails['refused']:,} 通、宛先が無くて拒否 {mails['no-one']:,} 通)、"
            f"送信したメール: {mails['sent']:,} 通"]
    # what the receiver refused and marked, so the kinds it lets in can be judged from the mail that comes
    for k, label in (("refused", "添付ファイルで拒否した理由"), ("suspicious", "「疑わしい」に入れた理由")):
        if why[k]:
            out.append(f"{label}: " + "、".join(f"{r} {c:,}" for r, c in why[k].most_common(10)))
    if mails["error"]:
        out.append(f"要確認: mail-inbound が {mails['error']:,} 回、エラーか同時処理数の上限で受信できませんでした。"
                   "送信者のサーバーが後で再送しますが、続くなら mail-inbound のログを見てください。")
    out += ["", "■ Web(Caddy がアクセスログを書いているサイト。Cloudflare のキャッシュが返した分は入りません)"]
    out += web_part(since)
    return ng["mail"][0] + ng["ssh"][0], look, out


def caddy_rows(since):
    ts = since.timestamp()
    for path in sorted(glob.glob(CADDY_LOGS + "/*")):
        if not os.path.isfile(path):
            continue
        if os.path.getmtime(path) < ts:
            continue
        opener = gzip.open if path.endswith(".gz") else open
        try:
            with opener(path, "rt", encoding="utf-8", errors="replace") as f:
                for raw in f:
                    if not raw.startswith("{"):
                        continue
                    try:
                        r = json.loads(raw)
                    except ValueError:
                        continue
                    if r.get("ts", 0) >= ts and isinstance(r.get("request"), dict):
                        yield r
        except OSError:
            continue


def page(uri):
    path = uri.split("?", 1)[0]
    last = path.rsplit("/", 1)[-1]
    return path.endswith("/") or last.endswith(".html") or "." not in last


def web_part(since):
    hosts = collections.defaultdict(lambda: {"n": 0, "page": collections.Counter(), "404": 0, "5xx": 0, "probe": 0})
    for r in caddy_rows(since):
        req = r["request"]
        h = hosts[req.get("host", "")]
        uri, status = req.get("uri", ""), int(r.get("status", 0) or 0)
        h["n"] += 1
        if PROBE.search(uri):
            h["probe"] += 1
        elif status == 404:
            h["404"] += 1
        elif status >= 500:
            h["5xx"] += 1
        elif status == 200 and req.get("method") == "GET" and page(uri):
            h["page"][uri.split("?", 1)[0]] += 1
    if not hosts:
        return ["(この 7 日のログがありません)"]
    out = []
    for host, h in sorted(hosts.items(), key=lambda x: -x[1]["n"]):
        out.append(f"{host or '(ホスト名なし)'}: リクエスト {h['n']:,}、読まれたページ {sum(h['page'].values()):,}、"
                   f"404 {h['404']:,}、脆弱性を探すリクエスト {h['probe']:,}、サーバーエラー {h['5xx']:,}")
        top = h["page"].most_common(5)
        if top:
            out.append("  よく読まれたページ: " + "、".join(f"{u} {c:,}" for u, c in top))
        if h["5xx"]:
            out.append("  要確認: サーバーエラー(5xx)が出ています。そのサイトのログを見てください。")
    return out


def week_report(t, rows):
    done, bad, backup = backup_part(t, rows)
    tries, look, access = access_part(t)
    subject = f"この 1 週間: バックアップ {done} 回、ログインの失敗 {tries:,} 回"
    if bad or look:
        subject += "(要確認の項目があります)"
    head = [f"deb2 の {t - dt.timedelta(days=7):%m-%d} から {t:%m-%d} までの報告です。", ""]
    tail = ["", "このメールは毎週月曜の朝に届きます。届かない週は、deb2 の監視(backup-monitor)が止まっています。"]
    return subject, "\n".join(head + access + [""] + backup + tail) + "\n"


def check():
    t = now()
    rows = read_record()
    since = (t - dt.timedelta(days=1)).replace(hour=5, minute=0, second=0)
    last = nights(rows, since)
    good = any(u == "backup-daily" and r == "success" for _, u, r in last)
    write_row(t, "backup-monitor", "ok" if good else "alert")
    failed = any(r != "success" for _, u, r in last if u in NAMES)
    if good:
        seen = "\n".join(line(w, u, r) for w, u, r in last if u in NAMES)
        mail("昨夜のバックアップで、失敗したジョブがあります" if failed else "昨夜のバックアップは成功しました",
             f"{since:%m-%d %H:%M} 以降の通知:\n{seen}\n\n"
             "このメールは、成功した朝も失敗した朝も、毎朝 5 時に届きます。"
             "届かない朝は、deb2 の監視かメールが止まっています。\n")
    else:
        seen = "\n".join([line(w, u, r) for w, u, r in rows if u in NAMES][-8:]) or "(通知はまだ一度もありません)"
        mail("昨夜のバックアップがありません",
             f"{since:%m-%d %H:%M} 以降、バックアップ機から「毎晩のバックアップが成功しました」の通知が来ていません。\n"
             "バックアップ機が起動しなかった、HDD が接続されていない、deb2 に接続できない、のどれかです。\n"
             f"対処の方法は {MANUAL} にあります。\n\n"
             f"最近の通知:\n{seen}\n")
    if t.weekday() == 0:
        mail(*week_report(t, rows), prefix="deb2: ")
    return 0


def main():
    what = sys.argv[1] if len(sys.argv) > 1 else ""
    if what == "weekly":
        subject, body = week_report(now(), read_record())
        print("件名: deb2: " + subject + "\n\n" + body)
        return 0
    if what not in ("receive", "check"):
        print(__doc__)
        return 2
    try:
        return receive() if what == "receive" else check()
    except Exception:
        err = traceback.format_exc()
        print(err, file=sys.stderr)
        try:
            mail("監視が止まりました", f"backup-monitor {what} がエラーで止まりました。\n\n{err}")
        except Exception:
            pass
        return 1


if __name__ == "__main__":
    sys.exit(main())
