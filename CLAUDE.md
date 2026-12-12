# このリポジトリで作業するときの決まり

aiai は「AI 時代の AI 活用法」です。個人が、自分の AI と一緒に、度々聞いていることをアプリにし、
自分の仕事のアプリと Web を作り、写真や映像を現場の判断に使い、解析の仕組みを広告ではなく改善に使い、
自分のサーバーを守ります。長所は、物を作っていく中で分かっていきます。
そのための見本とスキルを置くリポジトリです。履歴書、
開業や就農の届出、Web サイト、経営計画、申し込みの仕組みのように、決まった形の書類や仕組みも、
学んだことを仕事にする段として、AI と一緒に自分で作れるようにします。
このファイルは、ここで作業する AI への決まりです。

## 方針(発注者が決めたこと)

- ここで扱う中心はスキル(`SKILL.md`)。何を作るか、何を守るか、どう確かめるかを書き、プログラムは
  本人の AI が作れるようにする。変わり目のいまは、要ればプログラムも扱う。間違えると危ない物
  (サインインの確かめなど)と、出す側と受け取る側で同じでないと困る物(`todoke.py`)は、確かめ済みの
  物として置く。それ以外のプログラムは動く例で、作り直してよい。今あるプログラムは消さない

- 書類のデータは adoc で書き、adoc で配り、adoc で受け取る。docx や xlsx の形で配ったり、
  docx や xlsx で様式の見た目を合わせたりしない。印刷するときだけ PDF にする
- 書類をまたいで使う事実は 1 つのデータ(`事業.sheet.adoc`)に書き、コードで写す(書類によって
  2 回書く必要がある物は、そのまま書く)。README では当たり前のこととして強く言わない。書類ごとの観点で書く文は、
  AI が本人の言葉から下書きし、本人が直す。本人にしか決められないことは本人が決める
- AI は、本人が自分で考えることを助ける。答えを先に出さず、何のための項目か、選ぶと何が
  変わるかを伝える。専門家の視点で AI の使い方を考えない
- AI をよく使う人が転職を考えるときは、AI と一緒に小さなアプリを作ることから始め、作る中の
  やり取りから長所を見つける。長所は、物を作っていく中で分かっていく。AI との対話の中で頼む形にし、
  サービスごとの書き出しの手順は書かない。自分で自分の長所を見つける仕組みなので、仕事を紹介する
  転職エージェントとは役割が違う。そこで分かったことも入れて次の行動を決める。高校生と大学の
  1 回生にも、同じ考え方で、AI の時代に何を学ぶかを考えてもらう(`gakusei/`)
