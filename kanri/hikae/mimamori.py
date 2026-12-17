#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Watches the backups from deb2, the machine that is always on.

    hikae-mimamori uketoru   forced command of the backup machine's report key:
                             stdin is one report (first line "hikae-daily: success 0",
                             then the run's log). Kept in the record; a report that is
                             not a success is mailed at once.
    hikae-mimamori miru      every morning at 5 (hikae-mimamori.timer): mail whether a
                             successful hikae-daily came in since yesterday 5:00, every
                             day, so a missing mail shows the watcher or the mail is down.
                             On Mondays, also mail the week.
    hikae-mimamori shuu      print the week's report (what Monday's mail says), mail nothing.

The week's report also says who got into deb2 and how often (mail, SFTP, SSH), how many
tries were refused, and how the web sites were asked (Caddy's access logs), so the
person sees the server's security and its backups in one mail. Only counts and account
names go in, no addresses of the other side.

The address to mail is the one line of /etc/hikae/ate. Mail goes through the local
Postfix (/usr/sbin/sendmail), so it stays on this server.

The same reports go to the owner's AI as well: the record and the last log of each unit
are readable by everyone on deb2 (they hold times, results and rsync's log, no secrets),
and ai-readonly lets the AI's ssh `cat` them. The morning check adds its own row
("hikae-mimamori ok" or "alert"), so the AI also sees that the watcher ran.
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

DIR = "/var/lib/hikae-mimamori"
KIROKU = DIR + "/houkoku.tsv"
ATE = "/etc/hikae/ate"
MAX_IN = 64 * 1024
KEEP = 400
SUBJECT = re.compile(r"^(hikae-[a-z]+)(?:\.service)?: ([a-z-]+)")
UNITS = ("hikae-daily", "hikae-weekly", "hikae-monthly", "hikae-kurabe")
MANUAL = "aiai の kanri/hikae/docs/manual.adoc の 2"
# what each job is, in the words of the person who reads the mail
NAMES = {
    "hikae-daily": "毎晩の写し",
    "hikae-weekly": "週の写し(日曜)",
    "hikae-monthly": "月の写し(1 日)",
    "hikae-kurabe": "写しと元の突き合わせ(月の最初の日曜)",
}
RESULTS = {
    "success": "できました",
    "timeout": "時間内に終わりませんでした",
    "signal": "途中で止められました",
}


def name(unit):
    return NAMES.get(unit, unit)


def kekka(result):
    return RESULTS.get(result, "うまくいきませんでした")


def line(w, u, r):
    return f"{w:%m-%d %H:%M} {name(u)}: {kekka(r)}"


def now():
    return dt.datetime.now().astimezone().replace(microsecond=0)


def mail(subject, body, prefix="控え: "):
    with open(ATE, encoding="utf-8") as f:
        ate = f.read().strip()
    msg = EmailMessage()
    msg["To"] = ate
    msg["Subject"] = prefix + subject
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
        mail(f"{name(unit)}が、うまくいきませんでした",
             f"控えの機械の「{name(unit)}」が、{kekka(result)}。\n"
             f"直し方は {MANUAL} にあります。下は、控えの機械の記録です。\n\n"
             f"{first.strip()}\n{body}\n")
    return 0


def nights(rows, since):
    return [(w, u, r) for w, u, r in rows if w >= since]


def backup_part(t, rows):
    start = t - dt.timedelta(days=7)
    week = [(w, u, r) for w, u, r in nights(rows, start) if u in NAMES]
    done = [w for w, u, r in week if u == "hikae-daily" and r == "success"]
    bad = [(w, u, r) for w, u, r in week if r != "success"]
    first = [w for w, u, r in rows if u == "hikae-daily"]
    kurabe = [w for w, u, r in rows if u == "hikae-kurabe" and r == "success"]

    out = ["■ 控え(メールの箱とファイルの共有を、控えの機械が毎晩 3 時に写します)"]
    days = "、".join(f"{w:%m-%d}" for w in done)
    out.append(f"毎晩の写し: {len(done)} 回できました" + (f"({days})。" if done else "。"))
    if first and first[0] > start:
        out.append(f"写し始めたのは {first[0]:%m-%d} です。それより前の夜は数えていません。")
    if bad:
        out.append("うまくいかなかった仕事:")
        out += ["  " + line(w, u, r) for w, u, r in bad]
        out.append(f"直し方は {MANUAL} にあります。")
    if kurabe:
        out.append(f"写しと元の突き合わせ: 最後は {kurabe[-1]:%m-%d} で、合っていました。")
        if t - kurabe[-1] > dt.timedelta(days=35):
            out.append("35 日より前なので、突き合わせが動いているかを見てください。")
    else:
        out.append("写しと元の突き合わせ: まだ一度もしていません(月の最初の日曜にします)。")
    return len(done), len(bad), out


# ---- access: who got in, what was refused, how the sites were asked ----

CADDY_LOGS = "/var/log/caddy"
SFTP_GROUP = "kyouyuu"
# Paths that only probes ask for (the same list as tools/kougeki.py)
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
    why = {"refused": collections.Counter(), "utagai": collections.Counter()}
    for unit, ident, m in journal(since):
        if ident.startswith("sshd"):
            g = SSH_OK.search(m)
            if g:
                k = "sftp" if g[1] in sftp else "ssh"
                who = "root(控えの機械が写しに来る)" if g[1] == "root" else g[1]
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
            elif m.startswith("添付を断った: "):
                mails["refused"] += 1
                why["refused"][refusal(m.split(": ", 1)[1])] += 1
            elif m.startswith("疑わしい: "):
                why["utagai"][m.split(": ", 1)[1]] += 1
            elif "宛先を断った" in m:
                mails["no-one"] += 1
            elif m.startswith("受け口の中の誤り") or m.startswith("同時の数の上限"):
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
    return f"家の外の {out} か所から" if out else "家の中だけから"


def access_part(t):
    since = t - dt.timedelta(days=7)
    ok, n, ng, mails, why = logins(since)
    out = ["■ 入れた人(パスワードや鍵が合って、入った回数)"]
    names = (("imap", "メールを読む"), ("smtp", "メールを送る"), ("sftp", "ファイルの共有(SFTP)"), ("ssh", "管理の SSH"))
    look = []
    for k, label in names:
        if not n[k]:
            out.append(f"{label}: だれも入っていません。")
            continue
        out.append(f"{label}: " + "、".join(f"{u} {c} 回({where(ok[k][u])})" for u, c in n[k].most_common()))
        if k == "ssh":
            look += [u for u in n[k] if any(ip and not inside(ip) for ip in ok[k][u])]
    if look:
        out.append("目を向けること: 家の外から管理の SSH に入った人がいます(" + "、".join(look) + ")。"
                   "家の外からは入れない決まりなので、本人の作業か確かめてください。")
    out += ["", "■ 入れなかった試し(パスワードや鍵が合わず、断った回数)",
            f"メール: {ng['mail'][0]:,} 回({len(ng['mail'][1]):,} か所から)",
            f"SSH と SFTP: {ng['ssh'][0]:,} 回({len(ng['ssh'][1]):,} か所から)",
            "", "■ メールの出入り",
            f"受けたメール: {mails['in']:,} 通(添付で断った {mails['refused']:,} 通、宛先が無くて断った {mails['no-one']:,} 通)、"
            f"外に出したメール: {mails['sent']:,} 通"]
    # what the receiver refused and marked, so the kinds it lets in can be judged from the mail that comes
    for k, label in (("refused", "添付で断った理由"), ("utagai", "「疑わしい」に入れた理由")):
        if why[k]:
            out.append(f"{label}: " + "、".join(f"{r} {c:,}" for r, c in why[k].most_common(10)))
    if mails["error"]:
        out.append(f"目を向けること: 受け口が {mails['error']:,} 回、誤りか同時の数の上限で受けられませんでした。"
                   "Cloudflare が後で送り直させますが、続くなら受け口の記録を見てください。")
    out += ["", "■ Web(Caddy が記録を書いているサイト。Cloudflare が覚えて返した分は入りません)"]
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
        return ["(この 7 日の記録がありません)"]
    out = []
    for host, h in sorted(hosts.items(), key=lambda x: -x[1]["n"]):
        out.append(f"{host or '(名前なし)'}: 要求 {h['n']:,}、読まれたページ {sum(h['page'].values()):,}、"
                   f"見つからない {h['404']:,}、穴を探す要求 {h['probe']:,}、サーバーの誤り {h['5xx']:,}")
        top = h["page"].most_common(5)
        if top:
            out.append("  よく読まれたページ: " + "、".join(f"{u} {c:,}" for u, c in top))
        if h["5xx"]:
            out.append("  目を向けること: サーバーの誤り(5xx)が出ています。そのサイトの記録を見てください。")
    return out


def week_report(t, rows):
    done, bad, backup = backup_part(t, rows)
    tries, look, access = access_part(t)
    subject = f"この 1 週間: 写し {done} 回、入れなかった試し {tries:,} 回"
    if bad or look:
        subject += "(目を向けることがあります)"
    head = [f"deb2 の {t - dt.timedelta(days=7):%m-%d} から {t:%m-%d} までの報告です。", ""]
    tail = ["", "このメールは毎週月曜の朝に届きます。届かない週は、deb2 の見張り(hikae-mimamori)が止まっています。"]
    return subject, "\n".join(head + access + [""] + backup + tail) + "\n"


def miru():
    t = now()
    rows = read_kiroku()
    since = (t - dt.timedelta(days=1)).replace(hour=5, minute=0, second=0)
    last = nights(rows, since)
    good = any(u == "hikae-daily" and r == "success" for _, u, r in last)
    write_row(t, "hikae-mimamori", "ok" if good else "alert")
    if good:
        seen = "\n".join(line(w, u, r) for w, u, r in last if u in NAMES)
        mail("昨夜の写しができました",
             f"{since:%m-%d %H:%M} からあとの知らせ:\n{seen}\n\n"
             "このメールは、写せた朝も写せなかった朝も、毎朝 5 時に届きます。"
             "届かない朝は、deb2 の見張りかメールが止まっています。\n")
    else:
        seen = "\n".join([line(w, u, r) for w, u, r in rows if u in NAMES][-8:]) or "(知らせがまだ一度もありません)"
        mail("昨夜の写しがありません",
             f"{since:%m-%d %H:%M} からあと、控えの機械から「毎晩の写しができました」の知らせが来ていません。\n"
             "控えの機械が起きなかった、HDD がつながっていない、deb2 に繋がらない、のどれかです。\n"
             f"直し方は {MANUAL} にあります。\n\n"
             f"最近の知らせ:\n{seen}\n")
    if t.weekday() == 0:
        mail(*week_report(t, rows), prefix="deb2: ")
    return 0


def main():
    what = sys.argv[1] if len(sys.argv) > 1 else ""
    if what == "shuu":
        subject, body = week_report(now(), read_kiroku())
        print("件名: deb2: " + subject + "\n\n" + body)
        return 0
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
