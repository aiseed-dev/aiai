# 夜ごとの控え(hikae)

バックアップは、元が無くなったときに戻すための物です。形は、すべてここから決まります。控えの機械が、夜ごとに
ほかの機械へ入り、作り直せないデータだけを、読むだけで写します。プログラムは [tools/hikae.py](../../tools/hikae.py)
で、Python の標準ライブラリと、rsync、ssh だけで動きます。

## バックアップのソフトの性格と、hikae の形

| 性格 | hikae の形 |
|---|---|
| **戻せたことで確かめる。** 写せたことは目的ではありません | 戻す命令(`modosu`)を持ちます。毎週、そろった最後の日を実際に別のフォルダーに戻し、元の機械と中身を比べます(`kurabe`)。その夜の後に元で替わった物は、問題にしません |
| **元と一緒に無くならない。** 元が壊れても、乗っ取られても、消されても、控えは残ります | 控えは別の機械の、OS とは別の盤に置き、控えの機械から取りに行きます。元の機械に置く鍵は `rrsync -ro /`(読むだけ。書けない、消せない、ほかの命令は動かない)に縛るので、元の機械からは控えに届きません。火事と盗難には、時々つなぐ別の盤に `utsusu` で写し、別の場所に置きます |
| **時を遡れる。** 間違って消したことや、暗号化して脅す攻撃には、何日も後に気づきます | 1 日に 1 つのフォルダーを、2 週間は毎日、2 か月までは週に 1 つ、その後は月に 1 つ取っておきます。写し先が btrfs なら、1 つの木に写し、毎晩、読むだけのスナップショットにします。毎日少し替わる大きなファイル(データベースの書き出し、メールの箱)も、替わった所だけが増えます。btrfs でなければ、前の日と同じファイルを前の日の物へのハードリンクにします。欠けのあった夜の後は、古い日を消しません |
| **人が見ないで長く動き、止まったら届ける。** 黙って止まるのが、一番悪いことです | 毎回の結果を `toru.json`、`kurabe.json` に書き、控えの外の受け口に送れます。欠けたときは `notify_command` が動きます。結果が届かなくなったことは、受け口の側の `miru --max-age-hours` が見つけます |
| **一番悪いときに開けられる。** 要るのは、元が壊れたときです | 盤は暗号化せず、物として守ります。写しはふつうのファイルで、機械の上と同じ場所の形です。btrfs のスナップショットも、ふつうのフォルダーとして見えます。日ごとの `SHA256SUMS` は `sha256sum -c` で確かめられ、戻すのは `rsync` か `cp` でできます。このソフトが無くても戻せます |
| **写しが正しい形である。** データベースは、書かれている途中に写すと、壊れた写しになります | データベースは、持つ側がアプリの手で書き出してから写します。新しく写した SQLite のファイルは `PRAGMA quick_check` で確かめます。空の写しは欠けにします。その日がすべてそろったかを、日ごとの `kiroku.json` に書きます。盤は、月に 1 度、全部を読んで確かめます(`kensa`。btrfs なら `btrfs scrub`)。`kurabe` が読むのは最後の日だけなので、古い日にしか無い所の傷みは、これで見つけます |
| **写すのは、作り直せない物だけ。** 機械は入れ直す手順で作り直し、コードは別の置き場にあります | 写す物の一覧は、プログラムにも設定にも書きません。データを持つ側が、データのある機械に宣言を置きます |
| **小さく、読める。** 控えのソフトは全部のデータを読めるので、一番重い権限を持ちます | 控えの機械で root で動くのは `hikae.py` の 1 つのファイルだけです。外の部品を使いません。報告の受け口(`hikae_uketoru.py`)は、別のファイルにして、別の機械で動かします |

## データを持つ側がすること

データのある機械に、宣言のファイルを 1 つ置きます。名前は、持つ側の名前にします。

| 置き場所 | 書ける場所 |
|---|---|
| `/etc/hikae.d/<名前>.txt` | その機械のどこでも(root が置く) |
| `/home/<利用者>/.config/hikae.d/<名前>.txt` | `/home/<利用者>` の中だけ(その利用者が置ける) |

```
# 見本の店(架空): 予約と売上の記録。作り直せない
/home/mise/mise-server/hikae
- *.tmp
/home/mise/mise-server/shashin
```

