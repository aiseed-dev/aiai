# メールの控え

deb2 のメールの箱とファイルの共有を、控えの機械が夜ごとに Debian の rsnapshot で取りに行き、戻せるようにします。控えの機械は、夜だけ時計の目覚ましで起き、写し終えたら止まります。写せなかった時は、deb2 の見張りがメールで知らせます。

- [設計書](docs/design.adoc): 形と訳
- [マニュアル](docs/manual.adoc): 入れる、毎日見る、戻す、設定を替える
- 写す物は [utsusu.txt](utsusu.txt) に書き、`python3 kanri/hikae/tsukuru.py` で [rsnapshot.conf](rsnapshot.conf) と [ssh_config](ssh_config) を作ります
