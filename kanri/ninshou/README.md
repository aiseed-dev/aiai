# 開発者の ID

aiseed-dev の開発者に、`aiseed.dev` のアカウントを 1 人 1 つ渡します。1 つのアカウントで、メール、Web の道具、
WireGuard に入れ、そのアカウントを止めると、同じ日に全部が止まります。Microsoft 365 で Entra ID が受け持つ役です。

ID は deb2 の OpenLDAP(slapd)に置き、Web には LemonLDAP::NG が OpenID Connect とパスキーでサインインを出します。
メールは Dovecot が slapd で機械ごとのパスワードを確かめます。どちらも Debian の部品です。PocketBase は、自分で作る
アプリの利用者のサインインに使います。

- [設計書](docs/design.adoc): PocketBase とほかの候補を比べた結果、形、人を足す・外す、控え、作る順、本人が決めること
- 設定のファイルと道具(`ninshou`)は、まだありません
