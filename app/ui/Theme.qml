pragma Singleton
import QtQuick

// 色・文字・動きの長さ。枠は無彩色にして、色は MOD の絵から取る
QtObject {
    id: th
    readonly property bool dark: B.dark
    readonly property string motion: B.cfg.motion

    property color ground: dark ? "#17191c" : "#ffffff"
    property color rail: dark ? "#101214" : "#f1f3f4"
    property color well: dark ? "#23272b" : "#eceef0"
    property color wellHover: dark ? "#2e3338" : "#dfe3e6"
    property color line: dark ? "#2a2f34" : "#e1e4e7"
    property color ink: dark ? "#f2f4f5" : "#14171a"
    property color sub: dark ? "#a2abb3" : "#59626b"
    property color faint: dark ? "#6f7982" : "#87919a"
    property color danger: dark ? "#ff8378" : "#c42b1c"
    property color warn: dark ? "#f0b45a" : "#9a5b00"
    property color accent: accents[B.cfg.accent][dark ? 1 : 0]
    readonly property color accentInk: B.cfg.accent === "mono" ? (dark ? "#14171a" : "#ffffff") : (dark ? "#0d1013" : "#ffffff")

    readonly property var accents: ({
        mono: ["#14171a", "#f2f4f5"], green: ["#1c7a45", "#5fce8f"], blue: ["#1f63d1", "#7fb0ff"],
        red: ["#c3352b", "#ff8b80"], orange: ["#b45309", "#f7a653"], purple: ["#6d3fc0", "#bd9bff"]
    })

    Behavior on ground { ColorAnimation { duration: th.ms(200) } }
    Behavior on rail { ColorAnimation { duration: th.ms(200) } }
    Behavior on well { ColorAnimation { duration: th.ms(200) } }
    Behavior on ink { ColorAnimation { duration: th.ms(200) } }
    Behavior on accent { ColorAnimation { duration: th.ms(200) } }

    readonly property string font: B.uiFont
    readonly property bool seed: font === "LINE Seed JP"
    readonly property int heavy: seed ? 800 : 700
    readonly property string mono: B.monoFont

    // 動きの長さ。設定の「アニメーション」で変わる
    function ms(n) { return motion === "off" ? 0 : motion === "less" ? Math.round(n * 0.55) : n }
    function move(px) { return motion === "full" ? px : 0 }

    function mix(a, b, k) {
        return Qt.rgba(a.r + (b.r - a.r) * k, a.g + (b.g - a.g) * k, a.b + (b.b - a.b) * k, a.a + (b.a - a.a) * k)
    }
    // MOD の絵から決めた色相を、どの色でも同じ明るさに見えるように（OKLCH で）塗る
    function lab(tint) {
        const c = Qt.hsva(tint[0], 0.85, 0.9, 1)
        const f = v => v <= 0.04045 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4)
        const r = f(c.r), g = f(c.g), b = f(c.b)
        const l = Math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b)
        const m = Math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b)
        const s = Math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b)
        return Math.atan2(0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s, 1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s)
    }
    function paint(tint, light, chroma) {
        let h = lab(tint)
        // 黄色は暗くすると濁るので、暗いときだけ茶色のほうへ寄せる
        if (light < 0.5 && h > 1.0 && h < 2.1) h = h - (1 - Math.abs(h - 1.55) / 0.55) * 0.5
        const a = Math.cos(h) * chroma, b = Math.sin(h) * chroma
        const l = Math.pow(light + 0.3963377774 * a + 0.2158037573 * b, 3)
        const m = Math.pow(light - 0.1055613458 * a - 0.0638541728 * b, 3)
        const s = Math.pow(light - 0.0894841775 * a - 1.291485548 * b, 3)
        const f = v => Math.max(0, Math.min(1, v <= 0.0031308 ? 12.92 * v : 1.055 * Math.pow(v, 1 / 2.4) - 0.055))
        return Qt.rgba(f(4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s), f(-1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s),
                       f(-0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s), 1)
    }
    function field(tint) {
        if (!tint || tint.length < 2) return dark ? "#23272b" : "#dfe3e6"
        const k = Math.min(1, tint[1] / 0.55)
        return dark ? paint(tint, 0.37, 0.075 * k) : paint(tint, 0.825, 0.092 * k)
    }
    function fieldWell(tint) {
        if (!tint || tint.length < 2) return dark ? "#1b1f22" : "#cdd3d7"
        const k = Math.min(1, tint[1] / 0.55)
        return dark ? paint(tint, 0.295, 0.058 * k) : paint(tint, 0.755, 0.094 * k)
    }
    readonly property color fieldSub: dark ? "#c4ccd2" : "#3a4046"
}
