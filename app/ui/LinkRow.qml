import QtQuick
import "."

// 押せる1行
Item {
    id: row
    property string icon: ""
    property string text: ""
    property bool danger: false
    signal clicked()
    height: 38
    activeFocusOnTab: true
    Accessible.role: Accessible.Button
    Accessible.name: text
    Keys.onReturnPressed: clicked()
    Keys.onSpacePressed: clicked()
    Rectangle {
        anchors.fill: parent
        anchors.leftMargin: -10
        anchors.rightMargin: -10
        radius: 7
        color: area.containsMouse || row.activeFocus ? Theme.well : Qt.rgba(Theme.well.r, Theme.well.g, Theme.well.b, 0)
        Behavior on color { ColorAnimation { duration: Theme.ms(120) } }
    }
    Icon { anchors.verticalCenter: parent.verticalCenter; name: row.icon; size: 17; color: row.danger ? Theme.danger : Theme.sub }
    T { x: 28; width: parent.width - 28; height: parent.height; elide: Text.ElideRight; font.pixelSize: 13; text: row.text; color: row.danger ? Theme.danger : Theme.ink }
    MouseArea { id: area; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: row.clicked() }
}
