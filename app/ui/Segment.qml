import QtQuick
import "."

// 並んだ選択肢から1つ選ぶ。選ぶと下地がすべって動く
Item {
    id: seg
    property var options: []        // [{ key, label }]
    property var current
    signal picked(var key)
    readonly property int index: options.findIndex(o => o.key === current)
    implicitHeight: 38
    implicitWidth: row.implicitWidth + 6

    Rectangle { anchors.fill: parent; radius: 7; color: Theme.well }
    Rectangle {
        id: thumb
        readonly property Item target: seg.index >= 0 && buttons.count > seg.index ? buttons.itemAt(seg.index) : null
        property bool ready: false
        y: 3
        height: parent.height - 6
        x: target ? target.x + 3 : 3
        width: target ? target.width : 0
        radius: 5
        color: Theme.dark ? "#3a4046" : "#ffffff"
        border.width: Theme.dark ? 0 : 1
        border.color: Theme.line
        Behavior on x { enabled: thumb.ready; NumberAnimation { duration: Theme.ms(200); easing.type: Easing.OutCubic } }
        Behavior on width { enabled: thumb.ready; NumberAnimation { duration: Theme.ms(200); easing.type: Easing.OutCubic } }
        Component.onCompleted: Qt.callLater(() => thumb.ready = true)
    }
    Row {
        id: row
        x: 3
        height: parent.height
        Repeater {
            id: buttons
            model: seg.options
            Item {
                id: opt
                required property var modelData
                readonly property bool on: modelData.key === seg.current
                width: text.implicitWidth + 28
                height: row.height
                activeFocusOnTab: true
                Accessible.role: Accessible.RadioButton
                Accessible.name: modelData.label
                Accessible.checked: on
                Keys.onReturnPressed: seg.picked(modelData.key)
                Keys.onSpacePressed: seg.picked(modelData.key)
                T {
                    id: text
                    anchors.centerIn: parent
                    text: opt.modelData.label
                    font.pixelSize: 13
                    font.weight: 700
                    font.underline: opt.activeFocus && !hit.pressed
                    color: opt.on || hit.containsMouse ? Theme.ink : Theme.sub
                    Behavior on color { ColorAnimation { duration: Theme.ms(120) } }
                }
                MouseArea { id: hit; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: seg.picked(opt.modelData.key) }
            }
        }
    }
}
