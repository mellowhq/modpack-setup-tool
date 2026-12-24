import QtQuick
import "."

// 設定の1行。左に説明、右に操作
Item {
    id: row
    property string title: ""
    property string hint: ""
    property string path: ""
    property bool last: false
    default property alias control: slot.data
    width: parent ? parent.width : 0
    height: Math.max(words.height, slot.childrenRect.height) + 30
    Column {
        id: words
        anchors.verticalCenter: parent.verticalCenter
        width: row.width - slot.childrenRect.width - 32
        spacing: 3
        T { width: parent.width; wrapMode: Text.Wrap; font.weight: 700; text: row.title }
        T { visible: row.path !== ""; width: parent.width; elide: Text.ElideMiddle; role: "small"; text: row.path }
        T { visible: row.hint !== ""; width: parent.width; wrapMode: Text.Wrap; role: "small"; text: row.hint }
    }
    Item { id: slot; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; width: childrenRect.width; height: childrenRect.height }
    Rectangle { visible: !row.last; anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Theme.line }
}
