<p align="center">
  <img src="docs/assets/brand/banner.svg" alt="OpsHub · サーバー統合オブザーバトリー" width="100%">
</p>

<h1 align="center">OpsHub · サーバー統合オブザーバトリー</h1>

<p align="center"><b>あちこちのデータセンターに散らばったサーバーを、ひとつの Web 画面に。</b><br>
ゲートウェイ 1 台から SSH で全ノードを管理。リアルタイム監視、アラート、Web ターミナル、コンテナ管理、定期タスク、公開ステータスページを 1 つのパネルに集約します。</p>

<p align="center">
  <a href="README.en.md">English</a> · <a href="README.md">简体中文</a> · <b>日本語</b> · <a href="README.es.md">Español</a>
</p>

<p align="center">
  <a href="CHANGELOG.md"><img src="https://img.shields.io/badge/version-v1.31.0-142a36?style=flat-square" alt="Version"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-d99a24?style=flat-square" alt="License"></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.11%2B-12a98c?style=flat-square" alt="Python"></a>
  <a href="https://fastapi.tiangolo.com/"><img src="https://img.shields.io/badge/FastAPI-single%20process-12a98c?style=flat-square" alt="FastAPI"></a>
  <a href="https://threejs.org/"><img src="https://img.shields.io/badge/three.js-r160%20%2B%20Bloom-d99a24?style=flat-square" alt="three.js"></a>
  <a href="android/"><img src="https://img.shields.io/badge/Android-WebView%20shell-142a36?style=flat-square" alt="Android"></a>
</p>

<p align="center"><b>3 分で開始</b>：<code>git clone</code> → 依存関係をインストール → YAML を 1 つ編集 → ブラウザを開くだけ。管理対象サーバーにエージェントは不要です。</p>

> **デモデータについて**：動画とスクリーンショットは、匿名化した合成データ（`デモクラウド`、`203.0.113.x`、`*.example.com`）による機能デモです。実在のサーバーを表すものではなく、リポジトリに実際のインベントリ・IP・ドメイン・鍵は含まれません。

## 30 秒でわかる

<p align="center">
  <img src="docs/assets/brand/demo.gif" alt="OpsHub デモ：概要 → サービス状態 → サービスカタログ → ノード詳細 → コンテナ → ネットワーク品質" width="94%">
</p>
<p align="center"><sub><b>クイックツアー</b> · 概要 3D オブザーバトリー → サービス状態 → サービスカタログ → ノード詳細 → Docker コンテナ → ネットワーク計測</sub></p>

## OpsHub が選ばれる理由

- **ひとつの画面ですべてを見る**：CPU / メモリ / ディスク / ロードアベレージ / Swap / ネットワーク帯域 / ディスク I/O / 温度 / SMART / ZFS / TLS 証明書 / パッケージ更新・再起動の通知。20 秒間隔の収集、1 時間〜180 日のグラフ、データ連動の 3D オブザーバトリー。
- **見るだけでなく操作できる**：ブラウザ Web ターミナル、ホワイトリスト制の systemd 起動・停止・再起動、Docker コンテナと Compose スタック（起動・停止・再起動、一括操作、inspect、exec、ログ）、読み取り専用ファイルブラウザ、診断、journald ログ。書き込み操作はすべて監査ログに記録。
- **アラート・オンコール・公開ステータスページ**：高度な HTTP チェック、TCP / Ping / DNS / TLS / DB プロトコル / Push ハートビート、複数拠点からのネットワーク計測、48 スロットのハートビートと 24h / 7d / 90d 稼働率。インシデントのライフサイクルと MTTR、メンテナンス時間帯、サイレント時間、20 種類以上の通知先、複数の公開ステータスページと公開インシデント履歴。
- **実運用できるセキュリティ**：マルチユーザー RBAC（管理者 / 運用担当 / 閲覧者）、API トークン、TOTP 二要素認証、Fernet 暗号化シークレット保管庫、CSRF・CSP、ログイン試行制限。パスワードは Argon2id ハッシュのみ保存、管理対象サーバーは SSH 鍵のみ使用。
- **軽量・ビルド不要**：シングルプロセスの FastAPI + 単一ファイル SQLite。ネイティブ JS SPA に three.js / ECharts / xterm.js を同梱し、外部 CDN も Node ビルドも不要。PWA と依存ゼロの Android WebView シェルも付属。

