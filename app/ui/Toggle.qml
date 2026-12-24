import QtQuick
import "."

// オン・オフのつまみ
Item {
    id: tg
    property bool checked: false
    property string label: ""
    property bool ring: false
    signal toggled(bool on)
    implicitWidth: 42
    implicitHeight: 24
    opacity: enabled ? 1 : 0.38
    activeFocusOnTab: true
    onActiveFocusChanged: ring = activeFocus && !area.pressed
    Accessible.role: Accessible.CheckBox
    Accessible.name: label
    Accessible.checked: checked
    Accessible.onToggleAction: tg.toggled(!tg.checked)
    Keys.onSpacePressed: tg.toggled(!tg.checked)
    Keys.onReturnPressed: tg.toggled(!tg.checked)
    Rectangle {
        anchors.fill: parent
        radius: 6
        color: tg.checked ? Theme.accent : (area.containsMouse ? Theme.wellHover : Theme.well)
        Behavior on color { ColorAnimation { duration: Theme.ms(150) } }
    }
    Rectangle {
        visible: tg.ring
        anchors.fill: parent
        anchors.margins: -3
        radius: 9
        color: "transparent"
        border.width: 2
        border.color: Theme.ink
    }
    Rectangle {
        y: 4
        x: tg.checked ? tg.width - width - 4 : 4
        width: area.pressed ? 19 : 16
        height: 16
        radius: 3
        color: tg.checked ? Theme.accentInk : Theme.faint
        Behavior on x { NumberAnimation { duration: Theme.ms(180); easing.type: Easing.OutCubic } }
        Behavior on width { NumberAnimation { duration: Theme.ms(100) } }
        Behavior on color { ColorAnimation { duration: Theme.ms(150) } }
    }
    MouseArea {
        id: area
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: tg.toggled(!tg.checked)
    }
}
