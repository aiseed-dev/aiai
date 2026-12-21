# aiseed.dev のメールサーバー

aiseed.dev のメールを、家の deb2 の Postfix と Dovecot で持ちます。外からのメールは Cloudflare の Email Routing が受け、
Worker が deb2 の受信プログラム(`mail-inbound`)に渡します。送るのは deb2 から直接です。

- [設計書](docs/design.adoc): 構成、DNS 名、用意する物、手順、設定
- [マニュアル](docs/manual.adoc): 動いているかを見る、届かないとき、送れないとき、ユーザー、DNS レコード、証明書
- [使う人のマニュアル](docs/user-manual.adoc): アプリに入れる値、iPhone、パソコン(Thunderbird)、Android、うまくいかないとき、パスワード
- メールボックスのバックアップは、[メールのバックアップ](../backup/)が毎晩取ります

| ファイル | deb2 で置く所 |
|---|---|
| [postfix-dovecot/dovecot.conf](postfix-dovecot/dovecot.conf) | `/etc/dovecot/dovecot.conf` |
| [postfix-dovecot/main.cf](postfix-dovecot/main.cf) | `/etc/postfix/main.cf`(`<家の固定 IP アドレスの逆引きの名前>` を替える) |
| [postfix-dovecot/master-cf.sh](postfix-dovecot/master-cf.sh) | 置かない。1 度打って `/etc/postfix/master.cf` を替える |
| [postfix-dovecot/opendkim.conf](postfix-dovecot/opendkim.conf) | `/etc/opendkim.conf` |
| [postfix-dovecot/sender_login.example](postfix-dovecot/sender_login.example) | `/etc/postfix/sender_login`(`<名前>` を替え、`postmap` を打つ) |
| [postfix-dovecot/virtual.example](postfix-dovecot/virtual.example) | `/etc/postfix/virtual`(同じ) |
| [mail-inbound](mail-inbound) | `/usr/local/sbin/mail-inbound`。Worker から届いたメールを Dovecot に LMTP で渡す受信プログラム。決めた種類の添付だけを通し、疑わしいメールにはヘッダーを付ける。標準ライブラリだけ |
| [postfix-dovecot/suspicious.sieve](postfix-dovecot/suspicious.sieve) | `/etc/dovecot/sieve/suspicious.sieve`(置いたら `sievec` を打つ)。ヘッダーの付いたメールを「疑わしい」に入れる |
| [test_mail_inbound.py](test_mail_inbound.py) | `mail-inbound` の添付の確かめと、疑わしいメールのヘッダーのテスト。`python3 kanri/mail/test_mail_inbound.py` |
| [mail-user](mail-user) | `/usr/local/sbin/mail-user`。アドレスを作成する、パスワードを再設定する、削除する(マニュアルの 4)。標準ライブラリだけ |
| [test_mail_user.py](test_mail_user.py) | `mail-user` のテスト。`python3 kanri/mail/test_mail_user.py` |
| [mail-inbound.service](mail-inbound.service) | `/etc/systemd/system/` |
| [worker.js](worker.js) | Cloudflare の Email Worker(deb2 には置かない) |
| [mail-in-cert-hook](mail-in-cert-hook) | `/usr/local/sbin/mail-in-cert-hook`。certbot が `mail-in.aiseed.dev` の証明書を更新したとき、Caddy の所にコピーして再読み込みさせる |