- 1 行に 1 つ、`/` から始まる場所を書きます。フォルダーでもファイルでもかまいません
- `- ` で始まる行は、その上の場所から外す物です(rsync の形。`/` から始めると、その上の場所から数えます)
- `#` から後は、説明です
- データベースは、控えの時刻(既定は 3 時)より前に、持つ側の timer で書き出し、書き出したフォルダーを宣言します。
  SQLite なら `sqlite3 元.db ".backup hikae/元.db"` です。`-wal` が隣にある写しには、途中の写しかもしれないと注意が出ます
- 宣言した場所が無いとき、空のときは、欠けとして届きます

## 入れる順

先に、動くのを確かめられる形で入れ、結果が外から見えるようにしてから、絞ります。打つのは、控えの機械と、
各機械の root の所だけです。1 つ打ったら、結果を見てから次に進みます。番地と名前は、`hikae.example.toml` の
架空の物を、自分の物に読み替えます。

### 1. 控えの盤を用意する

写し先は、OS の盤とは別の HDD にします。続けて書き込むので、CMR の物を選びます。盤を btrfs にし、zstd で縮めて
`/srv/hikae` につなぎます。`/dev/sdX` は、`lsblk` で見た、その HDD の名前に読み替えます。中身は消えます。

```bash
sudo apt install btrfs-progs
sudo mkfs.btrfs -L hikae /dev/sdX
sudo mkdir -p /srv/hikae
echo 'LABEL=hikae /srv/hikae btrfs compress=zstd,noatime,nofail,x-systemd.device-timeout=10s 0 0' | sudo tee -a /etc/fstab
sudo mount /srv/hikae
```

`nofail` があるので、HDD が壊れても、控えの機械は止まらずに起動し、ssh で入れます。HDD がつながっていない夜は、
`/srv/hikae` が OS の盤の上のただのフォルダーになります。そのときは、OS の盤を埋めないよう、写さずに欠けとして
知らせます。設定の `layout = "btrfs"` があると、btrfs でない盤にも写しません。

別の場所に置く盤も、同じように btrfs にします(つなぐ所は `/etc/fstab` に書かず、つないだときに `mount` します)。
盤を btrfs にしないときは、設定を `layout = "hardlink"` にすると、ハードリンクの形で動きます。

### 2. 控えの機械に、プログラムと設定を置く

```bash
sudo apt install rsync python3
sudo install -m 755 tools/hikae.py /usr/local/sbin/hikae.py
sudo install -d -m 700 /etc/hikae
sudo install -m 600 kanri/hikae/hikae.example.toml /etc/hikae/hikae.toml   # 番地と名前を直す
sudo ssh-keygen -t ecdsa -b 384 -N '' -C hikae -f /root/.ssh/hikae
sudo python3 /usr/local/sbin/hikae.py kagi --from 192.0.2.4               # 控えの機械の番地
```

最後の命令が、各機械に置く 1 行を出します。公開してよい値です。

### 3. 各機械に、取りに来る鍵を置く

各機械の root で、2 の 1 行を `/root/.ssh/authorized_keys` に足し、sshd に設定を 1 つ足します。

```bash
echo 'PermitRootLogin forced-commands-only' | sudo tee /etc/ssh/sshd_config.d/05-hikae.conf
sudo sshd -t && sudo systemctl reload ssh
```

`AllowUsers` を使っている機械では、同じファイルに、今の利用者に `root@192.0.2.4`(控えの機械の番地)を足した
`AllowUsers` の行も書きます。`sudo sshd -T -C user=root,host=hikae,addr=192.0.2.4 | grep -E 'permitrootlogin|allowusers'` で、
`forced-commands-only` と root が入っていることを見ます。`rrsync` は rsync の包みに入っています(`/usr/bin/rrsync`)。

### 4. 機械の鍵を、控えの機械に書く

違う機械に繋がないために、各機械の機械の鍵を、控えの機械の `known_hosts` に書きます。各機械の画面で
`ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub` を打って出た指紋と、控えの機械で次の 1 行目を打って出た指紋が
同じなら、2 行目で書きます。

```bash
ssh-keyscan -t ed25519 192.0.2.3 | ssh-keygen -lf -
ssh-keyscan -t ed25519 192.0.2.3 | sudo tee -a /etc/hikae/known_hosts
```

### 5. 試す(何も写さない)

```bash
sudo python3 /usr/local/sbin/hikae.py tameshi
```

