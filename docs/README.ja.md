<h1 align="center">
  <a name="webtoapp" href="https://shiaho.sbs/WebToApp/"><img src="assets/readme/webtoapp.svg" alt="WebToApp" width="100%"></a>
</h1>

<div align="center">

### ひとつのサイトから5つのアプリを作成

URL を入力するか、HTML または ZIP をアップロード。1 つのリンクですべてのアプリを共有できます。

<p align="center">
  <a href="../README.md"><img src="assets/readme/languages.svg" alt="English" width="22" align="absmiddle"></a>&nbsp;<a href="../README.md">English</a>&nbsp;·&nbsp;<a href="README.zh.md">简体中文</a>&nbsp;·&nbsp;<b>日本語</b> &nbsp;
  <a href="README.ar.md">العربية</a>&nbsp;·&nbsp;<a href="README.ru.md">Русский</a>&nbsp;·&nbsp;<a href="README.es.md">Español</a> &nbsp;
  <a href="README.pt.md">Português</a>&nbsp;·&nbsp;<a href="README.fr.md">Français</a>&nbsp;·&nbsp;<a href="README.de.md">Deutsch</a>
</p>

<p align="center">
  <a href="https://github.com/shiaho777/WebToApp/stargazers"><img src="https://img.shields.io/github/stars/shiaho777/WebToApp?style=flat&amp;logo=github" alt="Stars" width="98" height="23"></a>
  <a href="https://github.com/shiaho777/WebToApp/network/members"><img src="https://img.shields.io/github/forks/shiaho777/WebToApp?style=flat" alt="Forks" width="69" height="23"></a>
  <a href="https://github.com/shiaho777/WebToApp/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/shiaho777/WebToApp/ci.yml?branch=main&amp;style=flat&amp;label=CI" alt="CI" width="85" height="23"></a>
  <a href="#developer"><img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat&amp;logo=python&amp;logoColor=white" alt="Python 3.10+" width="125" height="23"></a>
  <a href="../LICENSE"><img src="https://img.shields.io/badge/License-MIT-blue?style=flat" alt="MIT" width="94" height="23"></a>
</p>

<p align="center">
  <a href="https://shiaho.sbs/WebToApp/"><img src="assets/readme/create-ja.svg" alt="アプリを作成" width="304"></a>
  <a href="examples/daybreak.zip?raw=1"><img src="assets/readme/example-ja.svg" alt="サンプルをダウンロード · Daybreak.zip" width="304"></a>
</p>

<p align="center">
  <a href="#guide"><img src="assets/readme/guide.svg" alt="" width="23" align="absmiddle">&nbsp;<b>使い方</b></a> &nbsp;
  <a href="CLOUD-API.md"><img src="assets/readme/cloud.svg" alt="" width="23" align="absmiddle">&nbsp;<b>API</b></a> &nbsp;
  <a href="DEPLOY.ja.md"><img src="assets/readme/code.svg" alt="" width="23" align="absmiddle">&nbsp;<b>デプロイ</b></a>
</p>

</div>

---

<p align="center">
  <a href="#android"><img src="assets/readme/android.svg" alt="Android" width="104"></a>
  <a href="#ios"><img src="assets/readme/ios.svg" alt="iOS" width="71"></a>
  <a href="#macos"><img src="assets/readme/macos.svg" alt="macOS" width="97"></a>
  <a href="#windows"><img src="assets/readme/windows.svg" alt="Windows" width="120"></a>
  <a href="#linux"><img src="assets/readme/linux.svg" alt="Linux" width="89"></a>
</p>

<a name="生成されるもの"></a><a name="スクリーンショット"></a><a name="guide"></a>

## 最初のアプリを作成する

[Daybreak](examples/daybreak) は 25 分の集中タイマーです。[daybreak.zip](examples/daybreak.zip) をダウンロードして試せます。自分で作る場合は `index.html` と `icon.png` を ZIP の直下に入れます。画像のリンクや統計はローカルのテスト環境のものです。

