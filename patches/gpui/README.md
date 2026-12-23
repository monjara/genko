# GPUI のローカルパッチ

公式 Zed の `main` は GPUI を別リポジトリに移しています。2026-12-22 に確認した最新 Zed のコミットが指定する GPUI を使用しています。

- Zed: [`424843ec7fd80495be12ed3d7daaa4f4dbc4dacf`](https://github.com/zed-industries/zed/commit/424843ec7fd80495be12ed3d7daaa4f4dbc4dacf)
- GPUI: [`ae352876787d0f3ec39592b7ba8fc6186eb4700e`](https://github.com/zed-industries/gpui/commit/ae352876787d0f3ec39592b7ba8fc6186eb4700e)

`Cargo.toml` の `gpui` と `gpui_platform` は公式リポジトリの同じコミットに固定し、`[patch]` で `vendor/gpui` のソースを参照します。両方を置き換えることで、プラットフォーム実装を含む内部の path 依存も同じソースに揃えています。

ソース一式はコミットしません。`python3 scripts/prepare-gpui.py` が固定コミットを shallow fetch して、名前順にパッチを適用します。パッチ適用が失敗した場合は準備途中のソースを公開せず、既存の `vendor/gpui` に変更がある場合も上書きしません。

## パッチ

- `0001-vertical-text.patch`: 縦書き用の `vert` / `vrt2` 指定、回転したグリフの描画、Apple のテキスト処理での縦書き字形の有効化。旧フォークの処理を GPUI 0.3 の描画キャッシュとフォント管理に合わせています。
- `0002-workspace-root.patch`: Cargo がローカル置換した2クレートの workspace を草稿側と誤認しないよう、GPUI 側の workspace を明示します。

## 更新

1. 公式 Zed の `Cargo.toml` で採用されている GPUI のコミットを確認する。
2. このリポジトリの `Cargo.toml` にある2つの `rev` と、`flake.nix` の `gpui-src.url` を同じコミットに更新する。
3. `vendor/gpui` に必要な手元の変更があれば保存し、ディレクトリを別名に移動する。
4. `python3 scripts/prepare-gpui.py` を実行する。競合する場合は新しい公式ソースに変更を移植し、`git diff` でパッチを更新する。
5. `nix flake lock` と `cargo check --workspace` を実行し、更新されたロックファイルを含めて確認する。Rust の必要バージョンが変わった場合は `rust-toolchain.toml` と CI のツールチェーン指定も更新する。
6. `cargo build --locked`、`cargo test --workspace --locked` と、縦書き・回転文字・IME の実機確認を行う。

Nix のパッケージビルドは `gpui-src` から同じソースを取得し、同じパッチを適用します。ローカルの `vendor/gpui` には依存しません。
