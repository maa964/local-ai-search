# Local AI Search

ローカルPC内のMarkdown / txt / PDF / コードファイルをAIで自然言語検索するエンジン。

## 技術スタック

| レイヤー | 技術 |
|---------|------|
| Backend | Python 3.11, FastAPI, SQLite |
| Embedding | sentence-transformers (`all-MiniLM-L6-v2`) |
| Vector DB | FAISS (IndexFlatIP, cosine similarity) |
| Keyword | BM25Okapi (rank-bm25) |
| Frontend | HTML + HTMX + TailwindCSS (CDN) |

---

## 1. インストール

```bash
# Python 3.11 環境で実行
pip install -r requirements.txt
```

> **GPU なし環境**でも動作します（CPU 推論）。

---

## 2. インデックス作成

```bash
# カレントディレクトリをインデックス
python scripts/index_folder.py

# 特定ディレクトリを指定
python scripts/index_folder.py /home/user/Documents
python scripts/index_folder.py ~/Notes
```

対象拡張子: `.md` `.txt` `.py` `.js` `.ts` `.pdf`

チャンク設定:
- chunk_size = 500 words
- overlap = 100 words

初回実行時、embedding モデル (`all-MiniLM-L6-v2`, ~90MB) が自動ダウンロードされます。

---

## 3. サーバー起動

```bash
uvicorn app.main:app --reload
```

デフォルトポート: http://localhost:8000

---

## 4. 検索方法

### Web UI

ブラウザで http://localhost:8000 を開く。

検索バーに自然言語で入力:
```
Reactの状態管理について書いたメモ
Pythonのasync/awaitの使い方
データベース設計のベストプラクティス
```

### API

**POST /search**
```bash
curl -X POST http://localhost:8000/search \
  -H "Content-Type: application/json" \
  -d '{"query": "Reactの状態管理", "top_n": 5}'
```

**POST /index** — 実行中のサーバーに追加インデックスを指示
```bash
curl -X POST http://localhost:8000/index \
  -H "Content-Type: application/json" \
  -d '{"directory": "/path/to/new/folder"}'
```

**GET /files** — インデックス済みファイル一覧
```bash
curl http://localhost:8000/files
```

**GET /stats** — インデックス統計
```bash
curl http://localhost:8000/stats
```

---

## ディレクトリ構造

```
local-ai-search/
├── app/
│   ├── __init__.py
│   ├── main.py        # FastAPI アプリ
│   ├── search.py      # ハイブリッド検索 (Vector + BM25)
│   ├── indexer.py     # ファイルスキャン・チャンク・embed
│   ├── embeddings.py  # sentence-transformers ラッパー
│   ├── faiss_store.py # FAISS index 永続化
│   └── database.py    # SQLite CRUD
├── web/
│   ├── index.html     # トップページ
│   └── search.html    # 検索結果ページ
├── data/
│   ├── db.sqlite      # メタデータ DB (自動生成)
│   └── faiss.index    # ベクトルインデックス (自動生成)
├── scripts/
│   └── index_folder.py
├── requirements.txt
└── README.md
```

---

## 検索アルゴリズム

ハイブリッドスコア = Vector(0.6) + BM25(0.4)

1. クエリを `all-MiniLM-L6-v2` でembedding
2. FAISS (cosine similarity) で上位 20 件取得
3. BM25Okapi で全チャンクをスコアリング → 上位 20 件
4. 両スコアを加重平均して最終ランキング

---

## トラブルシューティング

| 問題 | 対処 |
|------|------|
| `faiss-cpu` インストールエラー | `pip install faiss-cpu --no-binary :all:` |
| PDF が空テキストになる | pdfminer.six が対応していない PDF は OCR が必要 |
| 検索が遅い | 初回クエリは JIT コンパイルで遅い。2回目以降は高速 |
| モデルダウンロードが遅い | `HF_ENDPOINT=https://hf-mirror.com` を設定して再試行 |
