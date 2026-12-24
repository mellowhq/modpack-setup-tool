import QtQuick
import "."

// 整数を選ぶスライダー
Item {
    id: sl
    property int from: 2
    property int to: 16
    property int value: 4
    property string label: ""
    property bool ring: false
    signal moved(int v)
    signal released(int v)
    implicitHeight: 28
    implicitWidth: 240
    readonly property real k: to > from ? (value - from) / (to - from) : 0
    activeFocusOnTab: true
    onActiveFocusChanged: ring = activeFocus && !area.pressed
    Accessible.role: Accessible.Slider
    Accessible.name: label
    function step(d) { const v = Math.max(from, Math.min(to, value + d)); if (v !== value) { sl.moved(v); sl.released(v) } }
    Keys.onLeftPressed: step(-1)
    Keys.onRightPressed: step(1)

    Row {
        id: ticks
        anchors.verticalCenter: parent.verticalCenter
        spacing: 3
        readonly property int n: Math.max(1, sl.to - sl.from + 1)
        Repeater {
            model: ticks.n
            Rectangle {
                required property int index
                readonly property bool on: index <= sl.value - sl.from
                width: (sl.width - ticks.spacing * (ticks.n - 1)) / ticks.n
                height: index === sl.value - sl.from ? 22 : 12
                anchors.verticalCenter: parent.verticalCenter
                radius: 3
                color: on ? Theme.accent : (area.containsMouse ? Theme.wellHover : Theme.well)
                Behavior on height { NumberAnimation { duration: Theme.ms(140); easing.type: Easing.OutCubic } }
                Behavior on color { ColorAnimation { duration: Theme.ms(140) } }
            }
        }
    }
    Rectangle { visible: sl.ring; anchors.fill: parent; anchors.margins: -4; radius: 7; color: "transparent"; border.width: 2; border.color: Theme.ink }
    MouseArea {
        id: area
        anchors.fill: parent
        hoverEnabled: true
        preventStealing: true
        cursorShape: Qt.PointingHandCursor
        function pick(x) {
            const v = sl.from + Math.max(0, Math.min(ticks.n - 1, Math.floor(x / sl.width * ticks.n)))
            if (v !== sl.value) sl.moved(v)
        }
        onPressed: (m) => pick(m.x)
        onPositionChanged: (m) => { if (pressed) pick(m.x) }
        onReleased: sl.released(sl.value)
    }
}
