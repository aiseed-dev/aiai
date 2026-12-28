# Linux の動画

Linux が初めての人が、Debian の PC で AI に仕事を頼み、AI が何をしたかを自分で確かめられるようになるための動画です。1 本 3〜5 分で、声と字幕が付きます。

| ファイル | 中身 |
|---|---|
| `video/script.py` | 14 本の台本。字幕と声は同じ文です。最後まで書いてあるのは `02-terminal` で、ほかは下書きです |
| `video/record.py` | 台本のコマンドを本当に動かして、結果を記録する。架空の人(hanako)の空のホームで動かし、ネットワークとこの PC のファイルは見せない(bubblewrap) |
| `video/make.py` | 声、画面、動画を作る |
| `video/page.html`、`video/shoot.mjs` | 画面の形と、それを撮るプログラム |

## 作り方

[VOICEVOX](https://voicevox.hiroshiba.jp/) のエンジンを PC で動かしておきます。文は外へ送りません。ほかに、Google Chrome、Node.js 22 以上、ffmpeg、bubblewrap を使います。

```bash
python3 linux/video/record.py ~/.cache/linux-video 02-terminal
python3 linux/video/make.py voice ~/.cache/linux-video 02-terminal
python3 linux/video/make.py shoot ~/.cache/linux-video 02-terminal
python3 linux/video/make.py join ~/.cache/linux-video 02-terminal
```

- `voice` は、声の読みをカナで出します。英字のコマンドは読み間違えやすいので、全部を見て、違う所は台本の `say` に読みを書きます。
- 動画のほかに、表紙の絵(`.jpg`)と字幕のファイル(`.vtt`)ができます。
- ffmpeg が PATH に無いときは、環境変数 `FFMPEG` に場所を書きます。

## 声

声は「VOICEVOX:四国めたん」です。声は CC BY 4.0 に含まれません。使うときは、[東北ずん子・ずんだもんプロジェクトの音源の規約](https://zunko.jp/con_ongen_kiyaku.html)に従い、声の名前を書きます。
