import QtQuick
import "."

// 共有を読み込む → 確認 → 導入 → 完了。マス目の壁がずっと主役
Item {
    id: page
    readonly property string phase: B.phase
    readonly property bool open: phase !== "empty" && phase !== "reading"
    property bool dragging: false
    property point pointer: Qt.point(-999, -999)
    signal readLogs()

    // ---------------------------------------------------- 受け取り口
    Item {
        id: gate
        anchors.fill: parent
        opacity: page.open ? 0 : 1
        visible: opacity > 0
        Behavior on opacity { SequentialAnimation { PauseAnimation { duration: page.open ? 0 : Theme.ms(80) } NumberAnimation { duration: Theme.ms(page.open ? 80 : 180) } } }

        T { id: title; role: "title"; text: Ui.t("add_title") }
        T { id: lead; anchors.top: title.bottom; anchors.topMargin: 6; width: Math.min(parent.width, 760); wrapMode: Text.Wrap; color: Theme.sub; text: Ui.t("add_lead") }

        Wall {
            id: slots
            anchors.top: lead.bottom
            anchors.topMargin: 22
            anchors.bottom: found.visible ? found.top : parent.bottom
            anchors.bottomMargin: found.visible ? 26 : 0
            width: parent.width
            maxCell: 58
            gap: 7
            sweeping: page.phase === "reading"
            reach: page.phase === "reading" ? 0 : page.dragging ? 230 : (over.containsMouse ? 120 : 0)
            pointer: page.dragging ? slots.mapFromItem(null, page.pointer.x, page.pointer.y) : Qt.point(over.mouseX, over.mouseY)
            notch: {
                let c = Math.ceil(440 / pitch), r = Math.ceil(166 / pitch)
                if ((cols - c) % 2) c += 1
                if ((rows - r) % 2) r = r + 1 <= rows ? r + 1 : r - 1
                return Qt.rect((cols - c) / 2, Math.max(0, (rows - r) / 2), c, r)
            }
            MouseArea { id: over; anchors.fill: parent; hoverEnabled: true; acceptedButtons: Qt.NoButton }
            Item {
                x: slots.notch.x * slots.pitch
                y: slots.notch.y * slots.pitch
                width: slots.notch.width * slots.pitch - slots.gap
                height: slots.notch.height * slots.pitch - slots.gap
                Rectangle {
                    anchors.fill: parent
                    radius: 10
                    color: "transparent"
                    border.width: 2
                    border.color: Theme.accent
                    opacity: page.dragging ? 1 : 0
                    scale: page.dragging ? 1 : 1.02
                    Behavior on opacity { NumberAnimation { duration: Theme.ms(140) } }
                    Behavior on scale { NumberAnimation { duration: Theme.ms(180); easing.type: Easing.OutCubic } }
                }
                Column {
                    anchors.centerIn: parent
                    spacing: 18
                    T {
                        anchors.horizontalCenter: parent.horizontalCenter
                        role: "head"
                        text: page.phase === "reading" ? Ui.t("reading") : page.dragging ? Ui.t("drop_now") : Ui.t("drop_here")
                    }
                    Row {
                        anchors.horizontalCenter: parent.horizontalCenter
                        spacing: 8
                        opacity: page.phase === "reading" || page.dragging ? 0 : 1
                        enabled: opacity === 1
                        Behavior on opacity { NumberAnimation { duration: Theme.ms(120) } }
                        Btn { kind: "primary"; icon: "zip"; text: Ui.t("choose_zip"); onClicked: B.pickZip() }
                        Btn { icon: "folder"; text: Ui.t("choose_folder"); onClicked: B.pickFolder() }
                    }
                }
            }
        }

        Column {
            id: found
            visible: B.shares.length > 0
            anchors.bottom: parent.bottom
            width: parent.width
            T { height: 32; role: "strong"; text: Ui.t("found_shares") }
            Repeater {
                model: B.shares
                Item {
                    id: share
                    required property var modelData
                    width: found.width
                    height: 50
                    Rectangle {
                        anchors.fill: parent
                        anchors.leftMargin: -10
                        anchors.rightMargin: -10
                        radius: 8
                        color: shareArea.containsMouse || share.activeFocus ? Theme.well : Qt.rgba(Theme.well.r, Theme.well.g, Theme.well.b, 0)
                        Behavior on color { ColorAnimation { duration: Theme.ms(120) } }
                    }
                    activeFocusOnTab: true
                    Accessible.role: Accessible.Button
                    Accessible.name: modelData.name
                    Keys.onReturnPressed: B.load(modelData.path)
                    Icon { anchors.verticalCenter: parent.verticalCenter; name: "zip"; size: 21; color: Theme.sub }
                    T { x: 34; y: 7; width: parent.width - 170; elide: Text.ElideMiddle; role: "strong"; font.pixelSize: 13; text: share.modelData.name }
                    T { x: 34; y: 26; width: parent.width - 170; elide: Text.ElideRight; role: "small"; text: share.modelData.info }
                    MouseArea { id: shareArea; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: B.load(share.modelData.path) }
                    T { anchors.right: parent.right; height: parent.height; role: "strong"; font.pixelSize: 13; text: Ui.t("load"); color: shareArea.containsMouse ? Theme.ink : Theme.sub }
                }
            }
        }
    }

    // ---------------------------------------------------- 確認〜完了
    Item {
        id: stage
        anchors.fill: parent
        opacity: page.open ? 1 : 0
        visible: opacity > 0
        Behavior on opacity { SequentialAnimation { PauseAnimation { duration: page.open ? Theme.ms(80) : 0 } NumberAnimation { duration: Theme.ms(page.open ? 200 : 80) } } }

        Item {
            id: left
            anchors.left: parent.left
            anchors.right: divider.left
            anchors.rightMargin: 36
            height: parent.height
            T { id: name; width: parent.width; role: "title"; wrapMode: Text.Wrap; maximumLineCount: 2; elide: Text.ElideRight; lineHeight: 1.15; text: B.draft.name || "" }
            T { id: facts; anchors.top: name.bottom; anchors.topMargin: 8; width: parent.width; wrapMode: Text.Wrap; color: Theme.sub; text: (B.draft.facts || []).concat(B.draft.extra || []).join(" · ") }
            T { id: notes; anchors.top: facts.bottom; anchors.topMargin: 6; visible: text !== ""; width: parent.width; wrapMode: Text.Wrap; maximumLineCount: 3; elide: Text.ElideRight; font.pixelSize: 13; color: Theme.sub; text: B.draft.notes || "" }
            Rectangle {
                id: field
                anchors.top: notes.visible ? notes.bottom : facts.bottom
                anchors.topMargin: 22
                anchors.bottom: parent.bottom
                width: parent.width
                radius: 12
                color: Theme.field(B.draft.tint)
                Wall {
                    id: wall
                    anchors.fill: parent
                    anchors.margins: 22
                    anchors.bottomMargin: 54
                    mods: B.draft.mods || []
                    maxCell: 76
                    well: Theme.fieldWell(B.draft.tint)
                    tips: true
                    tracking: page.phase === "working" || page.phase === "failed"
                }
                T { x: 22; anchors.bottom: parent.bottom; anchors.bottomMargin: 17; role: "strong"; font.pixelSize: 13; text: {
                    const n = B.draft.count || 0
                    if (page.phase !== "working") return Ui.t("mod_count", { n: n })
                    return Ui.t("mod_progress", { done: Math.min(n, page.placed), n: n })
                } }
            }
        }

        Rectangle { id: divider; anchors.right: panel.left; anchors.rightMargin: 36; width: 1; height: parent.height; color: Theme.line }

        Item {
            id: panel
            anchors.right: parent.right
            width: 304
            height: parent.height

            component Pane: Item {
                property string when
                readonly property bool on: page.phase === when
                anchors.fill: parent
                id: pane
                opacity: on ? 1 : 0
                visible: opacity > 0
                enabled: on
                Behavior on opacity { SequentialAnimation { PauseAnimation { duration: pane.on ? Theme.ms(70) : 0 } NumberAnimation { duration: Theme.ms(pane.on ? 180 : 70) } } }
            }

            // 確認
            Pane {
                when: "ready"
                Column {
                    width: parent.width
                    spacing: 0
                    PathBlock { width: parent.width; label: Ui.t("launcher_folder"); path: B.draft.launcher || Ui.t("not_found"); bad: !B.draft.launcher; onChange: B.pickLauncher() }
                    Item { width: 1; height: 18 }
                    PathBlock { width: parent.width; label: Ui.t("game_folder"); path: B.draft.game || "—"; hint: Ui.t("game_folder_hint"); onChange: B.pickGame() }
                    Item { width: 1; height: 26 }
                    Item {
                        width: parent.width; height: 30
                        T { height: 26; role: "strong"; font.pixelSize: 13; text: Ui.t("memory") }
                        T { anchors.right: parent.right; height: 26; role: "strong"; font.pixelSize: 13; text: memory.value + " GB" }
                    }
                    Slide { id: memory; width: parent.width; from: 2; to: B.info.memoryMax; value: 4; label: Ui.t("memory"); onMoved: (v) => value = v }
                    T { width: parent.width; topPadding: 6; role: "small"; wrapMode: Text.Wrap; text: Ui.t("memory_hint", { n: B.info.ram }) }
                    Item { width: 1; height: 24 }
                    Item {
                        visible: !!B.draft.server
                        width: parent.width; height: 46
                        T { role: "strong"; font.pixelSize: 13; text: Ui.t("add_server") }
                        T { y: 22; width: parent.width - 60; elide: Text.ElideRight; role: "small"; text: B.draft.server || "" }
                        Toggle { id: server; anchors.right: parent.right; y: 6; label: Ui.t("add_server"); onToggled: (on) => checked = on }
                    }
                }
                Column {
                    anchors.bottom: parent.bottom
                    width: parent.width
                    spacing: 8
                    Btn { width: parent.width; big: true; kind: "primary"; text: B.draft.update ? Ui.t("do_update") : Ui.t("do_install"); enabled: !!B.draft.canStart; onClicked: B.start(memory.value, server.checked) }
                    Btn { width: parent.width; kind: "quiet"; text: Ui.t("choose_other"); onClicked: B.discard() }
                }
            }

            // 導入中
            Pane {
                when: "working"
                Row {
                    id: percent
                    property real shown: B.progress
                    Behavior on shown { NumberAnimation { duration: Theme.ms(260); easing.type: Easing.OutCubic } }
                    spacing: 4
                    T { id: digits; text: Math.floor(percent.shown * 100); font.pixelSize: 76; font.weight: Theme.heavy; font.features: ({ "tnum": 1 }) }
                    T { text: "%"; font.pixelSize: 26; font.weight: 700; color: Theme.sub; anchors.baseline: digits.baseline }
                }
                T { id: now; anchors.top: percent.bottom; anchors.topMargin: 4; width: parent.width; height: 56; verticalAlignment: Text.AlignTop; wrapMode: Text.WrapAnywhere; maximumLineCount: 3; elide: Text.ElideRight; role: "small"; text: B.progressText }
                Column {
                    anchors.top: now.bottom
                    anchors.topMargin: 22
                    width: parent.width
                    Repeater {
                        model: ["stage_loader", "stage_mods", "stage_config", "stage_launcher"]
                        Item {
                            id: step
                            required property string modelData
                            required property int index
                            readonly property bool done: B.stage > index || B.progress >= 1
                            readonly property bool active: B.stage === index && !done
                            width: parent.width
                            height: 44
                            Rectangle {
                                id: mark
                                anchors.verticalCenter: parent.verticalCenter
                                width: 22; height: 22; radius: 5
                                color: step.done ? Theme.accent : Theme.well
                                Behavior on color { ColorAnimation { duration: Theme.ms(160) } }
                                Icon { anchors.centerIn: parent; name: "check"; size: 14; weight: 2.4; color: Theme.accentInk; scale: step.done ? 1 : 0; Behavior on scale { NumberAnimation { duration: Theme.ms(200); easing.type: Easing.OutBack } } }
                                Rectangle {
                                    anchors.centerIn: parent
                                    width: 8; height: 8; radius: 2
                                    visible: step.active
                                    color: Theme.ink
                                    RotationAnimation on rotation { running: step.active && page.visible; from: 0; to: 90; duration: 700; loops: Animation.Infinite; easing.type: Easing.InOutCubic }
                                }
                            }
                            T { x: 36; height: parent.height; width: parent.width - 36; elide: Text.ElideRight; role: step.active ? "strong" : "body"; font.pixelSize: 14; color: step.active || step.done ? Theme.ink : Theme.faint; text: Ui.t(step.modelData) }
                        }
                    }
                }
                T { anchors.bottom: cancel.top; anchors.bottomMargin: 14; width: parent.width; wrapMode: Text.Wrap; role: "small"; text: Ui.t("keep_open") }
                Btn { id: cancel; anchors.bottom: parent.bottom; width: parent.width; text: Ui.t("stop"); onClicked: B.stop() }
            }

            // 完了
            Pane {
                when: "done"
                Column {
                    width: parent.width
                    spacing: 14
                    Rectangle {
                        width: 52; height: 52; radius: 10
                        color: Theme.accent
                        Icon { id: tick; anchors.centerIn: parent; name: "check"; size: 30; weight: 2.6; color: Theme.accentInk }
                    }
                    T { width: parent.width; role: "title"; font.pixelSize: 24; wrapMode: Text.Wrap; lineHeight: 1.2; text: Ui.t("installed_title") }
                    Repeater {
                        model: B.result.facts || []
                        T { required property string modelData; width: panel.width; wrapMode: Text.Wrap; font.pixelSize: 13; color: Theme.sub; text: modelData }
                    }
                }
                Column {
                    anchors.bottom: parent.bottom
                    width: parent.width
                    spacing: 8
                    Btn { width: parent.width; big: true; kind: "primary"; icon: "play"; text: Ui.t("play"); onClicked: B.play(B.result.id) }
                    Btn { width: parent.width; icon: "folder"; text: Ui.t("open_game_folder"); onClicked: B.open("result") }
                    Btn { width: parent.width; kind: "quiet"; text: Ui.t("load_another"); onClicked: B.discard() }
                }
            }

            // 失敗
            Pane {
                when: "failed"
                Column {
                    width: parent.width
                    spacing: 14
                    Icon { name: "warn"; size: 40; color: Theme.danger }
                    T { width: parent.width; role: "title"; font.pixelSize: 24; wrapMode: Text.Wrap; lineHeight: 1.2; text: B.result.title || "" }
                    Scroller {
                        width: parent.width
                        height: Math.min(contentHeight, panel.height - 330)
                        T { width: parent.width; wrapMode: Text.Wrap; font.pixelSize: 13; color: Theme.sub; text: B.result.text || "" }
                    }
                }
                Column {
                    anchors.bottom: parent.bottom
                    width: parent.width
                    spacing: 8
                    Btn { width: parent.width; big: true; kind: "primary"; text: Ui.t("retry"); onClicked: B.start(memory.value, server.checked) }
                    Btn { width: parent.width; icon: "log"; text: Ui.t("see_logs"); onClicked: { B.setLog("kind", "app"); B.goTo("logs") } }
                    Btn { width: parent.width; kind: "quiet"; text: Ui.t("back"); onClicked: B.back() }
                }
            }
        }
    }

    property int placed: 0
    property string last: "empty"
    Connections {
        target: B
        function onDraftChanged() {
            if (page.phase !== "ready") { memory.value = B.draft.memory || 4; server.checked = !!B.draft.addServer }
        }
        function onPhaseChanged() {
            const before = page.last
            page.last = B.phase
            if (B.phase === "ready") { if (before === "reading") wall.enter() }
            else if (B.phase === "working") { page.placed = 0; wall.done = {} }
            else if (B.phase === "done") Qt.callLater(wall.celebrate)
        }
        function onModDone(file) { wall.done[file] = true; wall.doneChanged(); page.placed += 1 }
    }
}