## スクリーンショット

<p align="center">
  <img src="docs/assets/screenshots/overview.png" alt="概要：3D オブザーバトリー、サービス状態、証明書の有効期限" width="100%">
</p>
<p align="center"><sub><b>概要</b> · 3D ブレード配列がサーバー状態をリアルタイム表示（ドラッグ回転・ホイールズーム・ダブルクリックでリセット）。右側にサービス状態と証明書を要約</sub></p>

<table>
<tr>
<td width="50%">
  <img src="docs/assets/screenshots/server.png" alt="サーバー詳細：3D ノードコアとリアルタイム指標" width="100%">
  <p align="center"><sub><b>サーバー詳細</b> · 3D ノードコア、リアルタイム指標、グラフ、ハードウェアカード、クイックコマンド</sub></p>
</td>
<td width="50%">
  <img src="docs/assets/screenshots/containers.png" alt="Docker コンテナ：Compose スタック、inspect、exec" width="100%">
  <p align="center"><sub><b>Docker コンテナ</b> · Compose スタック集約、一括操作、マスク済み inspect、exec、ログダウンロード</sub></p>
</td>
</tr>
<tr>
<td width="50%">
  <img src="docs/assets/screenshots/services.png" alt="サービス状態：ハートビートと 7 日間稼働率" width="100%">
  <p align="center"><sub><b>サービス状態</b> · HTTP / TCP / Ping / DNS / TLS / プロトコル / Push プローブ、48 スロットのハートビートと 7 日間稼働率</sub></p>
</td>
<td width="50%">
  <img src="docs/assets/screenshots/probes.png" alt="ネットワーク品質：複数ソース計測マトリクス" width="100%">
  <p align="center"><sub><b>ネットワーク品質</b> · 複数ソース × 複数ターゲットの TCP / Ping / HTTP 計測。遅延・ロス・ジッター・スパークライン</sub></p>
</td>
</tr>
<tr>
<td width="50%">
  <img src="docs/assets/screenshots/status.png" alt="公開ステータスページ：メンテナンスバナー、ハートビート、稼働率" width="100%">
  <p align="center"><sub><b>公開ステータスページ</b> · <span class="mono">/status</span> はログイン不要。公開許可サービスのみ表示し、メンテナンス・稼働率・インシデント履歴を掲載</sub></p>
</td>
<td width="50%">
  <img src="docs/assets/screenshots/mobile.png" alt="モバイル向けレスポンシブ概要" width="100%">
  <p align="center"><sub><b>モバイル</b> · 390px レスポンシブ。小画面では 3D を軽量 SVG リソースリングに自動フォールバック</sub></p>
</td>
</tr>
</table>

ほかの画面（カタログ、インシデント履歴、タスクセンター、チームとトークン、ログイン、コンテナなど）は [简体中文 README](README.md) / [English README](README.en.md) で確認できます。

## 機能一覧