機械ごとに、入れたか、どの宣言があったか、宣言の誤り、場所ごとの数と大きさが出ます。入れないときは、訳
(機械の鍵が無い、取りに行く鍵が無い、22 番に届かない)と直し方が出ます。宣言がまだ無い機械は「宣言 0」なので、
データを持つ側に置いてもらいます。

### 6. 1 回写して、1 回戻す

```bash
sudo python3 /usr/local/sbin/hikae.py toru
sudo python3 /usr/local/sbin/hikae.py kurabe
sudo python3 /usr/local/sbin/hikae.py miru
```

HDD がつながっていないと、`toru` は写さずに「盤がつながっていません」と出します。
`/srv/hikae/<日付>/<機械>/` の下に、機械と同じ場所の形で写ります。`kurabe` は、その日を `/srv/hikae/.kurabe/` に
戻し、`SHA256SUMS` で確かめ、元の機械と中身を比べてから、戻した物を消します。元は読むだけです。違ったファイルの名前は
`kurabe.json` に入り、`miru` と受け口に届きます。`--day`、`--machine`、`--path` で、1 日、1 つの機械、1 つの場所に絞れます。

### 7. 毎晩写し、毎週戻し、毎月盤を調べる

```bash
sudo install -m 644 kanri/hikae/hikae*.service kanri/hikae/hikae*.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now hikae.timer hikae-kurabe.timer hikae-kensa.timer
```

写すのは毎晩 3 時、戻して比べるのは毎週日曜の 5 時、盤を調べるのは毎月 1 日の 6 時です。

### 8. 結果を外に出し、止まったら届ける

控えの機械の中だけに結果があると、止まった訳が外から見えません。受け口を、控えの機械から届く別の機械に置き、
Caddy などの後ろで動かします。

```bash
python3 tools/hikae_uketoru.py --out /var/lib/hikae-uketori --token-file /etc/hikae/report_token --port 8430
```

控えの機械の設定の `report_url` と `report_token_file` に、その URL と同じ鍵のファイルを書きます。受け口の
フォルダーに、最後の `toru.json`、`kurabe.json` と、日ごとの物が入ります。

受け口の機械では、毎朝、次を timer で動かします。控えの結果が 26 時間より古いとき、戻して比べた結果が 8 日より
古いとき、盤を調べた結果が 32 日より古いとき、欠けがあったときに、設定の `notify_command` が結果の文を受け取って動きます。

```bash
python3 tools/hikae.py --config /etc/hikae/shirase.toml miru --dir /var/lib/hikae-uketori --max-age-hours 26 --kurabe-max-age-days 8 --kensa-max-age-days 32 --notify
```

`shirase.toml` には `notify_command` だけを書きます。その機械で人に届く物(メールを出す命令など)にします。

### 9. 絞る

ここまで動くのを確かめてから、控えの機械に入る道(ssh は管理の機械からだけ)と、出る道(各機械の 22 番、受け口、
DNS、時刻、更新)を絞ります。防火壁を替える命令は、機械の前か、許す番地から打ちます。許していない番地からの
ssh の中で防火壁を作り直すと、その ssh が切れて、戻せなくなります。

## 戻す

```bash
sudo python3 /usr/local/sbin/hikae.py modosu --machine server1 --path /home/mise/mise-server/hikae --to 戻す先
```

`--day` を付けないと、そろった最後の日から戻します。このソフトが無いときも、写しはふつうのファイルなので、
そのまま戻せます。

```bash
cd /srv/hikae/2026-12-01 && sha256sum --quiet -c SHA256SUMS
sudo rsync -aHAX --numeric-ids /srv/hikae/2026-12-01/server1/home/mise/mise-server/hikae 戻す先/
```

どの日がそろっているかは、`hikae.py miru` か、その日の `kiroku.json` の `"ok"` で見ます。

## 別の場所の写し

控えの機械と元の機械が同じ建物にあると、火事と盗難で一緒に無くなります。時々、別の盤をつないで写し、外して
別の場所に置きます。

```bash
sudo mount /dev/sdY /media/soto
sudo python3 /usr/local/sbin/hikae.py utsusu --to /media/soto/hikae
sudo umount /media/soto
```

写す先が OS の盤や控えの盤の上なら(別の盤がつながっていないなら)、写しません。btrfs のときは、前に写した日との違いだけを `btrfs send` で送ります。btrfs でないときは、`rsync -H` で、日ごとの
ハードリンクを保って写します。どちらも、取っておく日は控えの盤と同じです。
