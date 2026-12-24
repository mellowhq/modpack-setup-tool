# Modpack Setup Tool

共有フォルダ（または zip）を読み込むだけで、Minecraft Launcher に専用のプロファイルを作り、MOD を自動で入れる Windows アプリです。

- ランチャーの「.minecraft」とは別の、専用のゲームフォルダを作ります（いつもの環境を汚しません）
- Fabric / Quilt / NeoForge / Forge に対応。参加先のサーバーも、マルチプレイの一覧に入ります
- 導入先（ランチャーのフォルダ、ゲームフォルダの場所）は自動で探します。変えることもできます
- 導入したあとに、メモリの変更、MOD の一覧と検索、ログのコピーができます
- 日本語・English・한국어・简体中文・繁體中文
- アプリ自体も、設定の「更新を確認」から更新できます

## 使う人へ

1. [Releases](../../releases/latest) の `ModpackSetup-Setup.exe` をダウンロードして実行します。
2. 受け取った共有フォルダ（または zip）を、アプリにドラッグします。
3. 内容を確認して「導入する」を押します。
4. 「遊ぶ」を押すと Minecraft Launcher が開きます。「プレイ」ボタンの左が導入した名前になっているのを確かめて、「プレイ」を押します。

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

- `app/core.py` `install.py` `loaders.py` … 共有の読み込みと導入
- `app/modinfo.py` … jar から MOD の名前とアイコンを読む
- `app/backend.py` … 画面とのつなぎ役
- `app/ui/` … 画面（QML）
- `app/lang/` … 文章。言語を増やすときは json を1つ足して、`app/i18n.py` の一覧に加えます

main 以外のブランチに置くと、GitHub の Windows で組み立てて全画面を開く確認が動きます。
公開は Actions で「release」を実行し、バージョン番号（例 0.2.0）を入れます。テスト、組み立て、全画面の確認、公開まで自動です。

## ライセンスについて

画面の書体に LINE Seed JP（© LY Corporation、SIL Open Font License 1.1）を同梱しています。全文は `app/ui/fonts/OFL.txt` にあります。
