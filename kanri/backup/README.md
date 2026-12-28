# メールのバックアップ

deb2 のメールボックス、ファイルの共有、Forgejo、weather の観測データを、バックアップ機が夜ごとに Debian の rsnapshot で取りに行き、復元できるようにします。バックアップ機は、夜だけ RTC の自動起動で起動し、バックアップを終えたら電源を切ります。バックアップできなかった時は、deb2 の監視がメールで通知します。

- [設計書](docs/design.adoc): 構成と理由
- [マニュアル](docs/manual.adoc): インストール、毎日の確認、復元、設定の変更
- バックアップ対象は [targets.txt](targets.txt) に書き、`python3 kanri/backup/generate.py` で [rsnapshot.conf](rsnapshot.conf) と [ssh_config](ssh_config) を作ります
