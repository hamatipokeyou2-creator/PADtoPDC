# PADtoPDC：Museによる図鑑辞書の定期更新指示書（schema 2）

## 目的

配布元の日本版アイコンを定期チェックし、新規・差し替えがあれば画像認識用の辞書だけを更新してGitHub Pagesに反映する。アプリ本体や認識・QR処理は変更しない。更新不要ならコミットしない。

- 対象：`hamatipokeyou2-creator/PADtoPDC` の `main`
- 公開先：https://hamatipokeyou2-creator.github.io/PADtoPDC/
- 配布元：`Mapaler/PADDashFormation/images/cards_ja`
- 更新チェックは現在の定期実行の設定を維持する。毎回この指示書の最新版を読む。
- 2026-12-19移行時点：14,453件、最大No.14479、145ページ。

## 辞書構造（重要）

`dictionary.json` はschema 2。画像は `dictionary-pages/001.png` 〜 `145.png` のような3桁以上の番号付きPNGに分割済み。1ファイルは2400×24px、最大100体の横一列。将来は146、147…と増やす。

- ページ番号 = floor((図鑑番号-1)/100)+1
- 横座標 = ((図鑑番号-1)%100)*24
- `pages` は配布元のページ別Git blob SHA-1、`image_pages` は対応する分割PNGのSHA-256。
- `sha256` はページ番号昇順の `image_pages` の64桁ハッシュを改行で連結（末尾改行なし）したUTF-8のSHA-256。
- `count` は各タイルのアルファ値が10より大きい画素が存在するタイルの総数。`max_id` はその最大図鑑番号。
- `source_commit` は取得した配布元のコミットSHA。日時はUTC ISO 8601で `updated_at` に記録する。
- `dictionary.png` は移行前の互換用画像。更新対象ではない。再生成・アップロードしない。
- `version.json`、`index.html` は辞書更新では変更不要。アプリは起動・復帰・再接続時に辞書更新を確認し、編集中のデータは保持する。

## 定期チェック・更新

1. GitHubのmainの最新状態から辞書JSONを読み、配布元のコミットを固定して画像一覧を確認する。
2. ローカルにリポジトリを取得できる場合はPython 3.10以上とPillowを使用し、以下を実行する。

       python tools/update_dictionary.py check

   `unchanged` なら終了。更新ありの場合、先に差分を確認する。

       python tools/update_dictionary.py preview --ref <source_commit>

3. 変更ページ、追加・修正・消失の各番号、件数、最大番号を確認する。既存番号の消失、配布元の不正な寸法、ハッシュ不一致、ページ欠落、予期しない差分があれば反映を保留して報告する。
4. 正常なら、同じ配布元コミットを指定して変更ページとJSONだけを生成する。

       python tools/update_dictionary.py update --ref <source_commit>
       python tools/update_dictionary.py verify

5. Git差分が `dictionary.json` および変更された `dictionary-pages/NNN.png` だけであることを確認する。既存ページは変更しない。テスト実行が可能なら次も実行する。

       python tests/dictionary_pages.py
       node tests/dictionary_loader.cjs
       python tests/results.py
       python tests/updates.py

   自動テスト未実施の場合、実施できた検証とできなかった検証を明記する。テスト失敗時は公開しない。

6. 最新mainが作業開始時の状態と一致することを確認して、変更ページとJSONを同一コミットでmainに反映する。GitHub Contents APIでファイルを1個ずつ別コミットにせず、GitまたはGit data API（blob → tree → commit → ref）を使う。競合・同時更新があれば最新状態からやり直す。強制上書き禁止。
7. GitHub上のJSONと変更ページのハッシュ・コミットを確認し、公開サイトで新しい辞書の件数・番号・日付が反映されたことを確認する。GitHub反映済みと公開反映済みは区別する。反映が未完了ならその旨を報告する。

## ローカル実行できない場合の同等処理

GitHub接続の容量制限に対応するため、全体PNGは扱わない。配布元から変更された `CARDS_NNN.PNG` のみ取得し、Git blob SHAを確認する。配布元のページは1024×1024px、10列×10行。各セルは102px間隔で先頭100×100pxを切り出し、Pillow BILINEARで24×24pxに縮小する。`tools/update_dictionary.py` の `convert_source` と同じ処理にして、横一列に配置する。透明部分は維持する。

変更ページの旧PNGと新PNGの画素を比較し、追加・差し替え・消失を抽出する。旧PNGの各タイルの占有と新PNGの占有から収録数、最大番号を更新する。変更されていないページのPNGとハッシュはそのまま。ページ別SHAと連結ハッシュを計算し、変更画像とJSONを同一コミットで反映する。正確なハッシュ検証や一括コミットができない場合は公開を保留する。

## 報告形式

- 結果：更新なし／更新・公開完了／GitHub反映済み・公開待ち／保留
- 辞書：更新日、件数（前→後）、最大番号（前→後）、追加番号、修正番号、消失番号、変更ページ
- 検証：ページ寸法、元画像SHA、PNG別SHA、JSONの集約ハッシュ、件数・最大番号、テスト、実機（未実施は未確認と明記）
- GitHub：コミットSHA、変更ファイル
- 公開サイト：表示または取得したJSONの更新状況
- 問題：未確認事項、保留理由など

通常の更新時に新たな22MBの画像を提出・公開する必要はない。更新が1ページなら、対象ページの約100〜180KBと辞書JSONだけをコミットする。