<p align="center">
  <a href="#share"><b>共有とインストール</b></a> &nbsp;
  <a href="#manage"><b>アプリの管理</b></a> &nbsp;
  <a href="#packages"><b>パッケージ</b></a>
</p>

### 1. URL またはファイルから始める

「ウェブサイトURL」にリンクを貼り付け、「作成を開始」を押します。Daybreak を試す場合は「HTML ファイル」を選び、ZIP をアップロードします。単一の HTML ファイルも使えます。

<p align="center"><a href="assets/shots/landing.png"><img src="assets/shots/landing.png" alt="トップページの URL と HTML ファイルの切り替え" width="820"></a></p>

### 2. アプリの設定を確認する

名前、テーマカラー、アイコンを確認し、タグを 1～5 個選びます。各タブでプラットフォーム別の設定を確認できます。Android では「没入フルスクリーン」を選べます。外観の初期設定は「システムに合わせる」です。対応サイトで初回からクラウド管理を使うには、生成前に「クラウド管理を有効化」をオンにします。

<p align="center"><a href="assets/shots/config-platforms.png"><img src="assets/shots/config-platforms.png" alt="Daybreak のアイコン、タグ、クラウド管理と Android の設定" width="820"></a></p>

### 3. 説明と画像を追加する

「説明と画像（任意）」を開き、マーケット用の短い説明とダウンロードページ用の紹介文を入力します。画像は 3 枚まで追加できます。Android のバージョンやパッケージ名は「詳細設定」で設定します。 [画像のサンプル](examples/daybreak-preview.png)

<p align="center"><a href="assets/shots/config-about.png"><img src="assets/shots/config-about.png" alt="紹介文、画像プレビューと Android のバージョン設定" width="820"></a></p>

### 4. 公開範囲を選ぶ

初期設定の「公開」ではマーケットに掲載されます。「非公開」にすると掲載されませんが、リンクを知っている人は誰でもアクセスできます。設定を確認して「アプリを生成」を押します。

<p align="center"><a href="assets/shots/config-publish.png"><img src="assets/shots/config-publish.png" alt="生成ボタンの横で公開を選択した状態" width="820"></a></p>

<a name="share"></a>

## 共有とインストール

### 5. 作成結果を共有する

各プラットフォームの進捗を確認します。画像では 5 種類すべてが完成しています。「ダウンロードページを開く」で確認し、「リンクをコピー」で全端末共通のリンクを共有できます。

<p align="center"><a href="assets/shots/generated.png"><img src="assets/shots/generated.png" alt="5 種類の生成完了と共通リンク" width="820"></a></p>

### 6. 端末に合わせてインストールする

現在の端末向けの項目が最初に表示されます。別の端末向けのファイルは「その他の端末」を開いて選びます。iPhone や iPad では Safari でページを開き、案内に従ってプロファイルをインストールします。

<p align="center"><a href="assets/shots/download-page.png"><img src="assets/shots/download-page.png" alt="macOS 用のボタンと展開した他の端末の一覧" width="820"></a></p>

### 7. 紹介文を確認する

「このページについて」を開くと、入力した紹介文と画像が表示されます。その下には作成者の情報とコメント欄があり、コメントに星評価を添えることもできます。

<p align="center"><a href="assets/shots/about-fold.png"><img src="assets/shots/about-fold.png" alt="タイマーの画像、作成者情報とコメント例" width="820"></a></p>

<a name="manage"></a>

## アプリの管理

### 8. 公開アプリを探す

作成ページを下にスクロールすると「アプリマーケット」があります。名前で検索し、タグや言語で絞り込み、評価、ダウンロード数、閲覧数で並べ替えられます。

<p align="center"><a href="assets/shots/market.png"><img src="assets/shots/market.png" alt="マーケットの Daybreak とタグ・言語フィルター" width="820"></a></p>

### 9. アプリを更新する

「マイアプリ」でアプリを選ぶと統計を確認できます。その行の **…** から「このアプリを更新」を選んで設定を変更します。並べ替えの横の **…** には「履歴をエクスポート」と「履歴をインポート」があります。