- aiai は、個人と組織(会社や団体)の両方を扱い、実際に運用するためのリポジトリ。組織のためのシステムの作り方の
  サイトとアプリにする。aiai tools(https://github.com/aiseed-dev/aiai-tools)は、道具を公開するためのリポジトリ
  (2026-12-07 に本人が決めた)。組織の値(額、人、家の番地、今の穴の一覧)は、公開しないので `~/ops` に置く
- 囲い込まない。書類は adoc、手引きはどの AI でも読め、記録は自分の側に置く。Office は、その反対の
  最たる物として扱う
- AI が得意なのはコーディング。何を作るかについては、AI は状況をすべて分かってはいないので、
  少し言われるとすぐに方針を変える。何を作るかは人が決める。発注者の一言で、全体を組み直さない
- 狭義のソフトウェア開発は、汎用の LLM がとても安くできる。この現実から助言する。ソフトウェア
  開発の中で居場所を探し直すことは勧めず、AI を使い込んだ経験を、ものづくり、サービス、店、
  農業、空き家や民泊の運営のような、ソフトウェアの外の仕事に活かす方向で考える。勤めることも、
  自分で始めることも入れる
- 人が検索ではなく AI に聞くようになると、AI が読んで正しく使える中身(確かな事実、出典、
  決まった形のデータ)が力になる。情報を出す側がかけてきたソフトウェア(サイト、検索の仕組み、
  アプリ)の値打ちは下がる。前に出す言葉で書き、「残る」のような受け身の言葉は使わない。aiai がスキルと adoc と出典を中心にするのは、このため
- LLM だけでなく VLM(画像や映像を読む AI のモデル)を使うと、実物を扱う現場の判断に AI を
  使える。何を見るかは現場の知識を持つ人が決め、AI の答えは人が確かめる(`genba/`)
- 考えを整理して終わらず、行動につながることを提案する
- 誰のことか分かる情報(氏名、住所、電話、生年月日、個人番号、メールアドレスなど)は
  「識別情報」と呼ぶ。「個人情報」「人が分かる情報」とは書かない
- 識別情報は、出さなくて済む物は出さない。ただし、事業をするには氏名、住所、電話を出す
  場面がある(開業届、通信販売の広告の表示など)ので、「渡さない」と決めつけない。どこまで
  出すか、AI に渡すかは本人が決め、AI は何が変わるかを伝える。`todoke.py` は、渡さなくても
  済むように写す。個人番号だけは AI に渡さない(番号法第 20 条)
- aiai のリポジトリ(みんなの物)には、識別情報も事業の実際の値も入れず、架空の見本だけを
  置く。本人の Web サイトのリポジトリ(本人の物、公開)には、生年月日と個人番号は置かず、
  氏名、住所、電話はどこまで出すかを本人が決める
- 公開のリポジトリに絶対に入れない物を、README に具体的に書く。API のトークンと鍵(AWS、
  Google Cloud、Cloudflare、Apple の `.p8`、AI の API キー)、パスワード入りの接続文字列、`.env`、
  設定に直に書いた秘密の値、SSH と TLS の秘密鍵、お客さんの識別情報が入るデータベース。
  見本には `変えてください` と `.env.example` を使う。入ってしまったら、まず無効にして作り直す
- 役所や専門家が仕事を分けて受け持っていることは責めない
- 外のサービスに頼るのは、大きな AI のモデルと、Web サイトの公開くらいにする。そのほかは、
  OSS と AI で作る。本人の事業の Web サイト(`website/`)は静的なページなので、Cloudflare Pages で
  公開する(GitHub Pages は使わない)。aiai のサイトとアプリ(`site/`)は、Flet の画面を出すので、
  自分で持つサーバー(いまは Google Cloud の Compute Engine の VM)で出す
- 記録を残す物(`genba/` の写真の当たり外れなど)は、aiai の
  アプリ(`site/app/`)の画面にする
- officework とは完全に独立させる。aiai は、公開されている officework を使う側で、officework の
  コードは直さず、公開されていない変更も当てにしない。aiai の中で作るのは、リボンの設定ファイルと
  Python のボタン(`office/`)だけの簡易版で、専用のアプリは作らない。機能が足りないときやバグは、
  officework の Issues(https://github.com/aiseed-dev/officework/issues)に報告するだけにする
- 名前の要らないお問い合わせは、Cloudflare の Workers と R2 で受ける。名前が要る物
  (パンの取り置きなど)は、先に認証をする。認証をすると個人の情報に責任を持つので、
  その部分は自分のサーバーで持つ
- 認証は、Apple ID と Google ID の両方を入れる。Apple Developer Program の料金は払う。会費には、
  Apple でサインインのほか、App Store での配信、TestFlight、売上のレポート、プッシュ通知、CloudKit
  (アプリあたり最大 1 PB)が含まれ、店のアプリを作って配ることもできるので、払う価値がある
  (https://developer.apple.com/jp/programs/whats-included/)。使う人がパスキーを使わなくて済む。スマートフォンを
  使う人は、アプリを入れるにも、機種を替えて電話帳を引き継ぐにも、どちらかの ID を使っている
  PC を使う人も、ほとんどがスマートフォンを持っていて、その ID で PC のブラウザーからログインできる。
  個人のスマートフォンの保有割合は、20〜69 歳で 88.6〜93.8%(総務省「令和 7 年通信利用動向調査」
  2025 年 8 月末時点、https://www.soumu.go.jp/menu_news/s-news/01tsushin02_02000183.html)
  Microsoft ID は使わない。認証の相手を 1 つ足すたびに、登録して手入れする所が 1 つ増える
  (Microsoft は Entra でアプリを登録する。Google は Google Cloud Console、Apple は Services ID)。
  Apple ID と Google ID は、PC でもブラウザーで使える。取り置きは Web だけで受け、電話では
  受けない。どちらも使わない人は、店に来て買う。日本の OS の割合は、2026 年 8 月にスマートフォンで iOS 64.74%、
  Android 35.25%、PC で Windows 75.04%(StatCounter、https://gs.statcounter.com/)。
  Microsoft の認証も OpenID Connect を使うので、仕組みが閉じているわけではない
  (https://learn.microsoft.com/en-us/entra/identity-platform/v2-protocols-oidc)。2026-09-25 に確かめた
- 自然農法の経営計画は、土にたまったりん酸をどう使うかから始める。根拠は海外の研究と
  福岡正信の著作を先に、国内の公式資料を支えに使う。牛ふんや鶏ふんの堆肥と油かすは
  入れない方針。家畜ふんと輸入飼料の段落も入れない。有機 JAS 認証は扱わない(新しく始める人が取る物ではないため)。「有機」の表示の決まりも扱わない(自然農法の野菜は、見れば分かるため)
- 自然農法の野菜は、有機野菜(化学肥料が有機質肥料に変わった物)とは違い、土の微生物と
  一緒に育つことに値打ちがある。有機 JAS の野菜の値段は、自然農法の値段の根拠に使わない
- 履歴書のように、どういう内容を書くかは、本人と本人が使っている AI に任せる。aiai では、
  書く内容の見本や手本は、本人の AI がその場で作れるので置かない(データの書き方を見せる架空の見本は置く)。扱うのは、様式と、決まりとして知られていること(様式に印刷
  してある注意、役所の資料にある欄の決まりなど)だけ
- 肥料などの輸入の数字は、財務省貿易統計から取る。農林水産省の資料は、支えに使う

## 書き方

- 日本語は、主語と述語をそろえた普通の説明文で、「です・ます」で書く。造語や比喩を使わない
- 実際に確かめたことだけを書く。数字や事実には出典(資料の名前と URL)と確かめた日を付ける。
  推測で書かない。確かめられなかったことは、書かずに発注者に伝える
- 役所の資料を元にした物は、各規約の書き方で出典を書く(国税庁・厚生労働省は
  「出典:○○ホームページ」、農林水産省は「出典:農林水産省ウェブサイト」、加工したら
  「〜を加工して作成」)。国が作った物のように見せない
- 見本の人と数字は架空にし、架空と書く
- コードのコメントとコミットメッセージは英語で書く
- コード(.py、.js、.css、.toml)は AGPL-3.0-or-later(全文は COPYING)、それ以外は CC BY 4.0。
  新しいコードのファイルの先頭には `SPDX-License-Identifier: AGPL-3.0-or-later` を書く

## 新しい情報を確かめる

- 制度、金額、様式、手続き、ソフトの版、研究は変わる。書いてあることを使う前や、人に伝える前に、
  元の資料を読み直して、いまも同じかを確かめる。確かめたら、確かめた日を直す
- `python tools/kakunin.py --fetch` で、出典の URL と確かめた日を集め、古い物(既定 180 日より前)、
  日付の無い物、開けなくなった物、移った物を一覧にできる。作業を始めるときに動かす
- 変わっていたら、書き直してコミットし、発注者に報告する。GitHub で報告するときは、Issue の
  「新しい情報」のひな形(`.github/ISSUE_TEMPLATE/04-atarashii-joho.yml`)を使い、どのファイルの
  どこか、何が変わったか、新しい出典、確かめた日を書く。`kakunin.py --out` の結果は、公開の URL と
  ファイルの名前だけなので、そのまま貼れる

## 作業の進め方

- このリポジトリ(文書、Issue、コミット)に書き、報告するのは、公開されている内容だけにする。
  手元のファイル、まだ公開されていない変更(officework の push していないコミットなど)、
  ほかのセッションだけが知っていることは、根拠や出典にしない。公開の版や資料で確かめ直してから書く

- 細かいことは発注者に聞かずに、自分で調べて決める。調べて分からないことは、実際の場面
  (ページ、ファイル、アプリ)で確かめてから聞く。調べたこと、決めたことは発注者に報告する

- push は発注者がする。コミットまでで止める
- コミットは触ったファイルだけを名前で指定する
- 材料.adoc(本人の実際の情報)はコミットしない
- ダウンロード(pip を含む)は、名前、出どころ、大きさを伝えて許しを得てからする
- Python の部品は、できるだけ conda(Miniforge、conda-forge)で入れる。conda-forge に無い物
  (flet-web など)は pip で入れる。`tools/` のスクリプトは、標準ライブラリだけで動くようにする
- Word や Excel を開くときは許しを得て、開いた物は閉じる
- スクリプトを変えたら、README に書いたコマンドを実際に動かして確かめる

## 中身

| 場所 | 中身 |
|---|---|
| `tools/todoke.py` | 書類ごとのデータを作る(tsukuru)、受け取って確かめる(uketsuke)。標準ライブラリだけ |
| `tools/houkoku.py`、`HOUKOKU.md`、`.github/ISSUE_TEMPLATE/` | 報告の下書きと Issue のひな形 |
| `tools/kakunin.py` | 出典の URL と確かめた日を集め、確かめ直す物を出す。標準ライブラリだけ |
| `kanri/` | 自分のシステムを自分で管理する手引き。権限の大きい ID を誰が持ち、どう守り、使われたことを誰が見ているかを確かめる。公表された調査報告書の事例と、`tools/kougeki.py` で毎日ログを数えて AI に読ませる手順 |
| `kaiseki/` | Analytics や AdSense の仕組みを、広告ではなくサイトの改善に使う。読む人がどこで読み、何を探しているかを記録する受け口(`server.py`)とページのスクリプト(`kaiseki.js`)は aiai-tools から写した物で、直すときは aiai-tools を直して写す。aiai のサイトは Cookie を置かずに記録し(`data-ask="no"`)、VM の `aiai-kaiseki` が `https://aiai.aiseed.dev/kaiseki/v1/` で受ける(Caddy はこの道をアクセスログに書かない)。`tools/kaiseki_matome.py` が毎日まとめ、Gemini 3.8 Flash(Vertex AI)が所見を付ける。サイトの中の検索(`/sagasu.html`)では、Gemini 3.8 Flash が合うページを選ぶ(`site/server.py` の `/api/sagasu`、答えは書かない)。`naosu.py` が手元の AI の CLI にページを直させ、`kaiseki/YYYY-MM-DD` の枝にコミットし、直したことを `kiroku.adoc` に足す。アプリの「解析」のタブから動かす |
| `tameshi/` | サイトで aiai を Gemini で試す(画面はアプリの「作る」のタブ `/app/tameshi/<欄>`、`/tameshi.html#<欄>` はそこへ移すだけ、API は `/tameshi`。設計書 `docs/design.adoc`、利用者マニュアル `docs/manual.adoc` と PDF。使い方のページ `/tsukaikata.html` はマニュアルから作る)。Gemini は無料の枠(Gemini API、請求先の無いプロジェクトの鍵 `GOOGLE_API_KEY`)だけで呼び、使えるのは Gemini 3.8 Flash だけなので、Flash で動く所だけを置く(2026-12-07 に本人が決めた): 手引きを読んだ対話、どう良くするかの対話(手引きの手順 3。不満は、どのアプリの、どの場面で、何が困るのかを先に書く)、資料(SKILL.md と参考の資料)から設計書と利用者マニュアルを書いて照らし合わせる仕事(手順 6)、設計書とマニュアルからテストの手順を作る仕事(手順 8)(`kaihatsu.py`)。画面の絵、Google 検索で調べる仕事(手順 2 と 5)、ニュースは置かない。一人 1 日 1 回か 2 回、作った物は 7 日で消す。誰でも ID とパスワードで登録できるが、Gemini に頼めるのは持ち主が `approved.txt` に書いて承認した人だけ(審査用のテストアカウントは常に承認済み)。止まった仕事は、その人の回数に戻す。サインインは ID とパスワードだけで、Apple と Google は外した(メールアドレスを預からないため。2026-12-07 に本人が決めた。誰のことか分かる情報を使うことは、本人が自分で契約している AI でする)。一人ずつと全体に 1 日の上限。書いたこと、Gemini の答え、仕事の結果は、aiai を良くするために `kiroku/` に 30 日記録し(誰が書いたかが分かる物は入れない。使った回数は 7 日で消す)、持ち主が Gemini のサブスクリプションで読ませて直す(2026-12-07 に本人が決めた)。無料の枠では Google が送った中身を改善に使い人が読むこともあるので、プライバシーポリシーに書き、秘密と識別情報を入れないよう頼む |
| `tools/kaiseki_jidou.py` | Gemini が読まれ方の記録から、サイトを毎日少しずつ自動で直す(VM の timer、0 時 20 分)。直せるのは、検索の言葉を合うページにつなぐ、次に読む案内を足す、短い記事を書く、の 3 つだけ。リンクはサイトの中だけで上限があり、答えはプログラムが確かめる。置き場は `~/aiai-server/jidou/`(`make_site.py` が `AIAI_JIDOU` で読む)。`/kaiseki/kiroku.html` に公開し、`STOP` で止まり、`--undo` で取り消す |
| `event/` | 勉強会「PHP緊急脆弱性対応:静的サイト+Fletフォームへの作り直し勉強会」(2026-10-25、https://connpass.com/event/410690/)。目標 1 は静的なサイトの公開、目標 2 は問い合わせのフォームの作成。参加者が自分の Claude に貼る手引き(`SKILL.md`)と、参加者のページ(目標 1 の `index.html` と目標 2 の `mokuhyou2.html`。サイトの `/event/`。`site/make_site.py` の `EVENT_PAGES` が互いにリンクする)、考え方の資料 `static-site.pdf`、設計書(`docs/design.adoc`)。見本のコードは置かず、参加者の Claude が手引きから作る。公開は cf-publish、問い合わせは Worker で確かめて R2 に置き、担当者が Flet のアプリで受け取る |
| `hackathon/` | ハッカソンの提出の下書き(`teishutsu.md`)と構成図(`kousei.svg`、`kousei.png`) |
| `tools/caddy_imports.py` | VM の Caddy は mirai-climbing と共有で、その更新が `/etc/caddy/Caddyfile` を丸ごと書き替え、aiai の `import` の 2 行を消す。消えたら足し直し、`caddy validate` で確かめてから読み込み直す。VM では root の写し `/usr/local/sbin/aiai-caddy-imports` を、systemd の `aiai-caddy-imports.path`(書き替えたとき)と `.timer`(5 分ごと)が動かす。記録は `journalctl -u aiai-caddy-imports`。標準ライブラリだけ |
| `kanri/hikae/` | メールの控え。deb2 の `/var/vmail` を、控えの機械が夜ごとに Debian の rsnapshot で、`rrsync -ro /` に縛った鍵で読むだけで取りに行く(自作の hikae.py と比べて 2026-12-07 に決めた)。設計書 `docs/design.adoc`、マニュアル `docs/manual.adoc`。写す物は `utsusu.txt` に書き、`tsukuru.py` が `rsnapshot.conf` を作る。HDD が無い夜は systemd の `mountpoint` で写さず、毎回 `ExecStopPost` で deb2 に報告し、月に 1 度 `kurabe.py` が写しと元を比べる。deb2 の `mimamori.py` が報告を受け、失敗と、朝 5 時に昨夜の success が無い時にメールを出し、毎週月曜に週の報告を出す(2026-12-12 に本人が決めた)。控えの機械は夜 2:30 に時計の目覚ましで起き、4:30 に `nemuru` が電源を切る(2026-12-12 に本人が決めた) |
| `kanri/mail/` | aiseed.dev のメールサーバー。deb2 の Postfix と Dovecot で持ち、外からのメールは Cloudflare の Email Routing が受けて、Worker(`worker.js`)が 443 の道で deb2 の受け口(`mail-inbound`、標準ライブラリだけ)に渡す。送るのは deb2 から直接で、家に 25 番の口を開けない。設計書 `docs/design.adoc`、マニュアル `docs/manual.adoc`。家の番地と利用者のアドレスは書かず、`<家の固定の番地>`、`<名前>@aiseed.dev` と `.example` で置く |
| `kanri/kyouyuu/` | ファイルの共有。仲間の共有のフォルダー(`kyouyuu/`)と組織が持つ物(`soshiki/`)、要るときはその人だけのフォルダーを、deb2 の OpenSSH の SFTP で持つ。鍵は仲間だけに渡し、外の人にはメールで送る。口 2022 だけを外に開け、SFTP だけ、鍵だけ、`/srv/sftp` に閉じ込める(`60-kyouyuu.conf`)。使う人は FileZilla。履歴は `kanri/hikae/` が写す。小さな文字のデータで履歴が要る物は Forgejo の git、公開できない物と大きな物は SFTP(2026-12-08 に本人が決めた)。マニュアル `docs/manual.adoc` |
| `kanri/ninshou/` | aiseed-dev の開発者の ID の設計(まだ作っていない)。Microsoft 365 の Entra ID の役を、deb2 の OpenLDAP(slapd)と LemonLDAP::NG(どちらも Debian の部品)で受け持つ。1 人 1 つのアカウントで、メール(Dovecot が slapd に bind、機械ごとのパスワード)と Web の道具(OpenID Connect とパスキー)に入り、グループ `cn=kaihatsu` から外すと全部止まる。PocketBase は、自分で作るアプリのサインインにも、今回は使わない(2026-12-07 に本人が決めた。作る人が 1 人で 1.0 の前、OpenID Connect の提供者にも LDAP にもならず、パスキーが無い。GitHub の置き場はアーカイブされ、作者のサイトに移った)。設計書 `docs/design.adoc`。アカウントは当面は代表が作り、渡すのは箱と Web のサインイン。持つのは呼び名とアドレスだけ。サインインの画面は Cloudflare を通して外に開き、前に Cloudflare Access(`@aiseed.dev` に届く一時の番号)を置き、中はパスキーで入る(2026-12-08)。WireGuard は使わない(§16、2026-12-08) |
| `kanri/kensa/` | `kanri/` の物を、作った AI とは別の AI(Claude Mythos)に検査させる手順(`docs/manual.adoc`)。直さない、機械に入らない、記録は公開せず `~/ops/aiai/kensa/` に置く。2 回目からは前の記録の版からの差と、前の件が直ったかを見る(2026-12-12) |
| `kanri/tashikame/` | 会社が自分のシステムと納められたコードを、守る側として AI で確かめる手引き。人が読む始め方(`docs/確かめの始め方.md`)と、AI に読ませる 3 つ(`skills/system-check/`、`detection/`、`incident-response/`)。2026-12-08 に `~/dev/defense` から引き継いだ(本人が決めた)。正はこちらで、digitaldoor の写しと https://door.aiseed.dev/check/ は digitaldoor の持ち場。出典は 2026-12-08 に読み直した。これまでの経緯は `~/ops/aiai/tashikame/基本計画.adoc` |
| `tools/kougeki.py` | サーバーが受けた攻撃を数える(SSH の試み、穴を探す HTTP の要求、外に開いている口)。`--out` で 1 日 1 つの記録(adoc と json)、`--ai gemini` で Gemini に読ませて所見を足す(Google Cloud ではサービスアカウントで、鍵を置かずに REST で呼ぶ)。VM では systemd の `aiai-kougeki.timer` が毎日 0 時 5 分(日本時間)に `~/aiai-server/` へ書く。アプリの「サーバー」のタブが取り込んで見せる。標準ライブラリだけ |
| `rireki/` | 度々聞いていることを、アプリにする。チャットの履歴から何度も頼んでいることを数え、同じ作業はアプリに、同じ直しは AI への決まりにする(2026-10-13 に、長所を探す 12 の項目から書き替えた)。履歴の読み方は 3 種類: スキル、PC の AI の道具の記録、書き出したファイル。後の 2 つはアプリの「記録」のタブ(`site/app/kiroku.py`、`kiroku_view.py`)が読んで、本人の AI に渡す材料のファイルにする |
| `tenshoku/` | 転職を考えるときのスキル。AI と小さなアプリを作り、作る中のやり取りから長所を見つけ、次の行動を決める |
| `kigyou/` | 起業するときのスキル。誰に何を売るかを決め、小さく売って確かめ、企画書を書き、個人で始めるか法人(株式会社、合同会社)を作るかを選び、届出や登記まで進める。法人の設立の決まり(費用、流れ、設立の後の届出)は、`SKILL.md` に出典と確かめた日(2026-11-20)付き。人を雇うときの会社の決まり(財務規則、就業規則など)の標準の形は、2026-11-21 に aiai tools の `kitei/` に移した(発注者の決め: 会社を作る文書の一般的な物は aiai-tools に置く)。会社の実際の値は入れない。項目(`.koumoku.adoc`)はまだ無い |
| `soshiki/` | 組織の運用マニュアル(財務、働き方、報酬と給与、旅費、文書管理、個人情報保護、情報セキュリティ)と、給与と旅費の項目。一般社団法人 aiseed.dev のために書き、どの組織でも使える形にした(2026-12-07 に `~/dev/org` から移した)。組織ごとの値と規定は置かない |
| `gakusei/` | AI の時代、何を学ぶか(高校生と大学の 1 回生向け)。`tenshoku/` と同じ考え方で、AI と小さなアプリを作り、作る中で長所を見つけ、学ぶことと次の行動を決める |
| `genba/` | 現場で撮った写真を VLM に見せて、仕事の判断を助ける小さなアプリを作るスキル。AI の答えは人が確かめて記録する |
| `rirekisho/` | 履歴書の様式(厚労省、JIS)。officework の様式の機能で埋める |
| `kaigyo/` | 開業届と青色申告承認申請書の項目、見本、受け取る側の見本 |
| `nougyou/` | 就農の手続き、青年等就農計画の項目、`keikaku/`(自然農法の経営計画のスキル) |
| `website/` | Web サイトを作るスキル。`sample/` を写すとサイトのリポジトリになる |
| `moushikomi/` | Apple ID か Google ID でサインインした人から申し込みを受ける仕組み(`server.py`)。項目は `.koumoku.adoc`、見本はパンの取り置き |
| `office/` | officework の簡易版。リボンの設定ファイル(`ribbon.toml`)と Python のボタンだけ |
| `site/` | aiai のサイトとアプリ。考え方と使い方、スキルは Web のページで見せる。トップページ(`index.html`、`top.css`)は手で書いた HTML と CSS で、`make_site.py` がスキルごとのページと考え方のページを `public/` に作る。`/app/` は Flet の画面(`app/main.py`)で、記録のような道具の側に使い、そのまま `flet build` でアプリにできる形にする。`make_assets.py` が各 `SKILL.md` を `app/assets/skills/` に写す。`server.py` が両方を出す。https://aiai.aiseed.dev/ で出している(Compute Engine の VM、Caddy は同じ VM のほかの Web と共有し、aiai の分は `/etc/caddy/aiai.caddy`) |

ニュース(`news/`)とセカンドオピニオン(`soudan/`)は、aiai と seed の両方を手入れできないので、seed を先にするため、2026-12-07 に aiai から外した。

## 残っていること(2026-10-02 時点)

- ハッカソン(Zenn の第 5 回 Agentic AI Hackathon、https://zenn.dev/hackathons/google-cloud-japan-ai-hackathon-vol5)に
  aiai を出す。締め切りは 2026-10-15 23:59(登録と提出)。出す物は、GitHub のリポジトリ(main を審査)、動くサイトの
  URL(審査用のテストアカウントを付け、ソーシャルログインだけにしない)、説明文、構成図、3 分ほどのデモ動画(YouTube)。
  締め切りの後は、提出した写し(GitHub の aiseed-dev/aiai-gc、審査用のサイト https://ai-ai.aiseed.dev/)、記事、動画を直さない。
  aiseed-dev/aiai の main は、締め切りの後も進めてよい(2026-10-16 に発注者が決めた)。手元の `git push` の送り先は aiai だけで、
  aiai-gc は送り先に入れない。審査用のサイトは、本番と何も共有しない(2026-10-16 に分けた): コードは `~/aiai-shinsa`、Python は conda の環境
  `aiai-shinsa`、サインインと仕事は `~/aiai-server/shinsa/tameshi/`、読まれ方の受け口は `aiai-shinsa-kaiseki`(127.0.0.1:8421、
  `~/aiai-server/shinsa/kaiseki/`)、Caddy は `/etc/caddy/shinsa.caddy` と `/var/log/caddy/shinsa-access.log`。本番に入れるときは、
  `~/aiai` と `aiai-site` だけを入れ替え、審査用には何も入れない

- 履歴書の様式を、公正採用選考のサイトの `03_a4.xls`(公共データ利用規約)から作り直す。
  ハローワークのサイトの xls(いまの様式の元)と、中の文言が同じことは確かめてある。xlsx にするには
  Excel が要るので、開く前に発注者に聞く。作り直したら、いまの様式と比べる
- 自然農法の経営計画: 福岡正信の本文からの引用は、発注者が本とページを示すのを待っている
- GitHub のリポジトリ(aiseed-dev/aiai、公開)は発注者が作る。作ったら Issue のラベル
  「不具合」「手続きの記録」「提案」「新しい情報」を作る
- officework 0.8.0(PyPI、2026-09-27)で、aiai が使う機能(`Book.fill`、`missing`、`bessi`、リボンの
  設定ファイル)が入った。macOS で試した結果(2026-09-28):
  - 止まる問題: PDF と PNG への `save` が戻らない(空のブックでも。JIS 様式は xlsx でも)。書体を探すとき
    `~/Library/Group Containers/UBF8T346G9.Office/FontCache/4/CloudFonts`(Microsoft Office)を開き、
    macOS の「ほかのアプリのデータへのアクセス」の確認を待って止まる。`OFFICE_FONT_DIR` では避けられず、
    `HOME` を空のフォルダーに向けると、どれも 0.5 秒ほどで終わる。officework の Issues に報告する物で、
    発注者は 0.8.1 で直す予定。Linux(Ubuntu)ではまだ試していない
  - `HOME` を空にして試すと、厚労省と JIS の様式が見本のデータで正しく埋まり(missing、bessi とも無し)、
    `tools/houkoku.py` も動いた
  - JIS 様式の 2 ページ目の「本人希望記入欄(…あれば記入)」の見出しが、枠の右にはみ出す。aiai の様式の
    側か、officework の側かは、まだ切り分けていない
  - README の「0.7.0 にはまだ入っていない」は、0.8.1 で試してから「0.8.1 以降」に直す
- ERPNext(frappe/erpnext、GPL-3.0、v16.36.0)を、日本の会社で使える形にするスキルを作る。企業には、
  今の ERP を置き換えず、照会(今の ERP のデータを CSV で写して見る)と周りの仕事(CRM、見積、購買の依頼、
  プロジェクト、備品、社内の問い合わせ)から入る。調べたこと(2026-09-27、ERPNext の develop と version-16):
  - 日本語: 本体に ja の翻訳が無い(erpnext/locale、frappe/locale)。有志の lifegence/frappe_japanese_translations
    (MIT、v15 と v16)は、大半が AI の下書きで、人が見直していない
  - 日本の地域の設定(erpnext/regional)と、日本の勘定科目表(chart_of_accounts の verified と unverified)が無い
  - 税: 1 枚の請求書に 10% と 8% を混ぜるのは、Item Tax Template で設定できる(説明書の記載。試していない)。
    税の行ごとに 1 回丸める(`round_row_wise_tax` を切ったとき)。切り捨ての丸め方は無い
  - インボイス制度: 登録番号は自由な文字の欄(`tax_id`)で、T と 13 桁の確かめが無く、標準の請求書に
    印刷されない。税率ごとの合計と、軽減税率の品目の印も、標準の請求書に出ない。国税庁の要件
    (https://www.nta.go.jp/taxes/shiraberu/zeimokubetsu/shohi/keigenzeiritsu/invoice_about.htm)。
    「1 枚の請求書で税率ごとに 1 回丸める」は、そのページには無く、まだ確かめていない
  - 源泉徴収: 1 つの税率は入るが、100 万円を超える所の 20.42% の 2 段の計算と、円未満の切り捨てが無い
  - 帳票: 日本の請求書、納品書の形、和暦の日付、PDF の日本語の書体(公式の Docker の画像)が無い
  - 有志: maihatch/erpnext-ja-starter(MIT)は、インボイスの登録番号など 3 つの欄を足すだけ。公式の取り組みは無い
  - 手を付ける順番: 日本語の画面と書体、見積書・発注書・納品書の形、今の ERP との CSV のつなぎ、
    会計まで広げるときにインボイス制度・勘定科目・源泉徴収。試すには ERPNext のダウンロードが要る
- `website/` の Cloudflare Pages での公開と、お問い合わせの関数(`functions/api/contact.js`、
  Workers と R2)は、実際にはまだ動かしていない。試すには Node.js と wrangler が要る
- 申し込み(`moushikomi/`): サーバーは作り、偽の Apple と Google で確かめた。本物の Apple と
  Google では、店の Apple Developer Program の登録(年 99 米ドル、
  https://developer.apple.com/jp/programs/enroll/)と Google Cloud Console のクライアントが
  できてから試す。画面は Flet で作り、Web の画面は偽の Apple と Google で押して確かめた。
  iPhone と Android のアプリへの書き出し(flet build)はまだ試していない。flet-web は
  conda-forge に無いので pip で入れた。預かるのは、ID の番号、
  確かめたメールアドレス、項目に書いた物だけ(取り置きなら品物と数、取りに来る日、呼び名)。
  期限の日が過ぎたら消し、売上は帳簿に個人の情報なしで付ける。
  deb2(192.168.100.3、Debian 13)で、dev のホームの Miniforge(conda の環境 aiai、Python 3.14.7)と
  Python 3.13.5 の venv の両方で 17 の確かめが通り、偽の Apple と Google で画面を押して、サインインから
  取り消しまで確かめた(2026-10-01)。deb2 に置くときは、専用のユーザー、systemd、Caddy の後ろにする案を
  deb2 の側と話した。権限が要る作業は deb2 の側が発注者に確かめて進める
- 起業(`kigyou/`、2026-11-20 に書いた): 手引きだけで、定款、設立の登記の申請書、法人設立届出書の項目(`.koumoku.adoc`)は
  まだ無い。地方税の届出の期限は、確かめていないので書いていない。代表者の住所の
  非表示が株式会社のほかに広がるかは、法務省のページで確かめられなかった。まだ実際に人と AI で通して使っていない
- aiai のサイトとアプリ(`site/`): deb2 の dev のホームで動かし、ブラウザーで押して確かめた
  (2026-10-02)。2026-10-04 から、Google Cloud の Compute Engine の VM(Debian 13、e2-small)で、
  https://aiai.aiseed.dev/ として出している。`site/server.py` を systemd の `aiai-site` で動かし、Caddy の
  後ろに置く。VM のコードは、コミット済みの物を `git archive` で写し、`sudo systemctl restart aiai-site` で
  入れ替える。`flet build` での iPhone と Android のアプリへの書き出しはまだ。
  `genba/` の記録の画面は、まだ
- `tenshoku/`、`gakusei/`、`genba/` のスキル(2026-10-02 に書いた)は、まだ実際に人と AI で通して
  使っていない。`genba/` にはプログラムを置いていない。動く例を置くかは、試してから決める
- `office/` のボタンは macOS で、外からの run_macro でだけ確かめた。Linux と Windows、文書の画面のタブは未確認
- 農地法第 3 条の許可申請書の項目、勤め先を辞めて就農するときの年金や保険の手続き。
  自然農法の経営計画ができてから作る