| モジュール | 内容 |
|---|---|
| 概要 | オンライン / ヘルス / 証明書の要約、3D フリート、リソースタイル、サービス状態、直近イベント |
| サーバー一覧 | 検索、グループ・状態フィルター、リアルタイム指標、スパークライン、1h〜180d のグラフ |
| サーバー詳細 | 概要（Swap / ネットワーク / ディスク I/O / 温度・バッテリー / 更新 / 再起動）、コア別 CPU、SMART / ZFS、systemd、Docker コンテナと Compose、ファイル管理、診断、journald、Web ターミナル、操作履歴 |
| サービスとネットワーク | 高度な HTTP チェック、TCP / Ping / DNS / TLS / MySQL / PostgreSQL / Redis / MQTT / SMTP / FTP / SFTP / WebSocket / Docker / Push プローブ、複数拠点ネットワーク計測 |
| カタログと公開ページ | グループ・アイコン・タグ付きサービス入口、読み取り専用の公開 `/status`、メンテナンス時間帯、公開インシデント履歴 |
| アラートとタスク | しきい値 + 継続時間、インシデント管理と MTTR、サイレント時間、Webhook / 飛書 / WeCom / DingTalk / メール / Bark / Telegram など。定期バックアップ・更新・診断・クイックコマンド |
| チームとセキュリティ | RBAC、API トークン、TOTP、暗号化保管庫、監査ログ、アクティブセッション管理 |
| 拡張機能 | リソース ACL、デプロイ変数、多段階 Procedure、複数ホスト一括操作、DDNS、軽量エージェント、Widget SDK、Prometheus `/metrics`、ブックマーク / グループ / グローバル検索、ツールボックス |
| クライアント | レスポンシブ PWA、Android WebView シェル（`android/`、Gradle 不要、Android SDK と JDK のみ） |

## クイックスタート（ローカル）

必要な環境：Python 3.11 以上（3.12 推奨）。

```bash
git clone https://github.com/badhope/opshub.git && cd opshub
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp config/inventory.example.yml config/inventory.yml     # 自分のサーバー用に編集（git 管理外）
cd backend
OPSHUB_DATA=/tmp/opshub-dev \
OPSHUB_INVENTORY=../config/inventory.yml \
OPSHUB_ADMIN_PASSWORD='replace-with-a-strong-password' \
OPSHUB_INSECURE_COOKIE=1 \
../.venv/bin/python -m uvicorn app:app --host 127.0.0.1 --port 17800
```

<http://127.0.0.1:17800> を開き、`admin` と上記パスワードでログインします。事前チェック：`.venv/bin/python scripts/doctor.py --inventory config/inventory.yml`。
`OPSHUB_INSECURE_COOKIE=1` はローカル HTTP デバッグ専用です。本番では HTTPS を使い、この変数を外してください。`OPSHUB_ADMIN_PASSWORD` が未設定の場合、初回起動時にランダムな初期パスワードが `$OPSHUB_DATA/initial-password.txt`（0600）に書き出されます。

## Linux サーバーへのデプロイ

ゲートウェイ 1 台で他のすべてのサーバーを管理できます。管理対象サーバーにエージェントは不要です。詳細な手順、Nginx 設定、環境変数、インベントリ項目は **[デプロイ・再利用ガイド](docs/DEPLOY.md)** を参照してください。

```bash
sudo useradd --system --create-home --home-dir /opt/opshub --shell /bin/bash opshub
sudo git clone https://github.com/badhope/opshub.git /opt/opshub
sudo python3 -m venv /opt/opshub/venv && sudo /opt/opshub/venv/bin/pip install -r /opt/opshub/requirements.txt
sudo cp /opt/opshub/config/inventory.example.yml /opt/opshub/config/inventory.yml
sudo chown opshub:opshub /opt/opshub/config/inventory.yml && sudo chmod 600 /opt/opshub/config/inventory.yml
sudo vim /opt/opshub/config/inventory.yml
# /etc/opshub.env（0600）を作成し、Nginx + HTTPS（deploy/nginx-opshub.conf.example）と systemd（deploy/opshub.service）を設定
sudo systemctl enable --now opshub && curl -fsS http://127.0.0.1:17800/api/health
```

## 設定例

`config/inventory.yml` は 1 ファイルだけ（git 管理外。保存するとコレクターが自動リロードします）：

