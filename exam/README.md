# 試験と AI の動画

AI の時代に、試験と、会社で必要な人がどう変わるかを、立体の動画で伝えます。1 本 1 分半ほどで、全部で 3 本です。

| id | 題 | 状態 |
|---|---|---|
| `1-chase` | カンニングのイタチごっこ | 動画にできます |
| `2-exam` | 聞いても書けない試験 | 動画にできます |
| `3-work` | 会社で必要な人も、変わる | 動画にできます |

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

`stills` は、文ごとに 1 枚の画像を作ります。`frames` の前に、これで場面を見ます。`frames` は Chrome を同時に 4 つ動かします(`CHROMES` で変えられます)。1 つの Chrome が CPU をいくつも使うので、増やしすぎず、1 本ずつ撮ります。

| ファイル | 中身 |
|---|---|
| `video/script.py` | 台本。文、読み方、場面、画面に出す事実 |
| `video/scene.js` | 立体の場面の土台(人、机、カメラ)と、1 本目の場面 |
| `video/scenes23.js` | 2 本目と 3 本目の場面 |
| `video/scene.html` | 字幕と題の画面 |
| `video/shoot3d.mjs` | コマを撮る |
| `video/build.py` | 声、コマ、動画。声の部分は `linux/video/make.py` を使います |
| `video/three.min.js` | three.js r128(MIT License、Copyright 2010-2021 Three.js Authors、https://threejs.org/) |

## 出典(2026-12-28 に確かめた)

- 香港の日本語能力試験、AI の眼鏡、会場の対策: 読売新聞 2026-12-27(https://topics.smt.docomo.ne.jp/article/yomiuri/world/yomiuri-20261227-GYT1T00131)
- 耳に埋め込んだという例: Khaleej Times 2022-03-02。インドの医学生が、問いただされて認めたと報じられたもので、ほかの確かめは見つかっていません。
  動画でも「報道」と書いています
- 「不正の問題」ではなく「評価設計の問題」、2 つの評価を組み合わせるシドニー大学の考え方: 吉田塁(東京大学)「生成AIの活用 学習評価」2026 年 4 月(https://genai.t.u-tokyo.ac.jp/assets/materials/02_01_%E6%B4%BB%E7%94%A8%E3%81%AB%E3%81%A4%E3%81%84%E3%81%A6_06_%E5%AD%A6%E7%BF%92%E8%A9%95%E4%BE%A1.pdf)。
  シドニー大学の元の文章(Liu & Bridgeman 2023)は読んでいないので、動画でも「吉田准教授の資料より」と書いています
- 3 本目は aiai の考えをまとめた物で、出典はありません。場面の人、会社、AI の答えは架空です
- 声の利用規約: https://zunko.jp/con_ongen_kiyaku.html
