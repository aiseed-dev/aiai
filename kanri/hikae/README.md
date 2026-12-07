# 夜ごとの控え(hikae)

控えの機械が、夜ごとに、ほかの機械へ入り、作り直せないデータだけを読むだけで写します。プログラムは
[tools/hikae.py](../../tools/hikae.py) です(Python の標準ライブラリと、rsync、ssh だけで動きます)。

## 決まり

- **控えの機械が取りに行きます。** 各機械は、控えの機械の鍵を、`rrsync -ro /`(読むだけ。書けない、消せない、
  ほかの命令は動かない)に縛って置きます。各機械からは、控えに届きません。1 台が破られても、控えは消されません
- **何を写すかは、データを持つ担当が決めます。** プログラムにも設定にも、写す場所を書きません。担当が、
  データのある機械に宣言のファイルを置き、そこに書いた場所だけを写します
- **コードは写しません。** コードはリポジトリにあり、機械は入れ直す手順で作り直します
- **設定してから絞ります。** 先に、動くのを確かめられる形で入れ、結果が控えの外から見えるようにしてから、
  入る道と出る道を絞ります
- **欠けたら、人に届けます。** 結果は毎回、控えの外に送れます。届かなくなったことも、受ける側で分かります

## データを持つ担当がすること

データのある機械に、宣言のファイルを 1 つ置きます。名前は担当の名前にします。

| 置き場所 | 書ける場所 |
|---|---|
| `/etc/hikae.d/<担当>.txt` | その機械のどこでも(root が置く) |
| `/home/<利用者>/.config/hikae.d/<担当>.txt` | `/home/<利用者>` の中だけ(その利用者が置ける) |

```
# 見本の店: 予約と売上の記録(作り直せない)
/home/mise/mise-server/hikae
- *.tmp
/home/mise/mise-server/shashin
```

- 1 行に 1 つ、`/` から始まる場所を書きます。フォルダーでもファイルでもかまいません
- `- ` で始まる行は、その上の場所から外す物です(rsync の形。`/` から始めると、その上の場所から数えます)
- `#` から後は、説明です
- **SQLite は、書かれている途中の物を写しません。** 担当が、控えの時刻(既定は 3 時)より前に、自分の
  timer で `sqlite3 元.db ".backup hikae/元.db"` の写しを作り、その写しのフォルダーを宣言します。
  hikae.py は、新しく写した SQLite のファイルを `PRAGMA quick_check` で確かめ、壊れていれば欠けとして知らせます。
  `-wal` が隣にあれば、途中の写しかもしれないと注意を出します
- 宣言した場所が無い、または空のときも、欠けとして知らせます(盤が繋がっていないときなど)

## 入れる順

本人が打つのは、控えの機械と、各機械の root の所だけです。1 つ打ったら、結果を見てから次に進みます。
番地と名前は、`hikae.example.toml` の架空の物を、自分の物に読み替えます。

### 1. 控えの機械に、プログラムと設定を置く

```bash
sudo apt install rsync python3
sudo install -m 755 tools/hikae.py /usr/local/sbin/hikae.py
sudo install -d -m 700 /etc/hikae
sudo install -m 600 kanri/hikae/hikae.example.toml /etc/hikae/hikae.toml   # 番地と名前を直す
sudo ssh-keygen -t ecdsa -b 384 -N '' -C hikae -f /root/.ssh/hikae
sudo python3 /usr/local/sbin/hikae.py kagi --from 192.0.2.4               # 控えの機械の番地
```

最後の命令が、各機械に置く 1 行を出します。公開してよい値です。

### 2. 各機械に、取りに来る鍵を置く

各機械の root で、1 の 1 行を `/root/.ssh/authorized_keys` に足し、sshd に 1 つ設定を足します。

```bash
echo 'PermitRootLogin forced-commands-only' | sudo tee /etc/ssh/sshd_config.d/05-hikae.conf
sudo sshd -t && sudo systemctl reload ssh
```

