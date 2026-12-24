import QtQuick
import "."

// 検索の入力欄
Rectangle {
    id: field
    property alias text: input.text
    property string placeholder: ""
    function focusIn() { input.forceActiveFocus(); input.selectAll() }
    implicitHeight: 38
    implicitWidth: 220
    radius: 7
    color: Theme.well
    border.width: input.activeFocus ? 2 : 0
    border.color: Theme.ink
    Icon { x: 11; anchors.verticalCenter: parent.verticalCenter; name: "search"; size: 16; color: Theme.sub }
    T {
        x: 36
        width: parent.width - 46
        elide: Text.ElideRight
        anchors.verticalCenter: parent.verticalCenter
        visible: input.text === "" && !input.preeditText
        text: field.placeholder
        font.pixelSize: 13
        color: Theme.faint
    }
    TextInput {
        id: input
        x: 36
        width: parent.width - 36 - (clear.visible ? 34 : 10)
        height: parent.height
        verticalAlignment: TextInput.AlignVCenter
        clip: true
        color: Theme.ink
        font.family: Theme.font
        font.pixelSize: 13
        selectByMouse: true
        selectionColor: Theme.accent
        selectedTextColor: Theme.accentInk
        activeFocusOnTab: true
        Accessible.role: Accessible.EditableText
        Accessible.name: field.placeholder
        Keys.onEscapePressed: { text = ""; focus = false }
    }
    MouseArea { anchors.fill: parent; acceptedButtons: Qt.NoButton; cursorShape: Qt.IBeamCursor }
    Btn {
        id: clear
        visible: input.text !== ""
        anchors.right: parent.right
        anchors.rightMargin: 4
        anchors.verticalCenter: parent.verticalCenter
        width: 30; height: 30
        icon: "close"
        kind: "quiet"
        hint: Ui.t("clear")
        onClicked: { input.text = ""; input.forceActiveFocus() }
    }
}
