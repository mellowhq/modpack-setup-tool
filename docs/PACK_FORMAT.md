# 共有フォルダ（パック）の書き方

共有フォルダは、次の形のフォルダです。zip にして渡すこともできます（zip の中にフォルダが1つ入っている形でも読めます）。

```
自由世界-魔法使い/
  pack.json        … 必須。どのMinecraft・ローダーで遊ぶかを書く
  mods/            … MOD の .jar
  config/          … 任意。設定ファイル（導入先にまだ無いものだけコピー）
  resourcepacks/   … 任意。同上
  shaderpacks/     … 任意。同上
  icon.png         … 任意。ランチャーに出るアイコン
```

## pack.json

```json
{
  "name": "自由世界 魔法使い",
  "minecraft": "1.21.1",
  "loader": "neoforge",
  "loaderVersion": "21.1.268",
  "memoryMb": 6144,
  "packVersion": "1.0",
  "author": "める",
  "notes": "魔法とボス戦のサーバー用",
  "server": { "name": "自由世界 魔法使い", "address": "magic.oqiba.com" },
  "mods": [
    { "file": "example-mod-1.0.jar", "url": "https://cdn.modrinth.com/...", "sha1": "..." }
  ]
}
```

| 項目 | 必須 | 説明 |
|---|---|---|
| name | はい | プロファイル名（ランチャーに出る名前）。ゲームフォルダの名前にもなる |
| minecraft | はい | `1.21.1` のような形 |
| loader | はい | `fabric` / `quilt` / `neoforge` / `forge` |
| loaderVersion | NeoForge・Forge は必須 | 例 `21.1.268`。Fabric・Quilt は空なら最新の安定版 |
| memoryMb | いいえ | おすすめのメモリ（MB）。導入時に利用者が変えられる |
| packVersion / author / notes | いいえ | 確認画面に出る |
| server | いいえ | 書くと、マイクラの「マルチプレイ」の一覧に参加先を足す（同じアドレスがあれば足さない） |
| mods | いいえ | ダウンロードするMOD。`file` は .jar の名前、`url` は https、`sha1` か `sha512` を書くと中身を照合する |

- MOD は、`mods/` フォルダに入れた .jar と、`pack.json` の `mods` に書いたものの両方が入ります。同じ名前なら、フォルダの実物を使います。
- 再度読み込むと更新になります。前回このツールが入れた MOD のうち、共有から外れたものだけを取り除きます。利用者が自分で入れた MOD には触りません。
- `config` などは、導入先に同じファイルが無い場合だけコピーします（利用者が直した設定を上書きしません）。

## 作り方（いちばん簡単な方法）

1. 自分のマイクラで、そのサーバーに入れる状態の `mods` フォルダを用意する。
2. 新しいフォルダを作り、その中に `mods` フォルダ（中身ごと）と、`pack.json` を置く。
3. Windows のメモ帳で pack.json を作ると、名前が「pack.json.txt」になることがあります（拡張子が隠れていて気づきにくい）。このツールはそれでも読めますが、保存するときは「ファイルの種類: すべてのファイル」にして「pack.json」で保存するのが確実です。
4. フォルダごと zip にして渡す（大きいときは、クラウドの共有リンクなどで渡す）。

MOD が多くて zip が大きいときは、`mods` に実物を入れず、`pack.json` の `mods` に URL を書く方法もあります。
