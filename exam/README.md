# 試験と AI の動画

AI の時代に、試験と、会社で必要な人がどう変わるかを、立体の動画で伝えます。1 本 1 分半ほどで、全部で 3 本です。

| id | 題 | 状態 |
|---|---|---|
| `1-chase` | カンニングのイタチごっこ | 動画にできます |
| `2-exam` | 聞いても書けない試験 | 台本の下書き。場面はまだありません |
| `3-work` | 会社で必要な人も、変わる | 台本の下書き。場面はまだありません |

特定の国、学校、人を責める動画にはしません。記事の文章と写真は使わず、出典を画面に出します。

## 作り方

声は [VOICEVOX](https://voicevox.hiroshiba.jp/) の四国めたんです。VOICEVOX を動かしてから、順に実行します。Python、Node.js 22、Google Chrome、ffmpeg を使います。
ffmpeg に PATH が通っていないときは、場所を `FFMPEG` に書きます。

```bash
python3 exam/video/build.py voice ~/.cache/exam-video 1-chase
python3 exam/video/build.py stills ~/.cache/exam-video 1-chase
python3 exam/video/build.py frames ~/.cache/exam-video 1-chase
python3 exam/video/build.py join ~/.cache/exam-video 1-chase
```

`stills` は、文ごとに 1 枚の画像を作ります。`frames` の前に、これで場面を見ます。`frames` は Chrome を同時に 8 つ動かします(`CHROMES` で変えられます)。

| ファイル | 中身 |
|---|---|
| `video/script.py` | 台本。文、読み方、場面、画面に出す事実 |
| `video/scene.js`、`scene.html` | 立体の場面と、字幕の画面 |
| `video/shoot3d.mjs` | コマを撮る |
| `video/build.py` | 声、コマ、動画。声の部分は `linux/video/make.py` を使います |
| `video/three.min.js` | three.js r128(MIT License、Copyright 2010-2021 Three.js Authors、https://threejs.org/) |

## 出典(2026-12-28 に確かめた)

- 香港の日本語能力試験、AI の眼鏡、会場の対策: 読売新聞 2026-12-27(https://topics.smt.docomo.ne.jp/article/yomiuri/world/yomiuri-20261227-GYT1T00131)
- 耳に埋め込んだという例: Khaleej Times 2022-03-02。インドの医学生が、問いただされて認めたと報じられたもので、ほかの確かめは見つかっていません。
  動画でも「報道」と書いています
- 「不正の問題」ではなく「評価設計の問題」、2 つの評価を組み合わせるシドニー大学の考え方: 吉田塁(東京大学)「生成AIの活用 学習評価」2026 年 4 月
- 声の利用規約: https://zunko.jp/con_ongen_kiyaku.html
