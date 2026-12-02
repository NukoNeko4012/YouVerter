# YouVerter

Flask + FFmpeg の動画・音声ファイル変換アプリ。ファイルをアップロードし、MP4 / WebM / MKV / MP3 / WAV / M4A / OGG に変換できます。

**注意:** YouTube URLからのダウンロード機能はありません。権利を持つローカルファイルを変換するアプリです。

## ローカル起動

FFmpeg と Python 3.12+ をインストールした後:

```bash
pip install -r requirements.txt
python app.py
```

http://localhost:10000 を開きます。

## Docker

```bash
docker build -t youverter .
docker run --rm -p 10000:10000 youverter
```

## Render

1. Renderの Dashboard → New → Blueprint を選択
2. GitHubの `NukoNeko4012/YouVerter` リポジトリを接続
3. `render.yaml` を使ってBlueprintを作成・デプロイ

Docker Web Service として直接接続することもできます。`/health` はヘルスチェック用です。

## 制約

- アップロード上限: 50MB（`MAX_UPLOAD_MB`）
- 変換の実行時間上限: 120秒（`CONVERSION_TIMEOUT_SECONDS`）
- 一時ファイルは変換後に削除。永続ストレージへの保存なし
- Render無料枠ではCPU性能、メモリ、リクエスト時間やスリープによって大きいファイルの変換が失敗する場合があります
- 公開サービスにする場合は別途レート制限、利用認証、同時実行の制御などを検討してください
