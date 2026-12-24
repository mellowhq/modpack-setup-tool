import QtQuick
import "."

// 文字。role で大きさと太さをそろえる
Text {
    property string role: "body"
    font.family: Theme.font
    font.pixelSize: ({ title: 28, head: 19, strong: 14, body: 14, small: 12, tiny: 11 })[role]
    font.weight: role === "title" ? Theme.heavy : (role === "head" || role === "strong") ? 700 : 400
    color: role === "small" || role === "tiny" ? Theme.sub : Theme.ink
    lineHeight: wrapMode === Text.NoWrap ? 1 : 1.35
    textFormat: Text.PlainText
    verticalAlignment: Text.AlignVCenter
}
