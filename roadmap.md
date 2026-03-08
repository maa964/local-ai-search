# Local AI Search — Roadmap

---

## Phase 1: コア実装 ✅ 完了

- [x] プロジェクト初期構成 (ディレクトリ / requirements.txt)
- [x] SQLite スキーマ設計 (files / chunks テーブル)
- [x] ファイル読み込み & テキスト抽出 (.md .txt .py .js .ts .pdf)
- [x] チャンク分割 (500 words / overlap 100)
- [x] Embedding 生成 (sentence-transformers all-MiniLM-L6-v2)
- [x] FAISS インデックス保存・読み込み
- [x] ベクトル検索 (cosine similarity)
- [x] BM25 キーワード検索 (rank-bm25)
- [x] ハイブリッドスコア融合 (Vector×0.6 + BM25×0.4)
- [x] FastAPI エンドポイント (POST /index, POST /search, GET /files, GET /stats)
- [x] Web UI (index.html / search.html — HTMX + TailwindCSS)
- [x] CLI インデクサー (scripts/index_folder.py)
- [x] エラーハンドリング (PDF解析失敗 / 文字コード / DB障害 / embedding失敗)
- [x] 非同期 API (ThreadPoolExecutor)
- [x] README.md

---

## Phase 2: 検索品質向上

- [ ] **再ランキング (Cross-Encoder)**
  - `cross-encoder/ms-marco-MiniLM-L-6-v2` で上位候補を再スコアリング
  - BM25+Vector のトップ20件に適用
- [ ] **スニペットハイライト**
  - 検索クエリの単語に `<mark>` タグを付与して視認性向上
- [ ] **ファイルタイプ別ウェイト調整**
  - .md / .pdf はドキュメント重視、.py/.ts はコード構造重視の係数設定
- [ ] **クエリ拡張**
  - 同義語・関連語を自動付与してリコール向上
- [ ] **多言語対応 Embedding**
  - `paraphrase-multilingual-MiniLM-L12-v2` に切り替えオプション追加

---

## Phase 3: インデックス管理

- [ ] **差分インデックス**
  - ファイルの mtime を記録し、変更されたファイルのみ再インデックス
- [ ] **ファイル削除検知**
  - インデックス済みファイルが消えた場合に DB / FAISS から自動削除
- [ ] **ウォッチモード**
  - `watchdog` ライブラリでディレクトリ変更を監視して自動インデックス更新
- [ ] **インデックス進捗 API**
  - `GET /index/status` でインデックス進捗をリアルタイム取得 (SSE)
- [ ] **複数ディレクトリ管理**
  - 複数のウォッチディレクトリを設定ファイルで管理

---

## Phase 4: UI/UX 改善

- [ ] **ファイルプレビュー**
  - 検索結果からファイル全文をモーダル表示
- [ ] **検索フィルター**
  - 拡張子 / インデックス日時 / ファイルサイズでフィルタリング
- [ ] **キーボードショートカット**
  - `/` でフォーカス、`↑↓` で結果ナビゲーション、`Enter` でファイルを開く
- [ ] **検索履歴**
  - LocalStorage に履歴保存・候補サジェスト表示
- [ ] **ファイルを OS で開く**
  - 検索結果から `xdg-open` / `open` でネイティブアプリ起動
- [ ] **ダークモード切替**
  - TailwindCSS の `dark:` クラスでライト/ダーク切替ボタン

---

## Phase 5: パフォーマンス最適化

- [ ] **FAISS IVF インデックス移行**
  - ベクトル数 10万超で `IndexIVFFlat` に自動切替
- [ ] **Embedding バッチ並列化**
  - `concurrent.futures.ThreadPoolExecutor` で複数ファイルを並列 embed
- [ ] **SQLite FTS5 統合**
  - BM25 を rank-bm25 (オンメモリ) → SQLite FTS5 (永続) に移行
- [ ] **レスポンスキャッシュ**
  - 同一クエリの結果を TTL 付きでキャッシュ (diskcache)
- [ ] **FAISS GPU 対応**
  - `faiss-gpu` への切替オプション (CUDA 環境のみ)

---

## Phase 6: 設定・拡張性

- [ ] **設定ファイル対応**
  - `config.yaml` で embedding モデル・チャンクサイズ・ウォッチディレクトリを管理
  - pydantic-settings で環境変数オーバーライド対応
- [ ] **プラグイン式テキスト抽出**
  - Word (.docx) / Excel (.xlsx) / Notion エクスポート対応
  - `python-docx`, `openpyxl` 対応
- [ ] **Webhook 通知**
  - インデックス完了時に外部 URL へ POST 通知
- [ ] **認証**
  - Basic 認証 or API キー認証 (外部公開時向け)

---

## Phase 7: LLM 統合 (RAG)

- [ ] **RAG エンドポイント**
  - `POST /ask` — 検索結果をコンテキストとして LLM に渡して回答生成
  - llama-cpp-python (ローカル GGUF) 対応
- [ ] **ストリーミング応答**
  - Server-Sent Events で LLM 回答をリアルタイムストリーム
- [ ] **引用表示**
  - LLM 回答と参照チャンク・ファイルをセットで表示
- [ ] **Ollama 統合**
  - Ollama API 経由でローカル LLM を選択可能に

---

## Phase 8: 配布・運用

- [ ] **Docker 対応**
  - `Dockerfile` + `docker-compose.yml` でワンコマンド起動
- [ ] **pyproject.toml 移行**
  - uv + Ruff によるコード品質管理
- [ ] **テストスイート**
  - `pytest` でインデクサー・検索・API エンドポイントの単体テスト
- [ ] **CI (GitHub Actions)**
  - push 時に lint + test 自動実行
- [ ] **バイナリ配布**
  - `pyinstaller` で Windows/macOS/Linux 向けスタンドアロン実行ファイル生成

---

## 優先度まとめ

| Phase | 優先度 | 難易度 | 効果 |
|-------|--------|--------|------|
| 2 検索品質 | ★★★ 高 | 中 | 検索精度が大きく向上 |
| 3 差分インデックス | ★★★ 高 | 中 | 実用性に直結 |
| 4 UI/UX | ★★☆ 中 | 低 | 使いやすさ向上 |
| 5 パフォーマンス | ★★☆ 中 | 高 | 大量ファイル対応 |
| 6 設定・拡張 | ★☆☆ 低 | 低 | 柔軟性向上 |
| 7 LLM/RAG | ★★☆ 中 | 高 | 機能差別化 |
| 8 配布・運用 | ★☆☆ 低 | 中 | 配布時に必要 |
