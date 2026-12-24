import QtQuick
import "."

// ログを読んで、コピーする
Item {
    id: page
    readonly property var i: B.logInfo
    readonly property int marked: list.from < 0 ? 0 : Math.abs(list.to - list.from) + 1
    function find() { search.focusIn() }

    T { id: title; role: "title"; text: Ui.t("nav_logs") }
    Row {
        anchors.right: parent.right
        anchors.verticalCenter: title.verticalCenter
        spacing: 8
        Btn { kind: "quiet"; icon: "refresh"; hint: Ui.t("reload"); onClicked: B.loadLog() }
        Btn { kind: "quiet"; icon: "folder"; hint: Ui.t("open_place"); onClicked: B.open("log") }
        Btn {
            kind: "primary"
            icon: "copy"
            enabled: list.count > 0
            text: page.marked > 0 ? Ui.t("copy_marked", { n: page.marked }) : Ui.t("copy")
            onClicked: page.marked > 0 ? B.copyLog(list.from, list.to) : B.copyLog(-1, -1)
        }
    }
    T { id: lead; anchors.top: title.bottom; anchors.topMargin: 6; width: parent.width; wrapMode: Text.Wrap; color: Theme.sub; text: Ui.t("logs_lead") }

    Item {
        id: tools
        anchors.top: lead.bottom
        anchors.topMargin: 20
        width: parent.width
        height: 38
        Row {
            spacing: 10
            Segment {
                current: page.i.kind
                options: ["game", "crash", "launcher", "app"].map(k => ({ key: k, label: Ui.t("log_" + k) }))
                onPicked: (k) => B.setLog("kind", k)
            }
            Select {
                visible: B.order.length > 1 && (page.i.kind === "game" || page.i.kind === "crash")
                current: page.i.pack
                options: B.order.map(id => ({ key: id, label: (B.packs[id] || {}).name || "" }))
                onPicked: (k) => B.setLog("pack", k)
            }
        }
        Field { id: search; anchors.right: parent.right; width: Math.min(220, parent.width * 0.24); placeholder: Ui.t("search_log"); onTextChanged: B.setLog("query", text) }
    }
    Row {
        id: options
        anchors.top: tools.bottom
        anchors.topMargin: 14
        spacing: 10
        Toggle { checked: page.i.only; label: Ui.t("only_problems"); onToggled: (on) => B.setLog("only", on) }
        T { height: 24; font.pixelSize: 13; text: Ui.t("only_problems") }
        T { height: 24; role: "small"; leftPadding: 10; color: Theme.faint; text: page.i.count > 0 ? Ui.t("lines", { n: page.i.count }) : "" }
    }

    Rectangle {
        anchors.top: options.bottom
        anchors.topMargin: 14
        anchors.bottom: parent.bottom
        width: parent.width
        radius: 10
        color: Theme.rail
        T { anchors.centerIn: parent; width: Math.min(implicitWidth, parent.width - 60); wrapMode: Text.Wrap; horizontalAlignment: Text.AlignHCenter; visible: list.count === 0; color: Theme.sub; text: page.i.empty }
        ListView {
            id: list
            property int from: -1
            property int to: -1
            anchors.fill: parent
            anchors.margins: 12
            anchors.rightMargin: 20
            clip: true
            model: B.logModel
            boundsBehavior: Flickable.StopAtBounds
            reuseItems: true
            cacheBuffer: 600
            delegate: Rectangle {
                id: line
                required property int index
                required property int no
                required property string line_
                required property int level
                readonly property bool on: list.from >= 0 && index >= Math.min(list.from, list.to) && index <= Math.max(list.from, list.to)
                width: ListView.view.width
                height: body.implicitHeight + 4
                radius: on ? 0 : 3
                color: on ? Theme.wellHover : "transparent"
                Text { y: 2; width: 46; horizontalAlignment: Text.AlignRight; text: line.no; color: Theme.faint; font.family: Theme.mono; font.pixelSize: 12 }
                Text {
                    id: body
                    x: 60; y: 2
                    width: parent.width - 66
                    wrapMode: Text.WrapAnywhere
                    textFormat: Text.PlainText
                    text: line.line_
                    font.family: Theme.mono
                    font.pixelSize: 12
                    color: line.level === 2 ? Theme.danger : line.level === 1 ? Theme.warn : Theme.ink
                }
            }
            onCountChanged: { from = -1; to = -1; Qt.callLater(() => list.positionViewAtEnd()) }
            MouseArea {
                anchors.fill: parent
                cursorShape: Qt.IBeamCursor
                function at(m) { return list.indexAt(10, m.y + list.contentY) }
                onPressed: (m) => {
                    const k = at(m)
                    if (k < 0) { list.from = list.to = -1; return }
                    if ((m.modifiers & Qt.ShiftModifier) && list.from >= 0) list.to = k
                    else if (list.from === k && list.to === k) list.from = list.to = -1
                    else { list.from = k; list.to = k }
                }
                onPositionChanged: (m) => {
                    if (!pressed || list.from < 0) return
                    const k = at({ y: Math.max(1, Math.min(height - 1, m.y)) })
                    if (k >= 0) list.to = k
                    if (m.y > height - 14) list.contentY = Math.min(list.contentHeight - list.height + list.originY, list.contentY + 18)
                    else if (m.y < 14) list.contentY = Math.max(list.originY, list.contentY - 18)
                }
            }
        }
        Bar { view: list; anchors.right: parent.right; anchors.rightMargin: 4; y: 10; height: parent.height - 20 }
    }
}
