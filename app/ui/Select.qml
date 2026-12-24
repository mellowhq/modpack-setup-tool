import QtQuick
import "."

// 押すと一覧が開く選択
Btn {
    id: sel
    property var options: []        // [{ key, label }]
    property var current
    property int maxWidth: 280
    signal picked(var key)
    trailing: "down"
    text: {
        const hit = options.find(o => o.key === current)
        return hit ? hit.label : ""
    }
    onClicked: Ui.menuAsked(sel, options.map(o => ({ key: o.key, label: o.label, checked: o.key === current })), key => sel.picked(key))
}
