# 夜ごとの控え

バックアップは、元が無くなったときに戻すための物です。要るのは 3 つです。夜ごとに写す、止まったら知らせる、
時々本当に戻せるかを見る。写すのは Debian の rsnapshot(apt で入る)にし、足りない 2 つを、このフォルダーの
小さな物で足します。

## なぜ rsnapshot か

自分で作ったプログラム(hikae.py、約 700 行)と比べて、rsnapshot にしました(2026-12-07)。

| 観点 | rsnapshot | 足す物 |
|---|---|---|
| 夜ごとに写す、時を遡る | `retain` で、2 週間は毎日、2 か月までは週に 1 つ、1 年までは月に 1 つ。前の日と同じファイルはハードリンクで、場所を取りません | — |
| 元と一緒に無くならない | 控えの機械から取りに行きます。各機械の鍵を `rrsync -ro /`(読むだけ)に縛っても、rsnapshot の既定の引数で写せます | — |
| このソフトが無くても戻せる | 写しは、機械の上と同じ場所の形のふつうのフォルダーです。`cp` や `rsync` で戻せます | — |
| 直しと検査 | Debian が保守し、自動の更新で直しが入ります(Debian 13 は 1.5.1-1)。こちらが検査するのは、設定と、足す小さな物だけです | — |
| HDD が無い夜に、OS の盤を埋めない | 写し先を HDD の中のフォルダーにし、`no_create_root 1` で作らせません | systemd で、写す前に `mountpoint` を確かめて止めます |
| 止まったら知らせる | 知らせる仕組みはありません | systemd の 1 行で、毎回、よいときも欠けたときも人に届けます。知らせが来ない夜は、止まっています |
| 本当に戻せるかを見る | ありません | 月に 1 度、`kurabe.py` が、最新の写しと元の機械を `rsync --checksum` で比べます(元は読むだけ) |

出典: Debian「Package: rsnapshot (1.5.1-1)」(https://packages.debian.org/trixie/rsnapshot)、rsnapshot(1) の
説明書(https://manpages.debian.org/trixie/rsnapshot/rsnapshot.1.en.html)。2026-12-07 に確かめた。

写す物は、作り直せないデータだけです。コードは別の置き場にあり、機械は入れ直す手順で作り直すので、写しません。
どれが作り直せないかはデータを持つ側が決め、その場所を設定に 1 行ずつ書きます。データベースは、書かれている途中に
写すと壊れた写しになるので、持つ側が控えの時刻(3 時)より前に書き出し(SQLite なら `sqlite3 元.db ".backup 写し.db"`)、
書き出したフォルダーを写します。

## 入れる順

1 つ打ったら、結果を見てから次に進みます。番地と名前は、`rsnapshot.conf` の架空の物を、自分の物に読み替えます。

### 1. 控えの盤を用意する

写し先は、OS の盤とは別の HDD(続けて書き込むので CMR の物)にし、ext4 にして `/srv/hikae` につなぎます。
`/dev/sdX` は、`lsblk` で見た、その HDD の名前に読み替えます。中身は消えます。

```bash
sudo mkfs.ext4 -L hikae /dev/sdX
sudo mkdir -p /srv/hikae
echo 'LABEL=hikae /srv/hikae ext4 noatime,nofail,x-systemd.device-timeout=10s 0 2' | sudo tee -a /etc/fstab
sudo mount /srv/hikae
sudo mkdir /srv/hikae/rsnapshot
```

`nofail` があるので、HDD が壊れても、控えの機械は止まらずに起動し、ssh で入れます。

### 2. rsnapshot と設定を置く

```bash
sudo apt install rsnapshot
sudo cp kanri/hikae/rsnapshot.conf /etc/rsnapshot.conf      # 番地と写す物を直す。項目の間はタブ
sudo install -m 755 kanri/hikae/kurabe.py /usr/local/sbin/hikae-kurabe
sudo ssh-keygen -t ecdsa -b 384 -N '' -C hikae -f /root/.ssh/hikae
```

### 3. 各機械に、取りに来る鍵を置く

各機械の root の `/root/.ssh/authorized_keys` に、次の 1 行を足します。`192.0.2.4` は控えの機械の番地、その後ろは
控えの機械の `/root/.ssh/hikae.pub` の中身です。

```
command="/usr/bin/rrsync -ro /",restrict,from="192.0.2.4" ecdsa-sha2-nistp384 AAAA... hikae
```

各機械の sshd に、root は `command=` の付いた鍵でだけ入れる設定を足します。

```bash
echo 'PermitRootLogin forced-commands-only' | sudo tee /etc/ssh/sshd_config.d/05-hikae.conf
sudo sshd -t && sudo systemctl reload ssh
```

`AllowUsers` を使っている機械では、同じファイルに、今の利用者に `root@192.0.2.4` を足した `AllowUsers` の行も書きます。

### 4. 機械の鍵を、控えの機械に書く

各機械の画面で `ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub` を打って出た指紋と、控えの機械で次の 1 行目を
打って出た指紋が同じなら、2 行目で書きます。

```bash
ssh-keyscan -t ed25519 192.0.2.3 | ssh-keygen -lf -
ssh-keyscan -t ed25519 192.0.2.3 | sudo tee -a /root/.ssh/known_hosts
```

### 5. 試す

```bash
sudo rsnapshot configtest
sudo rsnapshot -t daily
sudo rsnapshot daily
sudo python3 /usr/local/sbin/hikae-kurabe
```

`configtest` は設定の誤り(タブでなく空白、など)を、`-t` は動かす命令を出すだけで、何も写しません。3 行目で
`/srv/hikae/rsnapshot/daily.0/<機械>/` の下に写り、4 行目で元と比べます。

### 6. 知らせる命令を置く

`/usr/local/sbin/hikae-shirase` に、1 つ目の引数を件名、標準入力を本文として人に届ける命令を置きます。控えの機械から
出せる物(メールを出す命令、スマートフォンに知らせる命令など)にします。

### 7. 毎晩写し、毎月比べる

```bash
sudo cp kanri/hikae/hikae-*.service kanri/hikae/hikae-*.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now hikae-daily.timer hikae-weekly.timer hikae-monthly.timer hikae-kurabe.timer
```

写すのは毎晩 3 時です。週と月の分は、その少し前に、日の分から移します。比べるのは、毎月の初めの日曜の 5 時です。
どれも、終わるたびに知らせが届きます。

### 8. 絞る

ここまで動くのを確かめてから、控えの機械に入る道(ssh は管理の機械からだけ)と、出る道(各機械の 22 番、知らせの先、
DNS、時刻、更新)を絞ります。防火壁を替える命令は、機械の前か、許す番地から打ちます。許していない番地からの ssh の
中で防火壁を作り直すと、その ssh が切れて、戻せなくなります。

## 戻す

```bash
sudo rsync -aH --numeric-ids /srv/hikae/rsnapshot/daily.0/server1/home/mise/mise-server/hikae/ 戻す先/
```

`daily.0` が昨夜、`daily.1` がその前の夜、`weekly.0` が先週です。

## 別の場所の写し

控えの機械と元の機械が同じ建物にあると、火事と盗難で一緒に無くなります。時々、別の HDD(ext4)をつないで写し、
外して別の場所に置きます。`-H` で、日ごとのハードリンクを保って写すので、場所を取りません。

```bash
sudo mount /dev/sdY /media/soto
sudo rsync -aH --numeric-ids --delete /srv/hikae/rsnapshot/ /media/soto/rsnapshot/
sudo umount /media/soto
```
