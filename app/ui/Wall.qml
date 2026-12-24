import QtQuick
import "."

// MOD を持ち物のように並べる壁。数に合わせてマスの大きさが決まる
Item {
    id: wall
    property var mods: []
    property int gap: 6
    property int maxCell: 72
    property int minCell: 24
    property color well: Theme.well
    property bool tips: false
    property bool snug: true
    property real align: 0.5            // 縦に余ったときの置き場所（0 上 〜 1 下）
    property bool tracking: false      // true の間は、done に入った MOD だけ点灯する
    property var done: ({})
    property bool sweeping: false      // 読み込み中の波
    property point pointer: Qt.point(-999, -999)
    property real reach: 0             // pointer のまわりを光らせる広さ（0 で無し）
    property rect notch: Qt.rect(0, 0, 0, 0) // 中央を空けるときの、左の列・上の行・列数・行数
    property real phase: 0

    readonly property int count: mods ? mods.length : 0
    // 全部入る中で大きめのマスを選び、下の余りがいちばん少ない列数にする
    readonly property int cols: {
        if (width <= 0 || height <= 0) return 1
        let base = 0
        for (let s = maxCell; s >= minCell && !base; s -= 2) {
            const c = Math.floor((width + gap) / (s + gap))
            if (c > 0 && c * Math.floor((height + gap) / ((width + gap) / c)) >= count) base = c
        }
        if (!base) return Math.max(1, Math.floor((width + gap) / (minCell + gap)))
        if (!snug) return base
        let best = base, score = 1e9
        for (let c = base; c <= base + 4; c++) {
            const p = (width + gap) / c
            if (p - gap < minCell) break
            const r = Math.floor((height + gap) / p)
            const left = height + gap - r * p + (c - base) * 9 + Math.max(0, r - Math.ceil(count / c)) * 32
            if (c * r >= count && left < score) { best = c; score = left }
        }
        return best
    }
    readonly property real pitch: (width + gap) / cols
    readonly property real cell: pitch - gap
    readonly property int rows: Math.max(1, Math.floor((height + gap + 1) / pitch))
    readonly property real slack: Math.max(0, height + gap - rows * pitch)
    readonly property int total: Math.min(600, cols * rows)
    property int hover: -1

    function each(fn) { for (let i = 0; i < cells.count; i++) { const c = cells.itemAt(i); if (c) fn(c, i % cols, Math.floor(i / cols)) } }
    function enter() { each((c, x, y) => c.drop(90 + (x + y * 1.6) * 20 + (x * 7 + y * 13) % 5 * 12)) }
    function wave(fromX) { each((c, x) => { if (c.filled) c.pop(Math.abs(x - (fromX === undefined ? 0 : fromX)) * 26) }) }
    function celebrate() { each((c, x, y) => c.pop(Math.hypot(x - cols / 2, y - rows) * 46)) }

    NumberAnimation on phase { running: wall.sweeping && wall.visible; from: 0; to: 1; duration: 1300; loops: Animation.Infinite }

    Repeater {
        id: cells
        model: wall.total
        Cell {
            readonly property int cx: index % wall.cols
            readonly property int cy: Math.floor(index / wall.cols)
            readonly property bool over: wall.count > wall.total && index === wall.total - 1
            x: cx * wall.pitch
            y: cy * wall.pitch + wall.slack * wall.align
            width: wall.cell
            height: wall.cell
            well: wall.well
            visible: !(cx >= wall.notch.x && cx < wall.notch.x + wall.notch.width && cy >= wall.notch.y && cy < wall.notch.y + wall.notch.height)
            mod: !over && index < wall.count ? wall.mods[index] : null
            extra: over ? "+" + (wall.count - wall.total + 1) : ""
            hovered: wall.hover === index && filled
            lit: !wall.tracking || (filled && wall.done[mod.file] === true)
            glow: {
                if (wall.sweeping) {
                    const span = wall.cols + wall.rows + 8
                    const d = Math.abs(cx + cy - (wall.phase * span - 4))
                    return Math.max(0, 1 - d / 3.5) * 0.7
                }
                if (wall.reach > 0) return Math.max(0, 1 - Math.hypot(x + width / 2 - wall.pointer.x, y + height / 2 - wall.pointer.y) / wall.reach)
                return 0
            }
        }
    }
    MouseArea {
        anchors.fill: parent
        enabled: wall.tips
        hoverEnabled: wall.tips
        acceptedButtons: Qt.NoButton
        onPositionChanged: (m) => {
            const top = wall.slack * wall.align, my = m.y - top
            const cx = Math.floor(m.x / wall.pitch), cy = Math.floor(my / wall.pitch), i = cy * wall.cols + cx
            const inside = my >= 0 && m.x - cx * wall.pitch < wall.cell && my - cy * wall.pitch < wall.cell && i < Math.min(wall.count, wall.total)
            const next = inside ? i : -1
            if (next === wall.hover) return
            wall.hover = next
            if (next < 0) { Ui.hideTip(); return }
            const mod = wall.mods[next]
            Ui.showTip(wall, cx * wall.pitch + wall.cell / 2, top + cy * wall.pitch + wall.cell + 6, mod.name, mod.version)
        }
        onExited: { wall.hover = -1; Ui.hideTip() }
    }
}
