import QtQuick
import "."

// 起動構成の中身。MOD の一覧と、メモリやフォルダ
Item {
    id: page
    readonly property var p: B.detail
    readonly property var all: p.all || []
    readonly property var shown: {
        const q = search.text.trim().toLowerCase()
        return q ? all.filter(m => (m.name + " " + m.file + " " + m.text).toLowerCase().indexOf(q) >= 0) : all
    }
    readonly property alias head: head
    property bool ready: true     // 開くときの動きが終わったら true
    signal closed()
    function reset() { search.text = ""; list.contentY = 0; memory.value = Qt.binding(() => page.p.memory || 4) }
    function find() { search.focusIn() }

    Rectangle {
        id: head
        width: parent.width
        height: 212
        radius: 12
        color: Theme.field(page.p.tint)
        Btn { x: 16; y: 16; icon: "back"; text: Ui.t("nav_library"); kind: "quiet"; fore: Theme.ink; veil: Theme.fieldWell(page.p.tint); onClicked: page.closed() }
        Column {
            x: 28
            y: 66
            width: parent.width * 0.52 - 28
            spacing: 6
            T { width: parent.width; role: "title"; elide: Text.ElideRight; text: page.p.name || "" }
            T { width: parent.width; elide: Text.ElideRight; font.pixelSize: 13; color: page.p.missing ? Theme.danger : Theme.fieldSub; text: page.p.missing ? Ui.t("missing_long") : (page.p.mc || "") + " · " + (page.p.loader || "") }
        }
        Row {
            x: 28
            anchors.bottom: parent.bottom
            anchors.bottomMargin: 22
            spacing: 14
            Btn { big: true; kind: "primary"; icon: "play"; text: Ui.t("play"); implicitWidth: 168; enabled: !page.p.missing; onClicked: B.play(page.p.id) }
            T { anchors.verticalCenter: parent.verticalCenter; role: "small"; color: Theme.fieldSub; text: page.p.when || "" }
        }
        Wall {
            id: wall
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.bottom: parent.bottom
            anchors.margins: 22
            width: parent.width * 0.44 - 22
            mods: page.p.mods || []
            maxCell: 56
            minCell: 38
            well: Theme.fieldWell(page.p.tint)
            tips: true
        }
    }

    Item {
        id: body
        anchors.top: head.bottom
        anchors.topMargin: 28
        anchors.bottom: parent.bottom
        width: parent.width
        opacity: page.ready ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: Theme.ms(180) } }

        Item {
            id: left
            anchors.left: parent.left
            anchors.right: side.left
            anchors.rightMargin: 44
            height: parent.height
            T { id: modsTitle; role: "head"; text: Ui.t("mods"); height: 38 }
            T { anchors.left: modsTitle.right; anchors.leftMargin: 10; height: 38; color: Theme.faint; text: page.all.length || "" }
            Field { id: search; anchors.right: parent.right; width: Math.min(240, parent.width * 0.5); placeholder: Ui.t("search_mods") }
            ListView {
                id: list
                anchors.fill: parent
                anchors.topMargin: 52
                clip: true
                boundsBehavior: Flickable.StopAtBounds
                model: page.shown
                cacheBuffer: 400
                delegate: Item {
                    id: line
                    required property var modelData
                    width: ListView.view.width
                    height: 56
                    Cell { id: slot; width: 42; height: 42; anchors.verticalCenter: parent.verticalCenter; mod: line.modelData }
                    T {
                        id: name
                        x: 56; y: 9
                        width: Math.min(implicitWidth, parent.width - 56 - ver.width - 20)
                        elide: Text.ElideRight
                        role: "strong"
                        font.pixelSize: 13
                        text: line.modelData.name
                    }
                    T { x: 56; y: 29; width: parent.width - 66; elide: Text.ElideRight; role: "small"; text: line.modelData.text || line.modelData.file }
                    T { id: ver; anchors.right: parent.right; anchors.rightMargin: 6; y: 10; width: Math.min(implicitWidth, 150); elide: Text.ElideRight; role: "small"; color: Theme.faint; text: line.modelData.version }
                }
            }
            Bar { view: list; anchors.right: parent.right; anchors.rightMargin: -16; y: 52; height: list.height }
            T { visible: page.all.length > 0 && page.shown.length === 0; y: 64; color: Theme.sub; text: Ui.t("search_none") }
            T { visible: page.p.count === 0; y: 64; width: parent.width; wrapMode: Text.Wrap; color: Theme.sub; text: Ui.t("mods_none") }
        }

        Scroller {
            id: side
            anchors.right: parent.right
            width: 268
            height: parent.height
            Column {
                width: parent.width
                spacing: 0
                Item {
                    width: parent.width
                    height: 38
                    T { height: 38; role: "strong"; text: Ui.t("memory") }
                    T { anchors.right: parent.right; height: 38; role: "strong"; text: memory.value + " GB" }
                }
                Slide {
                    id: memory
                    width: parent.width
                    enabled: !page.p.missing
                    from: 2
                    to: B.info.memoryMax
                    value: page.p.memory || 4
                    label: Ui.t("memory")
                    onMoved: (v) => value = v
                    onReleased: (v) => { if (v !== page.p.memory) B.setPackMemory(page.p.id, v) }
                }
                Item { width: 1; height: 26 }
                T { height: 38; role: "strong"; text: Ui.t("folders") }
                Repeater {
                    model: [["game", "game_folder"], ["mods", "mods_folder"], ["saves", "saves_folder"], ["shots", "shots_folder"]]
                    LinkRow { required property var modelData; width: parent.width; icon: "folder"; text: Ui.t(modelData[1]); onClicked: B.openFolderOf(page.p.id, modelData[0]) }
                }
                T { width: parent.width; topPadding: 6; role: "tiny"; color: Theme.faint; wrapMode: Text.WrapAnywhere; text: page.p.folder || "" }
                Item { width: 1; height: 22 }
                LinkRow { width: parent.width; icon: "log"; text: Ui.t("see_logs"); onClicked: { B.setLog("pack", page.p.id); B.goTo("logs") } }
                LinkRow { width: parent.width; icon: "trash"; danger: true; text: Ui.t("remove_title"); onClicked: B.removePack(page.p.id) }
            }
        }
    }
}
