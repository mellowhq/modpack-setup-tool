import QtQuick
import QtQuick.Window
import "."

Window {
    id: root
    width: 1140
    height: 760
    minimumWidth: 960
    minimumHeight: 640
    title: "Modpack Setup Tool"
    color: Theme.ground
    visible: false
    property bool startMaximized: false

    property string page: B.order.length ? "library" : "add"
    property bool detail: false            // 起動構成の中身を開いているか
    readonly property bool canAnimate: Theme.motion === "full"

    function go(name) {
        Ui.hideTip()
        if (name === "library" && page === "library" && detail) { closeDetail(); return }
        if (name === "logs") B.loadLog()
        if (name === "settings") B.measure()
        if (name === "add") B.findShares()
        if (page !== name) { detail = false; page = name }
    }
    function openDetail(id, cover) {
        B.openPack(id)
        pack.reset()
        const from = cover.mapToItem(stage, 0, 0)
        morph.fromRect = Qt.rect(from.x, from.y, cover.width, cover.height)
        morph.color = cover.color
        detail = true
        if (canAnimate) { pack.ready = false; morph.open() } else pack.ready = true
    }
    function closeDetail() {
        if (!detail) return
        detail = false
        if (canAnimate && morph.fromRect.width > 0) morph.shut()
    }

    onClosing: (e) => { e.accepted = B.mayClose() }
    onColorChanged: paint.restart()
    onVisibleChanged: if (visible) paint.restart()
    Timer { id: paint; interval: 230; onTriggered: B.paintTitleBar(String(Theme.rail)) }

    Connections {
        target: B
        function onGoTo(name) { if (name === "library" && root.detail) root.closeDetail(); else root.go(name) }
    }

    Rail { id: rail; height: parent.height; page: root.page; onGo: (name) => root.go(name) }

    Item {
        id: stage
        anchors.left: rail.right
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.bottom: parent.bottom
        anchors.leftMargin: 40
        anchors.rightMargin: 40
        anchors.topMargin: 32
        anchors.bottomMargin: 30

        component Host: Item {
            id: host
            property bool on: false
            anchors.fill: parent
            opacity: on ? 1 : 0
            visible: opacity > 0
            enabled: on
            transform: Translate { y: host.on ? 0 : Theme.move(10); Behavior on y { NumberAnimation { duration: Theme.ms(240); easing.type: Easing.OutCubic } } }
            // 前の画面が消えてから次を出す（2つが重なって見えないように）
            Behavior on opacity { SequentialAnimation { PauseAnimation { duration: host.on ? Theme.ms(60) : 0 } NumberAnimation { duration: Theme.ms(host.on ? 180 : 60) } } }
        }

        Host { on: root.page === "library" && !root.detail; LibraryPage { id: library; anchors.fill: parent; onOpened: (id, cover) => root.openDetail(id, cover) } }

        // 開いたタイルが、そのまま上の帯に広がる
        Rectangle {
            id: morph
            property rect fromRect: Qt.rect(0, 0, 0, 0)
            property real k: 0
            visible: false
            z: 2
            radius: 12
            x: fromRect.x * (1 - k)
            y: fromRect.y * (1 - k)
            width: fromRect.width + (stage.width - fromRect.width) * k
            height: fromRect.height + (212 - fromRect.height) * k
            function open() { visible = true; grow.from = 0; grow.to = 1; grow.opening = true; grow.restart() }
            function shut() { visible = true; grow.from = 1; grow.to = 0; grow.opening = false; grow.restart() }
            NumberAnimation {
                id: grow
                property bool opening: true
                target: morph; property: "k"
                duration: Theme.ms(opening ? 300 : 220)
                easing.type: Easing.OutCubic
                onFinished: { if (opening) pack.ready = true; fade.restart() }
            }
            NumberAnimation { id: fade; target: morph; property: "opacity"; from: 1; to: 0; duration: Theme.ms(130); onFinished: { morph.visible = false; morph.opacity = 1 } }
        }
        Item {
            anchors.fill: parent
            opacity: root.page === "library" && root.detail && pack.ready ? 1 : 0
            visible: opacity > 0
            enabled: root.detail
            Behavior on opacity { enabled: !root.detail || !root.canAnimate; NumberAnimation { duration: Theme.ms(80) } }
            PackPage { id: pack; anchors.fill: parent; onClosed: root.closeDetail() }
        }

        Host { on: root.page === "add"; AddPage { id: add; anchors.fill: parent; dragging: drop.containsDrag && !B.working; pointer: Qt.point(drop.drag.x, drop.drag.y) } }
        Host { on: root.page === "logs"; LogsPage { id: logs; anchors.fill: parent } }
        Host { on: root.page === "settings"; SettingsPage { anchors.fill: parent } }
    }

    // どの画面でも、ファイルを引っぱってくれば受け取る
    DropArea {
        id: drop
        anchors.fill: parent
        keys: ["text/uri-list"]
        onEntered: (d) => { d.accepted = d.hasUrls && !B.working && !layers.blocking; if (d.accepted && root.page !== "add") root.go("add") }
        onDropped: (d) => { if (d.hasUrls && d.urls.length) { d.accept(); B.load(String(d.urls[0])) } }
    }

    Rectangle {
        anchors.fill: stage
        anchors.margins: -16
        radius: 14
        color: "transparent"
        border.width: 2
        border.color: Theme.accent
        opacity: drop.containsDrag && !B.working && add.open ? 1 : 0
        visible: opacity > 0
        Behavior on opacity { NumberAnimation { duration: Theme.ms(130) } }
    }

    Layers { id: layers }

    Shortcut { sequences: ["Escape"]; onActivated: { if (!layers.dismiss() && root.detail) root.closeDetail() } }
    Shortcut { sequences: ["Ctrl+1"]; enabled: !layers.blocking; onActivated: root.go("library") }
    Shortcut { sequences: ["Ctrl+2"]; enabled: !layers.blocking; onActivated: root.go("add") }
    Shortcut { sequences: ["Ctrl+3"]; enabled: !layers.blocking; onActivated: root.go("logs") }
    Shortcut { sequences: ["Ctrl+4", "Ctrl+,"]; enabled: !layers.blocking; onActivated: root.go("settings") }
    Shortcut { sequences: ["Ctrl+O"]; enabled: !layers.blocking; onActivated: { root.go("add"); B.pickZip() } }
    Shortcut { sequences: ["Ctrl+F"]; enabled: !layers.blocking; onActivated: { if (root.page === "logs") logs.find(); else if (root.detail) pack.find() } }
}