`AllowUsers` を使っている機械では、同じファイルに、今の利用者に `root@192.0.2.4`(控えの機械の番地)を足した
`AllowUsers` の行も書きます。`sudo sshd -T -C user=root,host=hikae,addr=192.0.2.4 | grep -E 'permitrootlogin|allowusers'` で、
`forced-commands-only` と root が入っていることを見ます。`rrsync` は rsync の包みに入っています(`/usr/bin/rrsync`)。

### 3. 機械の鍵を、控えの機械に書く

違う機械に繋がないために、各機械の機械の鍵を、控えの機械の `known_hosts` に書きます。各機械の画面で
`ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub` を打って出た指紋と、控えの機械で次を打って出た指紋が
同じなら、書きます。

```bash
ssh-keyscan -t ed25519 192.0.2.3 | ssh-keygen -lf -
ssh-keyscan -t ed25519 192.0.2.3 | sudo tee -a /etc/hikae/known_hosts
```

### 4. 試す(何も写さない)

```bash
sudo python3 /usr/local/sbin/hikae.py tameshi
```

機械ごとに、入れたか、どの宣言があったか、宣言の誤り、場所ごとの数と大きさが出ます。入れないときは、
訳(機械の鍵が無い、取りに行く鍵が無い、22 番に届かない)と、直し方が出ます。宣言がまだ無い機械は「宣言 0」です。
データを持つ担当に、宣言を置いてもらいます。

### 5. 1 回、手で写す

```bash
sudo python3 /usr/local/sbin/hikae.py toru
sudo python3 /usr/local/sbin/hikae.py miru
```

`/srv/hikae/<日付>/<機械>/` の下に、機械と同じ場所の形で写ります。前の日と同じファイルは、前の日の物への
ハードリンクなので、盤を使いません。その日の `kiroku.json` に、宣言、写した場所、欠けが入ります。

### 6. 毎晩動かす

```bash
sudo install -m 644 kanri/hikae/hikae.service kanri/hikae/hikae.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now hikae.timer
```

### 7. 結果を外に出し、止まったら届ける

控えの機械の中だけに結果があると、止まった訳が外から見えません。受け口を、控えの機械から届く所に置きます。
受け口の機械で次を動かし、Caddy などの後ろに置きます。

```bash
python3 tools/hikae.py uketoru --out /var/lib/hikae-uketori --token-file /etc/hikae/report_token --port 8430
```

控えの機械の設定の `report_url` と `report_token_file` に、その URL と同じ鍵のファイルを書きます。毎回の結果が、
受け口の `status.json` と `<日付>.json` に入ります。

受け口の機械では、毎朝、次を timer で動かします。最後の結果が 26 時間より古いとき(控えの機械が止まった、
網が切れたなど)と、欠けがあったときに、設定の `notify_command` が、結果の文を受け取って動きます。

```bash
python3 tools/hikae.py --config /etc/hikae/shirase.toml miru --status /var/lib/hikae-uketori/status.json --max-age-hours 26 --notify
```

`notify_command` は、その機械で人に届く物(メールを出す命令など)にします。控えの機械の設定にも書くと、
欠けがあった夜に、控えの機械からも動かします。

### 8. 絞る

ここまで動くのを確かめてから、控えの機械に入る道(ssh は管理の機械からだけ)と、出る道(各機械の 22 番、受け口、
DNS、時刻、更新)を絞ります。防火壁を替える命令は、機械の前か、許す番地から打ちます。許していない番地からの ssh の
中で防火壁を作り直すと、その ssh が切れて、戻せなくなります。

## 戻す

写しは、機械と同じ場所の形なので、そのまま写し戻せます。

```bash
sudo rsync -aHAX --numeric-ids /srv/hikae/2026-12-01/server1/home/mise/mise-server/hikae/ 戻す先/
```

どの日がそろっているかは、`hikae.py miru` か、その日の `kiroku.json` の `"ok"` で見ます。