```yaml
site:
  name: OpsHub
  public_url: https://ops.example.com

servers:
  - id: app-1
    name: アプリサーバー 01
    host: 203.0.113.20
    user: ubuntu
    key: /opt/opshub/.ssh/id_ed25519
    transport: ssh              # ゲートウェイ自身は local
    spec: 2C 4G / 60 GB
    units: [app.service, nginx.service]
    services:
      - id: app
        name: App
        unit: app.service
        health_url: https://app.example.com/api/health
      - id: ssh
        name: SSH ポート
        type: tcp
        target_host: app-1.example.com
        port: 22
      - id: cron
        name: バックアップ心拍
        type: push
        push_token: change_me_to_a_long_random_token
        grace_minutes: 5
```

すべての項目（`certificates`、`notifications`、`quick_commands`、メンテナンス時間帯、定期タスク、プローブルール、ステータスページなど）は [デプロイ・再利用ガイド](docs/DEPLOY.md#清单字段说明) を参照してください。

## セキュリティと境界

- マルチユーザー RBAC：管理者（保管庫とアカウント管理を含む全権限）、運用担当（閲覧 + 更新・起動停止・コンテナ・タスク・通知テスト）、閲覧者（読み取り専用）。TOTP 二要素認証を有効にし、有効な管理者を 1 人以上残してください。
- API トークンは `opshub_` で始まり、DB には SHA-256 ダイジェストのみ保存。平文は作成時に一度だけ表示されます。権限は作成者のロールに従い、有効期限と個別失効に対応。
- 公開されるのはインベントリに登録されたサーバー・サービス・ホワイトリストの systemd ユニットのみ。クイックコマンドは明示的に設定された読み取り専用コマンド文字列で、フロントエンドから任意のコマンドは実行できません。
- コンソールのパスワードは Argon2id ハッシュのみ。管理対象サーバーへの接続は SSH 鍵のみ。保管庫は Fernet で暗号化して SQLite に保存し、一覧 API はユーザー名・パスワードを返しません。
- セッション Cookie は `HttpOnly; Secure; SameSite=Lax`、書き込み API は `X-CSRF-Token` 必須、ログイン試行制限、WebSocket の Origin 検証、CSP などのセキュリティヘッダーを付与。
- 公開リポジトリにはコード・テンプレート・匿名化済みデモ画像のみ。実際の `inventory.yml`、`.env`、SSH 鍵、`vault.key`、`data/`、署名用 keystore、APK はコミットせず、CI でプライバシースキャンを実行します。

脆弱性の報告とデプロイの基本方針は [`SECURITY.md`](SECURITY.md) を参照してください。

## 技術スタック

| 領域 | 採用技術 |
|---|---|
| Web フレームワーク / バリデーション | FastAPI + uvicorn + httpx、Pydantic v2 |
| SSH / ターミナル / ハイライト | asyncssh + ptyprocess + xterm.js 5.3、Pygments |
| グラフ / あいまい検索 | ECharts 5.5.1、Fuse.js 7.1.0 |
| 3D オブザーバトリー | three.js r160 + OrbitControls + Bloom ポストプロセス（ローカル同梱、PBR テクスチャ） |
| セキュリティ / ストレージ | Argon2id、cryptography.Fernet、pyotp + segno、単一ファイル SQLite WAL |
| モバイル / Android | レスポンシブ PWA、依存ゼロの Android WebView シェル（`android/`） |

フロントエンドはビルド不要のネイティブ JS SPA で、サードパーティ資産はすべてローカルに同梱されています（外部 CDN なし）。収集は SSH 経由の読み取り専用 POSIX スクリプトのみで、管理対象サーバーに何もインストールしません。

## ドキュメント

- [デプロイ・再利用ガイド](docs/DEPLOY.md)（中国語）
- [API 概要](docs/API.md)（中国語）
- [変更履歴](CHANGELOG.md)
- [セキュリティ](SECURITY.md)

## ライセンス

[MIT](LICENSE)
