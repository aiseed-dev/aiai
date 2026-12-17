# aiseed.dev のメールサーバー

aiseed.dev のメールを、家の deb2 の Postfix と Dovecot で持ちます。外からのメールは Cloudflare の Email Routing が受け、
Worker が deb2 の受け口に渡します。送るのは deb2 から直接です。

- [設計書](docs/design.adoc): 形、名前、用意する物、順、設定
- [マニュアル](docs/manual.adoc): 動いているかを見る、届かないとき、送れないとき、利用者、名前の記録、証明書
- [使う人のマニュアル](docs/user-manual.adoc): アプリに入れる値、iPhone、パソコン、うまくいかないとき、パスワード
- 箱の控えは、[メールの控え](../hikae/)が夜ごとに取ります

| ファイル | deb2 で置く所 |
|---|---|
| [postfix-dovecot/dovecot.conf](postfix-dovecot/dovecot.conf) | `/etc/dovecot/dovecot.conf` |
| [postfix-dovecot/main.cf](postfix-dovecot/main.cf) | `/etc/postfix/main.cf`(`<家の固定の番地の逆引きの名前>` を替える) |
| [postfix-dovecot/master-cf.sh](postfix-dovecot/master-cf.sh) | 置かない。1 度打って `/etc/postfix/master.cf` を替える |
| [postfix-dovecot/opendkim.conf](postfix-dovecot/opendkim.conf) | `/etc/opendkim.conf` |
| [postfix-dovecot/sender_login.example](postfix-dovecot/sender_login.example) | `/etc/postfix/sender_login`(`<名前>` を替え、`postmap` を打つ) |
| [postfix-dovecot/virtual.example](postfix-dovecot/virtual.example) | `/etc/postfix/virtual`(同じ) |
| [mail-inbound](mail-inbound) | `/usr/local/sbin/mail-inbound`。Worker から届いたメールを Dovecot に LMTP で渡す受け口。決めた種類の添付だけを通し、疑わしいメールには印を付ける。標準ライブラリだけ |
| [postfix-dovecot/utagai.sieve](postfix-dovecot/utagai.sieve) | `/etc/dovecot/sieve/utagai.sieve`(置いたら `sievec` を打つ)。印の付いたメールを「疑わしい」に入れる |
| [test_mail_inbound.py](test_mail_inbound.py) | 受け口の添付の確かめと、疑わしいメールの印のテスト。`python3 kanri/mail/test_mail_inbound.py` |
| [mail-riyousha](mail-riyousha) | `/usr/local/sbin/mail-riyousha`。アドレスを作る、パスワードを替える、止める(マニュアルの 4)。標準ライブラリだけ |
| [test_mail_riyousha.py](test_mail_riyousha.py) | `mail-riyousha` のテスト。`python3 kanri/mail/test_mail_riyousha.py` |
| [mail-inbound.service](mail-inbound.service) | `/etc/systemd/system/` |
| [worker.js](worker.js) | Cloudflare の Email Worker(deb2 には置かない) |
| [mail-in-cert-hook](mail-in-cert-hook) | `/usr/local/sbin/mail-in-cert-hook`。certbot が `mail-in.aiseed.dev` の証明書を取り直したとき、Caddy の所に写して読み直させる |
