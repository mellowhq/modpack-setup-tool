import QtQuick
import "."

// ライブラリを一覧にしたときの1行
Item {
    id: row
    property string packId
    readonly property var p: B.packs[packId] || ({ name: "", mods: [], tint: [], count: -1, missing: false })
    signal opened()
    readonly property alias cover: cover
    height: 82
    activeFocusOnTab: true
    Accessible.role: Accessible.Button
    Accessible.name: p.name
    Keys.onReturnPressed: opened()
    Rectangle {
        anchors.fill: parent
        anchors.leftMargin: -10
        anchors.rightMargin: -10
        radius: 9
        color: area.containsMouse || row.activeFocus ? Theme.well : Qt.rgba(Theme.well.r, Theme.well.g, Theme.well.b, 0)
        Behavior on color { ColorAnimation { duration: Theme.ms(120) } }
    }
    MouseArea { id: area; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: row.opened(); onEntered: wall.wave(0) }
    Rectangle {
        id: cover
        anchors.verticalCenter: parent.verticalCenter
        width: 116; height: 62; radius: 7
        color: Theme.field(row.p.tint)
        Wall { id: wall; anchors.fill: parent; anchors.margins: 7; gap: 4; mods: row.p.mods; minCell: 22; maxCell: 24; well: Theme.fieldWell(row.p.tint) }
    }
    Column {
        anchors.left: cover.right
        anchors.leftMargin: 18
        anchors.right: buttons.left
        anchors.rightMargin: 16
        anchors.verticalCenter: parent.verticalCenter
        spacing: 5
        T { width: parent.width; elide: Text.ElideRight; role: "strong"; font.pixelSize: 15; text: row.p.name }
        T { width: parent.width; elide: Text.ElideRight; role: "small"; text: row.p.missing ? Ui.t("missing_short") : row.p.mc + " · " + row.p.loader + " · " + row.p.when; color: row.p.missing ? Theme.danger : Theme.sub }
    }
    Row {
        id: buttons
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        spacing: 6
        Btn { icon: "play"; text: Ui.t("play"); kind: "primary"; enabled: !row.p.missing; onClicked: B.play(row.packId) }
        PackMenu { packId: row.packId }
    }
}