<p align="center"><a href="assets/shots/history.png"><img src="assets/shots/history.png" alt="Daybreak の統計と更新メニュー" width="820"></a></p>

<a name="packages"></a>

## アプリサイズ

2026 年 12 月 27 日にローカルでクラウド管理をオフにして作成した Daybreak のダウンロードサイズです。アイコン、署名、ビルド設定により変わります。

<p align="center"><img src="assets/fig-sizes.svg" alt="Daybreak のダウンロードサイズ" width="820"></p>

| プラットフォーム | パッケージ | Daybreak (KiB) | 中身 |
| --- | --- | --- | --- |
| <a name="android"></a>Android | `Daybreak-android.apk` | **89.5** | 実際にインストール可能な WebView APK（v1+v2+v3 署名） |
| <a name="ios"></a>iOS / iPadOS | `Daybreak-ios.mobileconfig` | **15.4** | Web Clip 構成プロファイル |
| <a name="macos"></a>macOS | `Daybreak-macos.zip` | **161.6** | `.app` バンドル（ネイティブ WKWebView ウィンドウ + アイコン） |
| <a name="windows"></a>Windows | `Daybreak-windows.zip` | **20.6** | `.bat` ランチャー + ショートカット補助 + アイコン |
| <a name="linux"></a>Linux | `Daybreak-linux.tar.gz` | **10.5** | `.desktop` エントリ + インストールスクリプト + アイコン |

## 仕組み

<p align="center"><img src="assets/fig-pipeline.svg" alt="パイプライン：URL または HTML 入力 → 解析 + recipe → 5 プラットフォーム並行ビルド → コミュニティ付きアプリページ" width="820"></p>

1. **入力**——ウェブサイトの URL を貼るか、単一の `.html` / `index.html` を含む `.zip` をアップロード。アップロードされた HTML はサーバー上で `/a/<id>/site/...` としてホストされ、URL アプリと同じ手順でパッケージ化されます。
2. **解析 + recipe**——アナライザーがページを取得し、名前・テーマカラー・アイコン（複数候補から最高解像度を採用）を抽出。ビルドに必要な情報はすべて `recipe.json` に固定されます。
3. **並行ビルド**——5 プラットフォーム分のパッケージを同時に生成。どれか一つが失敗しても（例：Android ツールチェーン未導入）そのプラットフォームだけが縮退します。
4. **アプリページ**——ダウンロードページにプラットフォーム別インストール項目、クリエイターの About コンテンツ、コミュニティブロックが描画されます。

<a name="機能"></a>

<details>
<summary><b>機能</b></summary>

- **2 つの入力モード**：ウェブサイト URL、または自分の HTML（`.html` 単体または `index.html` 入り `.zip`）——ホスト＆パッケージ化は URL アプリと同一です。
- **サイト解析**：名前、テーマカラー、最高解像度アイコン、広告/トラッカー/ポップアップ数（表示用の推定値）。
- **マルチプラットフォーム**：1 ビルド → 5 成果物：
  - **Android** — 実際にインストール可能な WebView APK（v1+v2+v3 署名）。アプリごとに**専用署名証明書**。
  - **iOS / iPadOS** — `.mobileconfig` Web Clip プロファイル。公開 CA 証明書による CMS 署名（「署名不要」インストール）も可能。
  - **macOS** — 単体で動く WKWebView `.app` ウィンドウ（アドレスバーなし、サードパーティブラウザ不要）。
  - **Windows / Linux** — システムブラウザをアプリモードで開く軽量 `.bat` / `.desktop` ランチャー。
