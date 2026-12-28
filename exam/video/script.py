# SPDX-License-Identifier: AGPL-3.0-or-later
"""Three videos about examinations in the time of AI: what is said, and which 3D scene is on the screen.

A line is L(caption, scene, ...). `say` changes only the reading, `pause` waits after the line,
`step` names the moment for the scene (see scenes23.js),
`note` is a small sign on the picture ([line, ...]), used for the facts, which all have a source below.
The scenes are drawn by scene.js, which knows each line by its number.
"""


def L(caption, scene, **k):
    return {"caption": caption, "scene": scene, **k}


VOICE = {"speaker": 2, "name": "VOICEVOX:四国めたん"}

HONGKONG = ["2026年12月6日 香港の日本語能力試験", "40人の受験資格を取り消し"]
TODAI = ["東京大学 吉田塁准教授の資料(2026年4月)", "「不正の問題」ではなく「評価設計の問題」"]
SYDNEY = ["シドニー大学の考え方(吉田准教授の資料より)", "2つの評価を組み合わせる"]
INDIA = ["2022年 インドの医学生の例", "本人が認めた、と報じられた"]

VIDEOS = [
    {"id": "1-chase", "title": "カンニングのイタチごっこ", "cover": 16, "lines": [
        L("試験の会場です。みんな、静かに解いています。", "hall"),
        L("この人も、問題を読んでいるように見えます。", "hero"),
        L("でも耳の中に、米粒ほどのイヤホンがあります。", "ear", say="でも、耳の中に、こめつぶほどのイヤホンがあります。", pause=.6),
        L("外にいるだれかが、答えを読み上げています。", "ear"),
        L("2026年12月、香港であった試験です。", "hall2", say="にせんにじゅうろくねん、じゅうにがつ、香港であった試験です。", note=HONGKONG),
        L("不正が見つかり、40人が受験資格を失いました。", "hall2", say="不正が見つかり、よんじゅうにんが、受験資格を失いました。", note=HONGKONG, pause=.5),
        L("眼鏡を使う人も、見つかっています。", "glasses", say="めがねを使う人も、見つかっています。"),
        L("AIが問題を読み、答えをレンズに映します。", "glasses", say="エーアイが問題を読み、答えをレンズに映します。", pause=.5),
        L("見つける側も、道具を増やします。", "gate"),
        L("入り口で眼鏡を預かり、顔を確かめます。", "gate", say="入り口でめがねを預かり、顔を確かめます。"),
        L("AIのカメラが、頭の動きまで見張ります。", "watch", say="エーアイのカメラが、頭の動きまで見張ります。", pause=.4),
        L("すると隠す側は、もっと小さくします。", "small", say="すると、隠すがわわ、もっと小さくします。", note=["いちばん右の白い粒が、米粒"], pause=.5),
        L("耳に埋め込んだ、という報道までありました。", "implant", note=INDIA, pause=.5),
        L("体の中は、持ち物検査では分かりません。", "implant", note=INDIA),
        L("見つける。隠す。また見つける。", "stairs"),
        L("終わりのない、イタチごっこです。", "stairs", pause=.6),
        L("見張るほど、まじめな人まで疑われます。", "many"),
        L("ここで、見方を変えてみます。", "paper"),
        L("なぜ、イヤホンで答えられるのでしょう。", "paper"),
        L("答えが、短い言葉で決まっているからです。", "paper", pause=.4),
        L("聞けば書ける。だから、聞く人が出ます。", "paper"),
        L("変えるのは、見張り方でしょうか。", "turn"),
        L("それとも、試験のほうでしょうか。", "turn", pause=1),
        L("次の動画で、聞いても書けない試験を考えます。", "turn"),
    ], "sources": ["出典 読売新聞 2026年12月27日、Khaleej Times 2022年3月2日"]},

    {"id": "2-exam", "title": "聞いても書けない試験", "cover": 45, "lines": [
        L("答えを聞けば書ける試験は、AIに弱い試験です。", "paper2", say="答えを聞けば書ける試験わ、エーアイに弱い試験です。"),
        L("東京大学の先生の資料に、こうあります。", "paper2", note=TODAI),
        L("不正の問題ではなく、評価の作り方の問題だと。", "paper2", note=TODAI, pause=.5),
        L("では、こういう試験はどうでしょう。", "workshop"),
        L("資料も、AIも、使ってかまいません。", "workshop", step="books", say="資料も、エーアイも、使ってかまいません。"),
        L("身の回りの困りごとを、1つ選びます。", "workshop", step="trouble", say="みのまわりの困りごとを、ひとつ選びます。"),
        L("それを助ける物を、自分で作ります。", "workshop", step="make", pause=.6),
        L("出すのは、作った物だけではありません。", "log"),
        L("何を頼み、何を直したかも、一緒に出します。", "log", step="cards", pause=.8),
        L("そして、先生の前で説明します。", "talk"),
        L("「なぜ、この形にしましたか」", "talk", step="why"),
        L("「ここを変えたら、どうなりますか」", "talk", step="change"),
        L("考えて作った人は、自分の言葉で話せます。", "talk", step="answer", pause=.4),
        L("答えは、人によって違ってかまいません。", "talks", pause=.4),
        L("よいことばかりでは、ありません。", "queue"),
        L("1人ずつ聞くので、時間がかかります。", "queue", say="ひとりずつ聞くので、時間がかかります。"),
        L("先生によって、点が変わる心配もあります。", "score", pause=.4),
        L("だから、2つの試験を組み合わせます。", "lanes", say="だから、ふたつの試験を組み合わせます。", note=SYDNEY),
        L("1つは、AIなしで、本人の力を確かめる試験。", "lanes", step="without", say="ひとつわ、エーアイなしで、本人の力を確かめる試験。"),
        L("もう1つは、AIも使って、作る力を見る試験。", "lanes", step="with", say="もうひとつわ、エーアイも使って、作る力を見る試験。"),
        L("見張る試験から、力が見える試験へ。", "lanes", step="see", pause=.6),
        L("その力は、会社や仕事でも要ります。", "road", say="その力わ、会社や仕事でも、いります。"),
        L("次の動画で、仕事の側から考えます。", "road", say="次の動画で、仕事のがわから考えます。"),
    ], "sources": ["出典 吉田塁(東京大学)「生成AIの活用 学習評価」2026年4月"]},
    {"id": "3-work", "title": "会社で必要な人も、変わる", "cover": 21, "lines": [
        L("学校の試験だけの話では、ありません。", "office"),
        L("会社で必要な人も、変わっていきます。", "office"),
        L("これまでは、決まった答えを早く出す人でした。", "office", step="work"),
        L("書類を作る。計算する。言われたとおりに直す。", "office", pause=.4),
        L("その仕事は、AIがとても早くできます。", "office_ai", say="その仕事わ、エーアイがとても早くできます。"),
        L("では、人は何をするのでしょう。", "office_ai", step="ask", say="でわ、人わ、何をするのでしょう。", pause=.6),
        L("1つ目。何を作るかを決めます。", "decide", say="ひとつめ。何を作るかを決めます。", pause=.4),
        L("何に困っているかは、現場の人が知っています。", "shop", pause=.6),
        L("2つ目。AIの答えを、実物で確かめます。", "field", say="ふたつめ。エーアイの答えを、実物で確かめます。"),
        L("畑の土も、店のお客さんも、画面の外にいます。", "field", step="soil", pause=.4),
        L("3つ目。自分の言葉で説明し、責任を持ちます。", "explain", say="みっつめ。自分の言葉で説明し、責任を持ちます。"),
        L("「AIがそう言ったので」では、通りません。", "explain", step="bad", say="エーアイがそう言ったので、でわ、通りません。"),
        L("作った物を見せて、話して、確かめ合う。", "explain", step="good"),
        L("前の動画の試験と、同じことをしています。", "talk", step="answer", pause=.4),
        L("だから、学び方も変わります。", "learn"),
        L("覚えることは、これからも要ります。", "learn", step="facts", say="覚えることわ、これからもいります。"),
        L("知らなければ、AIの間違いに気付けません。", "learn", step="wrong", say="知らなければ、エーアイの間違いに気付けません。", pause=.8),
        L("そのうえで、小さな物を1つ作ってみます。", "workshop", step="make", say="そのうえで、小さな物を、ひとつ作ってみます。"),
        L("作る中で、自分の得意なことも分かります。", "workshop"),
        L("何を作るかを決めるのは、あなたです。", "you", pause=1),
    ], "sources": ["aiai の考えをまとめた動画です", "場面の人と会社は架空です"]},
]
