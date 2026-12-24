import QtQuick
import "."

// ライブラリの1マス。上は、その起動構成の MOD で作った絵
Item {
    id: tile
    property string packId
    readonly property var p: B.packs[packId] || ({ name: "", mods: [], tint: [], count: -1, missing: false })
    property bool ring: false
    signal opened()
    height: cover.height + 78
    activeFocusOnTab: true
    onActiveFocusChanged: ring = activeFocus && !area.pressed
    Accessible.role: Accessible.Button
    Accessible.name: p.name
    Keys.onReturnPressed: opened()
    readonly property alias cover: cover

    MouseArea {
        id: area
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        acceptedButtons: Qt.LeftButton | Qt.RightButton
        onEntered: wall.wave(Math.floor(mouseX / Math.max(1, wall.pitch)))
        onClicked: (m) => { if (m.button === Qt.RightButton) menu.clicked(); else tile.opened() }
    }
    Rectangle {
        id: cover
        width: parent.width
        height: Math.round(28 + 3 * (width - 28 + wall.gap) / 5 - wall.gap)
        radius: 10
        color: Theme.field(tile.p.tint)
        Rectangle { visible: tile.ring; anchors.fill: parent; anchors.margins: -4; radius: 13; color: "transparent"; border.width: 2; border.color: Theme.ink }
        Wall {
            id: wall
            anchors.fill: parent
            anchors.margins: 14
            mods: tile.p.mods
            snug: false
            maxCell: Math.floor((width + gap) / 5 - gap)
            minCell: maxCell - 2
            well: Theme.fieldWell(tile.p.tint)
        }
        Btn {
            id: play
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            anchors.margins: 12
            kind: "primary"
            icon: "play"
            text: Ui.t("play")
            enabled: !tile.p.missing
            opacity: area.containsMouse || hovered || tile.activeFocus || activeFocus ? (enabled ? 1 : 0.4) : 0
            onClicked: B.play(tile.packId)
        }
    }
    T { id: nameText; y: cover.height + 12; width: parent.width - 40; elide: Text.ElideRight; role: "strong"; font.pixelSize: 15; text: tile.p.name }
    T { y: cover.height + 35; width: parent.width - 40; elide: Text.ElideRight; role: "small"; text: tile.p.missing ? Ui.t("missing_short") : tile.p.mc + " · " + tile.p.loader; color: tile.p.missing ? Theme.danger : Theme.sub }
    T { y: cover.height + 54; width: parent.width - 40; elide: Text.ElideRight; role: "small"; text: tile.p.when; color: Theme.faint }
    PackMenu { id: menu; packId: tile.packId; anchors.right: parent.right; y: cover.height + 10 }
}
