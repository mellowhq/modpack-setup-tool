import QtQuick
import "."

// ボタン。kind は primary / plain / quiet / danger
Item {
    id: btn
    property string text: ""
    property string icon: ""
    property string trailing: ""
    property string kind: "plain"
    property bool big: false
    property bool selected: false
    property string hint: text
    property color base: kind === "primary" ? Theme.accent : (kind === "quiet" && !selected) ? "transparent" : Theme.well
    property color fore: kind === "primary" ? Theme.accentInk : kind === "danger" ? Theme.danger : kind === "quiet" ? Theme.sub : Theme.ink
    property alias hovered: area.containsMouse
    property color veil: Theme.well    // quiet のとき、重ねる下地
    property bool ring: false
    signal clicked()

    implicitHeight: big ? 50 : 38
    implicitWidth: text ? row.implicitWidth + (big ? 44 : 28) : implicitHeight
    opacity: enabled ? 1 : 0.38
    activeFocusOnTab: true
    onActiveFocusChanged: ring = activeFocus && !area.pressed
    Accessible.role: Accessible.Button
    Accessible.name: hint
    Accessible.onPressAction: btn.clicked()
    Keys.onReturnPressed: btn.clicked()
    Keys.onSpacePressed: btn.clicked()

    Behavior on opacity { NumberAnimation { duration: Theme.ms(140) } }

    Rectangle {
        id: face
        anchors.fill: parent
        radius: btn.big ? 9 : 7
        scale: area.pressed ? 0.97 : 1
        color: {
            const over = area.containsMouse || area.pressed
            if (btn.kind === "primary") return over ? Theme.mix(btn.base, Theme.ground, 0.16) : btn.base
            if (btn.kind === "quiet") return over || btn.selected ? btn.veil : Qt.rgba(btn.veil.r, btn.veil.g, btn.veil.b, 0)
            return over ? Theme.wellHover : btn.base
        }
        Behavior on scale { NumberAnimation { duration: Theme.ms(110); easing.type: Easing.OutCubic } }
        Behavior on color { ColorAnimation { duration: Theme.ms(120) } }
    }
    Rectangle {
        visible: btn.ring
        anchors.fill: parent
        anchors.margins: -3
        radius: face.radius + 3
        color: "transparent"
        border.width: 2
        border.color: Theme.ink
    }
    Row {
        id: row
        anchors.centerIn: parent
        spacing: btn.big ? 10 : 8
        Icon {
            visible: btn.icon !== ""
            name: btn.icon
            size: btn.big ? 19 : 17
            color: btn.fore
            anchors.verticalCenter: parent.verticalCenter
        }
        T {
            visible: btn.text !== ""
            text: btn.text
            role: "strong"
            font.pixelSize: btn.big ? 16 : 13
            color: btn.fore
            anchors.verticalCenter: parent.verticalCenter
        }
        Icon {
            visible: btn.trailing !== ""
            name: btn.trailing
            size: 14
            color: btn.fore
            anchors.verticalCenter: parent.verticalCenter
        }
    }
    MouseArea {
        id: area
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: btn.clicked()
        onContainsMouseChanged: {
            if (btn.text === "" && containsMouse) Ui.showTip(btn, btn.width / 2, btn.height + 6, btn.hint)
            else if (btn.text === "") Ui.hideTip()
        }
    }
}
