import QtQuick
import "."

// 持ち物のマス目1つ。mod が入ると絵（無ければ頭文字）が出る
Item {
    id: cell
    property var mod: null
    property string extra: ""
    property bool lit: true
    property real glow: 0
    property color well: Theme.well
    property bool hovered: false
    readonly property bool filled: !!mod

    function drop(delay) {
        if (!filled || Theme.motion === "off") return
        art.opacity = 0
        dropPause.duration = Theme.ms(delay)
        dropIn.restart()
    }
    function pop(delay) {
        if (Theme.motion === "off") return
        popPause.duration = Theme.ms(delay)
        popUp.restart()
    }
    onLitChanged: if (lit && filled && Theme.motion !== "off") { popPause.duration = 0; popUp.restart(); flash.restart() }

    Rectangle {
        id: bed
        anchors.fill: parent
        radius: Math.max(3, cell.width * 0.09)
        color: Theme.mix(cell.well, Theme.accent, cell.glow * 0.55)
    }
    Rectangle {
        id: spark
        anchors.fill: parent
        radius: bed.radius
        color: Theme.accent
        opacity: 0
    }
    Item {
        id: art
        width: parent.width
        height: parent.height
        scale: cell.hovered ? 1.14 : 1
        Behavior on scale { NumberAnimation { duration: Theme.ms(130); easing.type: Easing.OutCubic } }
        Image {
            id: img
            anchors.fill: parent
            anchors.margins: Math.round(cell.width * 0.13)
            source: cell.filled ? cell.mod.icon : ""
            asynchronous: true
            mipmap: true
            fillMode: Image.PreserveAspectFit
            opacity: status === Image.Ready ? (cell.lit ? 1 : 0.13) : 0
            Behavior on opacity { NumberAnimation { duration: Theme.ms(180) } }
        }
        T {
            anchors.centerIn: parent
            visible: cell.filled && !cell.mod.icon || cell.extra !== ""
            text: cell.extra !== "" ? cell.extra : (cell.filled ? cell.mod.letter : "")
            font.pixelSize: Math.max(9, cell.width * (cell.extra !== "" ? 0.27 : 0.38))
            font.weight: 700
            color: Theme.ink
            opacity: cell.lit ? 0.5 : 0.13
            Behavior on opacity { NumberAnimation { duration: Theme.ms(180) } }
        }
    }
    SequentialAnimation {
        id: dropIn
        PauseAnimation { id: dropPause }
        ParallelAnimation {
            NumberAnimation { target: art; property: "opacity"; from: 0; to: 1; duration: Theme.ms(160) }
            NumberAnimation { target: art; property: "y"; from: -Theme.move(cell.height * 0.45); to: 0; duration: Theme.ms(300); easing.type: Easing.OutBack; easing.overshoot: 1.1 }
        }
    }
    SequentialAnimation {
        id: popUp
        PauseAnimation { id: popPause }
        NumberAnimation { target: art; property: "y"; to: -Theme.move(cell.height * 0.13); duration: Theme.ms(110); easing.type: Easing.OutQuad }
        NumberAnimation { target: art; property: "y"; to: 0; duration: Theme.ms(230); easing.type: Easing.OutBounce }
    }
    NumberAnimation { id: flash; target: spark; property: "opacity"; from: 0.5; to: 0; duration: Theme.ms(420); easing.type: Easing.OutQuad }
}
