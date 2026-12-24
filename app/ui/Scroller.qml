import QtQuick
import "."

Item {
    id: sc
    default property alias body: holder.data
    property alias view: flick
    property alias contentY: flick.contentY
    property real contentHeight: holder.childrenRect.height
    Flickable {
        id: flick
        anchors.fill: parent
        contentWidth: width
        contentHeight: sc.contentHeight
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        Item { id: holder; width: flick.width; height: childrenRect.height }
    }
    Bar { view: flick; anchors.right: parent.right; anchors.rightMargin: -16; height: parent.height }
}
