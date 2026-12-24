pragma Singleton
import QtQuick

// 文章の取り出しと、画面のどこからでも呼べるメニュー・吹き出し
QtObject {
    readonly property var s: B.strings
    property var tip: null

    signal menuAsked(var anchor, var items, var pick)
    signal packOpened(string id, var from)

    function t(key, args) {
        let text = args && args.n === 1 && s[key + "_one"] ? s[key + "_one"] : s[key]
        if (text === undefined) { console.warn("missing text:", key); return key }
        if (args) for (const k in args) text = text.split("{" + k + "}").join(args[k])
        return text
    }
    function showTip(item, x, y, title, sub) {
        const at = item.mapToItem(null, x, y)
        tip = { x: at.x, y: at.y, title: title, sub: sub || "" }
    }
    function hideTip() { tip = null }
}
