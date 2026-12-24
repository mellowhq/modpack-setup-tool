import QtQuick
import "."

// 細いスクロールバー（view は Flickable か ListView）
Item {
    id: bar
    property Flickable view
    readonly property real ratio: view && view.contentHeight > 0 ? Math.min(1, view.height / view.contentHeight) : 1
    readonly property real span: view ? Math.max(1, view.contentHeight - view.height) : 1
    width: 12
    visible: ratio < 0.999
    Rectangle {
        id: thumb
        x: 4
        width: drag.containsMouse || drag.pressed ? 7 : 4
        height: Math.max(36, bar.height * bar.ratio)
        y: bar.view ? (bar.height - height) * Math.max(0, Math.min(1, (bar.view.contentY - bar.view.originY) / bar.span)) : 0
        radius: 2
        color: drag.pressed ? Theme.sub : Theme.faint
        opacity: drag.containsMouse || drag.pressed || (bar.view && bar.view.moving) ? 0.9 : 0.4
        Behavior on width { NumberAnimation { duration: Theme.ms(110) } }
        Behavior on opacity { NumberAnimation { duration: Theme.ms(180) } }
    }
    MouseArea {
        id: drag
        anchors.fill: parent
        hoverEnabled: true
        preventStealing: true
        property real grab: 0
        function go(y) {
            const k = Math.max(0, Math.min(1, (y - grab) / Math.max(1, bar.height - thumb.height)))
            bar.view.contentY = bar.view.originY + k * bar.span
        }
        onPressed: (m) => { grab = m.y >= thumb.y && m.y <= thumb.y + thumb.height ? m.y - thumb.y : thumb.height / 2; go(m.y) }
        onPositionChanged: (m) => { if (pressed) go(m.y) }
    }
}
