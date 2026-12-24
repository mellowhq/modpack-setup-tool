import QtQuick
import "."

// 画面の上に重なるもの：メニュー、確認、起動の案内、お知らせ、吹き出し
Item {
    id: layers
    anchors.fill: parent
    readonly property bool blocking: menu.shown || dialog.shown || guide.shown
    function dismiss() {
        if (menu.shown) { menu.close(); return true }
        if (dialog.shown) { dialog.finish(""); return true }
        if (guide.shown) { guide.finish(); return true }
        return false
    }

    component Scrim: Rectangle {
        property bool on: false
        anchors.fill: parent
        color: Theme.dark ? "#000000" : "#14171a"
        opacity: on ? (Theme.dark ? 0.62 : 0.42) : 0
        visible: opacity > 0
        Behavior on opacity { NumberAnimation { duration: Theme.ms(170) } }
        MouseArea { anchors.fill: parent; hoverEnabled: true; onWheel: (w) => { w.accepted = true } }
    }
    component Sheet: Rectangle {
        property bool on: false
        anchors.centerIn: parent
        anchors.verticalCenterOffset: on ? -10 : -10 + Theme.move(14)
        radius: 14
        color: Theme.dark ? "#1f2327" : "#ffffff"
        opacity: on ? 1 : 0
        visible: opacity > 0
        Behavior on opacity { NumberAnimation { duration: Theme.ms(160) } }
        Behavior on anchors.verticalCenterOffset { NumberAnimation { duration: Theme.ms(240); easing.type: Easing.OutCubic } }
        MouseArea { anchors.fill: parent; hoverEnabled: true }
    }

    // ------------------------------------------------ 確認
    Scrim { on: dialog.shown }
    Sheet {
        id: dialog
        property var queue: []
        property var d: ({ id: "", title: "", text: "", actions: [] })
        property bool shown: false
        on: shown
        width: 460
        height: dialogBody.height + 52
        function finish(key) {
            const id = d.id
            shown = false
            B.answer(id, key)
            if (queue.length) { d = queue.shift(); shown = true }
        }
        Connections {
            target: B
            function onDialogAsked(d) {
                Ui.hideTip()
                if (dialog.shown) dialog.queue.push(d)
                else { dialog.d = d; dialog.shown = true; Qt.callLater(() => dialogButtons.focusLast()) }
            }
        }
        Column {
            id: dialogBody
            x: 28; y: 26
            width: parent.width - 56
            spacing: 12
            T { width: parent.width; role: "head"; wrapMode: Text.Wrap; text: dialog.d.title }
            Scroller {
                width: parent.width
                height: Math.min(contentHeight, layers.height - 260)
                T { width: parent.width; wrapMode: Text.Wrap; color: Theme.sub; text: dialog.d.text }
            }
            Item { width: 1; height: 8 }
            Row {
                id: dialogButtons
                anchors.right: parent.right
                spacing: 8
                function focusLast() { const b = actions.itemAt(actions.count - 1); if (b) { b.forceActiveFocus(); b.ring = false } }
                Repeater {
                    id: actions
                    model: dialog.d.actions
                    Btn { required property var modelData; text: modelData.label; kind: modelData.kind; onClicked: dialog.finish(modelData.key) }
                }
            }
        }
    }

    // ------------------------------------------------ 起動の案内
    Scrim { on: guide.shown }
    Sheet {
        id: guide
        property bool shown: false
        property string name: ""
        property bool running: false
        property int beat: 0
        on: shown
        width: 520
        height: guideBody.height + 52
        function finish() { shown = false; B.set("play_guide", !never.checked); B.guideClosed() }
        Connections {
            target: B
            function onGuideAsked(name, running) { guide.name = name; guide.running = running; guide.beat = 0; never.checked = !B.cfg.play_guide; guide.shown = true }
        }
        Timer { running: guide.shown; interval: 1500; repeat: true; onTriggered: guide.beat = 1 - guide.beat }
        Column {
            id: guideBody
            x: 28; y: 26
            width: parent.width - 56
            spacing: 12
            T { width: parent.width; role: "head"; wrapMode: Text.Wrap; text: guide.running ? Ui.t("guide_title_open") : Ui.t("guide_title") }
            T { width: parent.width; wrapMode: Text.Wrap; color: Theme.sub; text: guide.running ? Ui.t("guide_text_open") : Ui.t("guide_text") }
            // ランチャーの下の帯を、簡単な図にしたもの
            Rectangle {
                width: parent.width
                height: 108
                radius: 10
                color: Theme.well
                Rectangle {
                    id: pickBox
                    x: 18; y: 28; width: 214; height: 52; radius: 5
                    color: Theme.dark ? "#33393f" : "#ffffff"
                    border.width: 2
                    border.color: guide.beat === 0 ? Theme.ink : "transparent"
                    Behavior on border.color { ColorAnimation { duration: Theme.ms(260) } }
                    T { x: 14; height: parent.height; width: parent.width - 44; elide: Text.ElideRight; role: "strong"; font.pixelSize: 13; text: guide.name }
                    Icon { anchors.right: parent.right; anchors.rightMargin: 12; anchors.verticalCenter: parent.verticalCenter; name: "down"; size: 15 }
                }
                Rectangle {
                    x: 248; y: 28; width: parent.width - 266; height: 52; radius: 5
                    color: guide.beat === 1 ? "#2f8f4e" : (Theme.dark ? "#33393f" : "#d3d8dc")
                    Behavior on color { ColorAnimation { duration: Theme.ms(260) } }
                    scale: guide.beat === 1 ? 1.03 : 1
                    Behavior on scale { NumberAnimation { duration: Theme.ms(260); easing.type: Easing.OutBack } }
                    T { anchors.centerIn: parent; role: "strong"; font.pixelSize: 17; text: Ui.t("guide_play"); color: guide.beat === 1 ? "#ffffff" : Theme.sub; Behavior on color { ColorAnimation { duration: Theme.ms(260) } } }
                }
            }
            Row {
                spacing: 10
                topPadding: 4
                Toggle { id: never; label: Ui.t("guide_never"); onToggled: (on) => checked = on }
                T { height: 24; font.pixelSize: 13; color: Theme.sub; text: Ui.t("guide_never") }
            }
            Btn { anchors.right: parent.right; kind: "primary"; text: Ui.t("got_it"); onClicked: guide.finish() }
        }
    }

    // ------------------------------------------------ メニュー
    Item {
        id: menu
        anchors.fill: parent
        property bool shown: false
        property var items: []
        property var pick: null
        property int at: -1
        property bool up: false
        function close() { shown = false; keys.focus = false }
        function choose(i) { const item = items[i], fn = pick; close(); if (item && fn) fn(item.key) }
        visible: box.opacity > 0
        Connections {
            target: Ui
            function onMenuAsked(anchor, items, pick) {
                Ui.hideTip()
                menu.items = items
                menu.pick = pick
                menu.at = items.findIndex(i => i.checked)
                const p = anchor.mapToItem(menu, 0, 0)
                const h = Math.min(items.length * 38 + 12, menu.height - 40)
                let w = Math.max(anchor.width, 190)
                for (const i of items) { metrics.text = i.label; w = Math.max(w, metrics.width + (i.icon ? 78 : 66)) }
                box.width = Math.min(w, 420)
                menu.up = p.y + anchor.height + 6 + h > menu.height - 10
                box.y = Math.max(10, menu.up ? p.y - h - 6 : p.y + anchor.height + 6)
                box.x = Math.max(10, Math.min(p.x + anchor.width - box.width, menu.width - box.width - 10))
                menu.shown = true
                keys.forceActiveFocus()
            }
        }
        TextMetrics { id: metrics; font.family: Theme.font; font.pixelSize: 13; font.weight: 700 }
        MouseArea { anchors.fill: parent; enabled: menu.shown; hoverEnabled: true; onPressed: menu.close(); onWheel: (w) => { w.accepted = true } }
        Item {
            id: keys
            Keys.onUpPressed: menu.at = (menu.at - 1 + menu.items.length) % menu.items.length
            Keys.onDownPressed: menu.at = (menu.at + 1) % menu.items.length
            Keys.onReturnPressed: menu.choose(menu.at)
            Keys.onSpacePressed: menu.choose(menu.at)
            Keys.onEscapePressed: menu.close()
            Keys.onTabPressed: menu.close()
        }
        Rectangle { visible: box.visible; x: box.x - 1; y: box.y + 3; width: box.width + 2; height: box.height + 2; radius: 11; color: "#000000"; opacity: box.opacity * (Theme.dark ? 0.35 : 0.09) }
        Rectangle {
            id: box
            height: Math.min(menu.items.length * 38 + 12, menu.height - 40)
            radius: 10
            color: Theme.dark ? "#262b30" : "#ffffff"
            border.width: 1
            border.color: Theme.dark ? "#383f45" : "#d8dcdf"
            opacity: menu.shown ? 1 : 0
            transformOrigin: menu.up ? Item.Bottom : Item.Top
            scale: menu.shown ? 1 : (Theme.motion === "full" ? 0.96 : 1)
            Behavior on opacity { NumberAnimation { duration: Theme.ms(110) } }
            Behavior on scale { NumberAnimation { duration: Theme.ms(150); easing.type: Easing.OutCubic } }
            Flickable {
                anchors.fill: parent
                anchors.margins: 6
                contentHeight: menu.items.length * 38
                clip: true
                boundsBehavior: Flickable.StopAtBounds
                Column {
                    width: parent.width
                    Repeater {
                        model: menu.items
                        Rectangle {
                            id: choice
                            required property var modelData
                            required property int index
                            width: parent.width; height: 38; radius: 6
                            color: menu.at === index ? (Theme.dark ? "#343b42" : "#eceef0") : "transparent"
                            Icon { visible: !!choice.modelData.icon; x: 10; anchors.verticalCenter: parent.verticalCenter; name: choice.modelData.icon || ""; size: 16; color: choice.modelData.danger ? Theme.danger : Theme.sub }
                            T { x: choice.modelData.icon ? 36 : 12; width: parent.width - x - 34; height: parent.height; elide: Text.ElideRight; font.pixelSize: 13; font.weight: choice.modelData.checked ? 700 : 400; text: choice.modelData.label; color: choice.modelData.danger ? Theme.danger : Theme.ink }
                            Icon { visible: !!choice.modelData.checked; anchors.right: parent.right; anchors.rightMargin: 10; anchors.verticalCenter: parent.verticalCenter; name: "check"; size: 15; weight: 2.2 }
                            MouseArea { anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onPositionChanged: menu.at = choice.index; onClicked: menu.choose(choice.index) }
                        }
                    }
                }
            }
        }
    }

    // ------------------------------------------------ お知らせ
    Rectangle {
        id: toast
        property bool shown: false
        property bool bad: false
        property string text: ""
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.horizontalCenterOffset: 46
        y: parent.height - height - 26 + (shown ? 0 : Theme.move(20))
        width: Math.min(toastText.implicitWidth + 62, parent.width - 160)
        height: toastText.height + 26
        radius: 9
        color: Theme.dark ? "#f2f4f5" : "#14171a"
        opacity: shown ? 1 : 0
        visible: opacity > 0
        Behavior on opacity { NumberAnimation { duration: Theme.ms(170) } }
        Behavior on y { NumberAnimation { duration: Theme.ms(240); easing.type: Easing.OutCubic } }
        readonly property color fore: Theme.dark ? "#14171a" : "#ffffff"
        Icon { x: 16; anchors.verticalCenter: parent.verticalCenter; name: toast.bad ? "warn" : "check"; size: 17; weight: 2.1; color: toast.fore }
        T { id: toastText; x: 43; anchors.verticalCenter: parent.verticalCenter; width: Math.min(implicitWidth, layers.width - 230); wrapMode: Text.Wrap; font.pixelSize: 13; font.weight: 700; color: toast.fore; text: toast.text }
        Timer { id: toastTimer; onTriggered: toast.shown = false }
        MouseArea { anchors.fill: parent; onClicked: toast.shown = false }
        Connections {
            target: B
            function onToast(text, kind) { toast.text = text; toast.bad = kind === "bad"; toast.shown = true; toastTimer.interval = 2600 + text.length * 40; toastTimer.restart() }
        }
    }

    // ------------------------------------------------ 吹き出し
    Rectangle {
        id: tip
        readonly property var t: Ui.tip
        property string title: ""
        property string sub: ""
        property real px: 0
        property real py: 0
        onTChanged: if (t) { title = t.title; sub = t.sub; px = t.x; py = t.y }
        visible: opacity > 0
        opacity: t && !layers.blocking ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: Theme.ms(90) } }
        width: Math.min(360, Math.max(tipTitle.implicitWidth, tipSub.implicitWidth) + 24)
        height: tipCol.height + 14
        x: Math.max(8, Math.min(px - width / 2, layers.width - width - 8))
        y: py + height > layers.height - 8 ? py - height - 60 : py
        radius: 7
        color: Theme.dark ? "#f2f4f5" : "#14171a"
        readonly property color fore: Theme.dark ? "#14171a" : "#ffffff"
        Column {
            id: tipCol
            x: 12; y: 7
            width: parent.width - 24
            spacing: 2
            T { id: tipTitle; width: parent.width; elide: Text.ElideRight; font.pixelSize: 12; font.weight: 700; color: tip.fore; text: tip.title }
            T { id: tipSub; visible: tip.sub !== ""; width: parent.width; elide: Text.ElideRight; font.pixelSize: 11; color: tip.fore; opacity: 0.7; text: tip.sub }
        }
    }
}