- **クリエイターによる About セクション**：リッチテキスト＋最大 3 枚の画像。アップロードはデコード検証・EXIF 除去・WebP 再エンコードされ、800KB 超はサーバー側でほぼ無劣化圧縮。
- **アカウント不要のコミュニティ**：デバイスフィンガープリントが永続的な公開 ID（`?u=N`）に。名前・Markdown プロフィール・アバターは編集可能。発行したアプリにはクリエイターカードが付き、公開プロフィールページも持てます。
- **コメントと評価**：各アプリページにコメント欄があり、任意で 1〜5 星の評価を付けられます。平均点はマーケットカードに反映。
- **公開アプリマーケット**：タグ絞り込み、検索、最新 / 高評価（平均→件数）/ ダウンロード数 / 閲覧数の並び替え——相対時刻表示。
- **iPhone / iPad** の Web クリップは対象 URL を直接開きます。URL を変更したら、新しいプロファイルをインストールしてください。
- **履歴**からこのブラウザの記録を削除しても共有リンクは使えます。アプリを完全に削除するとリンクが無効になり、ホストされたファイルと署名鍵も削除されます。
- **自動クリーンアップ**：30 日間アクセスのないアプリは自動で回収。
- **任意の Cloudflare R2 オフロード**：ダウンロードを CDN にリダイレクトし、オリジンの帯域を節約。
- **多言語 UI**：10 言語——English、简体中文、日本語、العربية（RTL）、Русский、Español、Português、Français、Deutsch, 한국어——生成されるダウンロードページもローカライズ済み。

</details>

<a name="登録不要のコミュニティ"></a>

<details>
<summary><b>登録不要のコミュニティ</b></summary>

<p align="center"><img src="assets/fig-community.svg" alt="デバイスフィンガープリントが連番の公開ユーザー ID になり、作成者表記・プロフィール・コメント・評価が使える" width="820"></p>

登録はありません：デバイスが初めて現れた時点で、フィンガープリントに連番の公開番号が割り当てられます。その `#N` が実際のプロフィールになります——表示名、Markdown 自己紹介、アバターを設定すれば、公開したすべてのアプリにクリエイターカードが付きます。他のユーザーは `?u=N` であなたの公開プロフィールと発行済みアプリを見られます。コメントには任意の星評価を付けられ、マーケットのカードに反映されます。

</details>

<a name="developer"></a>

## 開発者ガイド

### クイックスタート

Python 3.10 以降が必要です。署名付き APK の生成には Android SDK、JDK、OpenSSL も必要です。[デプロイガイド](DEPLOY.ja.md)をご覧ください。

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r server/requirements.txt
cp -n .env.example .env
uvicorn server.main:app --host 127.0.0.1 --port 8000
```

http://127.0.0.1:8000 を開きます。

> ローカル開発では環境変数は不要です。公開デプロイでは `PUBLIC_BASE_URL` を設定してください。
> さもないと iPhone が `localhost` を開けません。全一覧は [`.env.example`](../.env.example) を参照。

<a name="技術スタック"></a>

<details>
<summary><b>技術スタック</b></summary>

- バックエンド：Python + FastAPI + Uvicorn · SQLite ストア（履歴・タスク・コミュニティ）
- フロントエンド：素の HTML / CSS / JS——ビルドステップなし、バックエンドから直接配信
- パッケージング：Android SDK（aapt2 / d8 / apksigner / zipalign）、JDK、Pillow、OpenSSL
- CI：`pytest tests/` を Python 3.10 / 3.11 / 3.12 で実行

</details>

<a name="プロジェクト構成"></a>

<details>
<summary><b>プロジェクト構成</b></summary>

```
.
├── index.html                 ランディングページ + ビルドフォーム
├── css/ js/ assets/           フロントエンド静的アセット
│   ├── js/i18n.js             軽量 i18n ランタイム（10 言語）
│   ├── js/i18n.<lang>.js      全翻訳
│   ├── js/community.js        アプリページのコメント/評価/クリエイターブロック
│   └── js/mdmini.js           自己紹介用の極小 Markdown レンダラー
├── server/
│   ├── main.py                FastAPI アプリとルート
│   ├── config.py              環境変数による設定
│   ├── html_site.py           HTML アップロードのステージング/検証/配信
│   ├── history_store.py       デバイス別履歴 + アプリ/訪問統計（SQLite）
│   ├── community_store.py     プロフィール・作成者・コメント・評価（SQLite）
│   ├── task_store.py          ビルドタスクキューの永続化（SQLite）
│   └── engine/
│       ├── analyzer.py        サイト解析
│       ├── distiller.py       recipe → 各プラットフォームのパッケージ + ダウンロードページ（中核）
│       ├── apk_builder.py     Android APK のビルドと署名
│       ├── mobileconfig_signer.py  iOS プロファイル署名
│       ├── cache.py           取得/アイコンキャッシュ
│       └── storage.py         Cloudflare R2 オフロード
├── certs/                     署名用素材（秘密鍵はコミットしない）
└── generated/                 実行時に生成されるアプリとデータ（コミットしない）
```

</details>

### デプロイ

> 完全なステップバイステップの本番ガイド（systemd、Nginx、HTTPS、Android/iOS、R2）は **[DEPLOY.ja.md](DEPLOY.ja.md)** を参照。

本番では systemd 下で Nginx リバースプロキシの後ろに置くのが一般的です：

<details>
<summary><b>/etc/systemd/system/webtoapp.service</b></summary>

```ini
[Unit]
Description=WebToApp
After=network.target

