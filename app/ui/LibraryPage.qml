import QtQuick
import "."

// 導入済みの一覧。いちばん上（最近遊んだもの）だけ大きく出す
Item {
    id: page
    readonly property var order: B.order
    readonly property var first: order.length ? (B.packs[order[0]] || null) : null
    readonly property bool list: B.cfg.library_view === "list"
    readonly property var rest: list ? order : order.slice(1)
    signal opened(string id, var cover)

    T { id: title; role: "title"; text: Ui.t("nav_library") }
    Row {
        anchors.right: parent.right
        anchors.verticalCenter: title.verticalCenter
        spacing: 8
        visible: page.order.length > 1
        Select {
            kind: "quiet"
            current: B.cfg.library_sort
            options: [{ key: "recent", label: Ui.t("sort_recent") }, { key: "name", label: Ui.t("sort_name") }, { key: "installed", label: Ui.t("sort_installed") }]
            onPicked: (k) => B.set("library_sort", k)
        }
        Btn { kind: "quiet"; icon: "grid"; hint: Ui.t("view_grid"); selected: !page.list; onClicked: B.set("library_view", "grid") }
        Btn { kind: "quiet"; icon: "rows"; hint: Ui.t("view_list"); selected: page.list; onClicked: B.set("library_view", "list") }
    }

    // まだ何も無いとき
    Column {
        visible: page.order.length === 0
        anchors.top: title.bottom
        anchors.topMargin: 14
        width: 460
        spacing: 22
        T { width: parent.width; wrapMode: Text.Wrap; color: Theme.sub; text: Ui.t("library_empty") }
        Btn { kind: "primary"; big: true; icon: "add"; text: Ui.t("add_title"); onClicked: B.goTo("add") }
    }

    Scroller {
        id: scroll
        visible: page.order.length > 0
        anchors.fill: parent
        anchors.topMargin: 58
        contentHeight: (hero.visible ? hero.height + 34 : 0) + (page.list ? rows.implicitHeight : grid.height) + 30

        Rectangle {
            id: hero
            visible: !page.list && page.first !== null
            width: parent.width
            height: 252
            radius: 12
            color: Theme.field(page.first ? page.first.tint : [])
            activeFocusOnTab: true
            property bool ring: false
            onActiveFocusChanged: ring = activeFocus && !heroArea.pressed
            Keys.onReturnPressed: page.opened(page.order[0], hero)
            Accessible.role: Accessible.Button
            Accessible.name: page.first ? page.first.name : ""
            Rectangle { visible: hero.ring; anchors.fill: parent; anchors.margins: -4; radius: 15; color: "transparent"; border.width: 2; border.color: Theme.ink }
            MouseArea {
                id: heroArea
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: page.opened(page.order[0], hero)
                onEntered: heroWall.wave(0)
            }
            Column {
                id: words
                x: 28; y: 26
                width: parent.width * 0.46 - 28
                spacing: 8
                T { width: parent.width; role: "small"; font.pixelSize: 13; color: Theme.fieldSub; elide: Text.ElideRight; text: page.first ? page.first.when : "" }
                T {
                    width: parent.width
                    role: "title"
                    font.pixelSize: 30
                    wrapMode: Text.Wrap
                    lineHeight: 1.12
                    maximumLineCount: 2
                    elide: Text.ElideRight
                    text: page.first ? page.first.name : ""
                }
                T {
                    width: parent.width
                    elide: Text.ElideRight
                    color: page.first && page.first.missing ? Theme.danger : Theme.fieldSub
                    font.pixelSize: 13
                    text: !page.first ? "" : page.first.missing ? Ui.t("missing_long") : page.first.mc + " · " + page.first.loader
                }
            }
            Row {
                x: 28
                anchors.bottom: parent.bottom
                anchors.bottomMargin: 26
                spacing: 8
                Btn { big: true; kind: "primary"; icon: "play"; text: Ui.t("play"); implicitWidth: 168; enabled: page.first !== null && !page.first.missing; onClicked: B.play(page.order[0]) }
                PackMenu { packId: page.order.length ? page.order[0] : ""; big: true; implicitWidth: 50; fore: Theme.ink; veil: Theme.fieldWell(page.first ? page.first.tint : []) }
            }
            Wall {
                id: heroWall
                anchors.right: parent.right
                anchors.top: parent.top
                anchors.bottom: parent.bottom
                anchors.margins: 24
                width: parent.width * 0.5 - 24
                mods: page.first ? page.first.mods : []
                maxCell: 62
                minCell: 40
                well: Theme.fieldWell(page.first ? page.first.tint : [])
                tips: true
            }
        }

        Item {
            id: grid
            visible: !page.list
            y: hero.visible ? hero.height + 34 : 0
            width: parent.width
            readonly property int cols: Math.max(2, Math.min(4, Math.floor((width + 24) / 290)))
            readonly property real cellW: (width - 24 * (cols - 1)) / cols
            readonly property real cellH: Math.round(28 + 3 * (cellW - 22) / 5 - 6) + 78 + 22
            height: page.list ? 0 : Math.ceil(page.rest.length / cols) * cellH
            Repeater {
                model: page.list ? [] : page.rest
                PackTile {
                    id: tile
                    required property var modelData
                    required property int index
                    packId: modelData
                    width: grid.cellW
                    x: index % grid.cols * (grid.cellW + 24)
                    y: Math.floor(index / grid.cols) * grid.cellH
                    onOpened: page.opened(packId, tile.cover)
                }
            }
        }
        Column {
            id: rows
            visible: page.list
            width: parent.width
            Repeater {
                model: page.list ? page.rest : []
                PackRow {
                    id: line
                    required property var modelData
                    packId: modelData
                    width: rows.width
                    onOpened: page.opened(packId, line.cover)
                }
            }
        }
    }
}
