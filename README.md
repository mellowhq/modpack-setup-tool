# Modpack Setup Tool

共有フォルダ（または zip）を読み込むだけで、Minecraft Launcher に専用のプロファイルを作り、MOD を自動で入れる Windows アプリです。

- ランチャーの「.minecraft」とは別の、専用のゲームフォルダを作ります（いつもの環境を汚しません）
- Fabric / Quilt / NeoForge / Forge を、ランチャーに導入します
- 参加先のサーバーを、マルチプレイの一覧に追加できます
- 導入先（ランチャーのフォルダ、ゲームフォルダの場所）は、自動で探して、変えることもできます
- 設定画面の「更新を確認」から、アプリ自体も更新できます

## 使う人へ

1. [Releases](../../releases/latest) の `ModpackSetup-Setup.exe` をダウンロードして実行します。
2. 受け取った共有フォルダ（または zip）を、アプリにドラッグします。
3. 内容を確認して「導入する」を押します。
4. Minecraft Launcher を開き、「プレイ」ボタンの左のメニューで、導入したプロファイルを選んで起動します。

共有は、信頼できる人から受け取ったものだけを使ってください（MOD はプログラムなので、中身によってはパソコンに影響します）。

## 共有を作る人へ

いちばん簡単なのは Prism Launcher の書き出しです。

1. Prism Launcher で、遊ぶインスタンスを右クリック →「Export（エクスポート）」→「Prism Launcher (zip)」
2. できた zip をそのまま渡す（MOD の本体も、バージョンの情報も入っています）

「CurseForge (zip)」で書き出したものは MOD の本体が入っていないので使えません。Modrinth の .mrpack は使えます。

自分で一から作るときは、[docs/PACK_FORMAT.md](docs/PACK_FORMAT.md) を見てください。見本は [examples/jiyu-mahou](examples/jiyu-mahou) にあります。

## 開発

```
pip install PySide6-Essentials pytest
python -m pytest -q tests
python app/app.py
```

リリースは、GitHub の Actions で「release」を実行し、バージョン番号（例 0.1.0）を入れると、テスト → 組み立て → 公開まで自動で行います。
