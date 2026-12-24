import QtQuick
import "."

// 場所の表示と「変更」
Item {
    id: block
    property string label: ""
    property string path: ""
    property string hint: ""
    property bool bad: false
    signal change()
    height: col.height
    Column {
        id: col
        width: parent.width
        spacing: 2
        Item {
            width: parent.width; height: 32
            T { height: 32; role: "strong"; font.pixelSize: 13; text: block.label }
            Btn { anchors.right: parent.right; anchors.rightMargin: -10; height: 32; kind: "quiet"; text: Ui.t("change"); hint: block.label + " " + text; onClicked: block.change() }
        }
        T { width: parent.width; wrapMode: Text.WrapAnywhere; maximumLineCount: 2; elide: Text.ElideRight; role: "small"; color: block.bad ? Theme.danger : Theme.sub; text: block.path }
        T { visible: block.hint !== ""; width: parent.width; topPadding: 3; wrapMode: Text.Wrap; role: "small"; color: Theme.faint; text: block.hint }
    }
}
