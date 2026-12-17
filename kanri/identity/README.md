# 開発者の ID

aiseed-dev の開発者に、`aiseed.dev` のアカウントを 1 人 1 つ発行します。1 つのアカウントで、メールと Web のツールに
サインインでき、そのアカウントを無効にすると、同じ日に全部が使えなくなります。Microsoft 365 で Entra ID が受け持つ役です。

ID は deb2 の OpenLDAP(slapd)に置き、Web には LemonLDAP::NG が OpenID Connect とパスキーでサインインを提供します。
メールは Dovecot が slapd で端末ごとのパスワードを検証します。どちらも Debian のパッケージです。PocketBase は、開発者が
1 人で 1.0 より前のバージョンで、ほかのツールに ID を提供するインターフェースも無いので、使いません。

- [設計書](docs/design.adoc): PocketBase とほかの候補を比べた結果、構成、ユーザーの追加と削除、バックアップ、構築の手順、決めたこと
- 設定ファイルとツール(`identity`)は、まだありません
