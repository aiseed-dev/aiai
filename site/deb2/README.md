# aiai のサイトを deb2 で動かす

aiai のサイトとアプリ(https://aiai.aiseed.dev/)を、Google Cloud の VM から deb2 に移すときに置く物です。
deb2 で `sudo` を打つのは本人です。

| ファイル | deb2 で置く所 |
|---|---|
| `environment.yml` | 置かない。`aiai` の Miniforge で環境を作る |
| `aiai-site.service` | `/etc/systemd/system/`(サイトとアプリ。127.0.0.1:8020) |
| `aiai-kaiseki.service` | `/etc/systemd/system/`(読まれ方の受け口。127.0.0.1:8422。8420 は analytics.aiseed.dev が使っている) |
| `aiai-kaiseki-matome` の `.service` と `.timer` | `/etc/systemd/system/` |
| `aiai-deploy` | `/usr/local/sbin/aiai-deploy`(GitHub の main を `/home/aiai/aiai` に写す) |
| `aiai-deploy.service` | `/etc/systemd/system/`(写して、サイトを動かし直す) |
| `aiai.caddy` | `/etc/caddy/sites/aiai.caddy`(入れる前に `/var/log/caddy/aiai-access.log` を作るなら、持ち主を `caddy` にする) |

置き場所:

| 物 | 置き場所 |
|---|---|
| コード | `/home/aiai/aiai`(GitHub の main。`aiai-deploy` が写す) |
| 記録 | `/home/aiai/aiai-server/`(VM の `~/aiai-server/` から `shinsa/` を除いた物) |
| Gemini の鍵(`GOOGLE_API_KEY`。サイトの中の検索の AI と、毎日のまとめの所見が使う) | `/home/aiai/aiai-server/secrets.env`(持ち主 aiai、600) |
| Python | `/home/aiai/miniforge3/envs/aiai` |

## 順

1. 利用者 `aiai` を作り、Miniforge と Python の環境を入れる。
2. この置き場のファイルを置き、`aiai-deploy` で 1 回コードを写す。
3. VM の記録を deb2 に写す(1 回目)。
4. deb2 で動かし、`curl --resolve aiai.aiseed.dev:443:127.0.0.1 https://aiai.aiseed.dev/` でトップページが出ることを見る。
5. VM の `aiai-site`、`aiai-kaiseki`、毎日のタイマーを止め、記録をもう一度写す。
6. Cloudflare で `aiai.aiseed.dev` の A を家の外の番地に替え、Proxied にする。
7. AI が `aiai-deploy.service` だけを動かせるようにする(ai-readonly と sudoers に 1 行ずつ)。
8. 控えに `/home/aiai/aiai-server/` を足す。
9. 数日動かして困らなければ、VM を止める。

攻撃の記録(`tools/attacks.py`)は、deb2 では動かしません(2026-12-12)。