[Service]
WorkingDirectory=/path/to/web-to-app
Environment=PUBLIC_BASE_URL=https://your-domain.com
ExecStart=/path/to/web-to-app/venv/bin/uvicorn server.main:app --host 127.0.0.1 --port 8000
Restart=always

[Install]
WantedBy=multi-user.target
```

</details>

iOS プロファイル署名（「署名不要」インストール）の証明書設定は [`certs/README.md`](../certs/README.md) を参照。

<a name="cloudflare-r2-オフロードの仕組み"></a>

<details>
<summary><b>Cloudflare R2 オフロードの仕組み</b></summary>

生成されるインストーラーは大きくなることがあり、すべてのダウンロードをオリジンで捌くと帯域を消費します。R2 を設定すると：

1. **各ビルド後**、`generated/<app_id>/downloads/` 内の全ファイルが `<app_id>/downloads/<filename>` というキーで R2 にミラーされ（`server/engine/storage.py`）、その公開 URL がアプリの `recipe.json` の `downloads_cdn` マップに書き込まれます。
2. **ダウンロード時**、`GET /a/<id>/download/<platform>` は `downloads_cdn` の CDN URL を優先し、R2 へ **302 リダイレクト**。無ければローカルファイルのストリームにフォールバック。オリジンはビルド時に CPU を使うだけで、共有や QR スキャンのたびに帯域を消費しません。
3. **クリーンアップ時**、R2 上の `<app_id>/` 以下のオブジェクトもローカルデータと一緒に削除されます。

`R2_*` 変数が一つでも未設定ならこの機能は no-op で、ダウンロードはローカル配信のまま——何も壊れません。R2 有効化以前に作られた既存アプリは `python -m server.scripts.backfill_r2` で移行できます。完全な設定手順（バケット、API トークン、公開アクセス、カスタムドメイン、バックフィル）は [DEPLOY.ja.md §11](DEPLOY.ja.md#11-cloudflare-r2-オフロード任意) にあります。

</details>

<a name="セキュリティ上の注意"></a>

<details>
<summary><b>セキュリティ上の注意</b></summary>

- すべてのシークレット（R2、Cloudflare、署名パスワード）は環境変数から読み込まれ、リポジトリに実際の認証情報は含まれません。
- **署名用秘密鍵（`certs/*.keystore`、`certs/app-keys/`）と実行時データ（`generated/`）は `.gitignore` で除外済み——絶対にコミットしないでください。**
- 生成される Android アプリはそれぞれ独立した署名証明書を使うため、証明書フィンガープリントが一括でフラグされることを防ぎ、同一アプリのインプレース更新も可能です。
- クリエイターがアップロードする About 画像は Pillow でデコード検証され、生サイズ・ピクセル数・枚数の上限で制限され、全メタデータを剥がして WebP に再エンコードされます——アップロードされた生データがそのまま配信されることはありません。
- ユーザー生成テキストは描画時にすべて HTML エスケープ。アプリ内メディアのルートはサーバー生成ファイル名のみを許可リストします。

</details>

## お問い合わせ

QQ グループ **947508787**

## ライセンス

[MIT](../LICENSE)
