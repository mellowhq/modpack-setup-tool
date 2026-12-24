import QtQuick
import "."

// 左の細い帯。選んでいる場所の下地がすべって動く
Rectangle {
    id: rail
    property string page: "library"
    signal go(string name)
    width: 92
    color: Theme.rail

    readonly property var places: [
        { key: "library", icon: "grid", label: Ui.t("nav_library") },
        { key: "add", icon: "add", label: Ui.t("nav_add") },
        { key: "logs", icon: "log", label: Ui.t("nav_logs") }
    ]
    function yOf(key) {
        if (key === "settings") return height - 84
        const i = places.findIndex(p => p.key === key)
        return 16 + Math.max(0, i) * 74
    }
    Rectangle {
        id: here
        x: 12
        width: 68
        height: 66
        radius: 9
        y: rail.yOf(rail.page)
        color: Theme.dark ? "#23272b" : "#ffffff"
        property bool ready: false
        Behavior on y { enabled: here.ready; NumberAnimation { duration: Theme.ms(260); easing.type: Easing.OutCubic } }
        Component.onCompleted: Qt.callLater(() => here.ready = true)
    }
    component Place: Item {
        id: place
        property string key
        property string icon
        property string label
        property bool dot: false
        property real fill: -1
        readonly property bool on: rail.page === key
        x: 12
        y: rail.yOf(key)
        width: 68
        height: 66
        activeFocusOnTab: true
        Accessible.role: Accessible.PageTab
        Accessible.name: label
        Accessible.selected: on
        Accessible.onPressAction: rail.go(key)
        Keys.onReturnPressed: rail.go(key)
        Keys.onSpacePressed: rail.go(key)
        Rectangle { visible: place.activeFocus && !hit.pressed && !hit.containsMouse; anchors.fill: parent; radius: 9; color: "transparent"; border.width: 2; border.color: Theme.ink }
        Icon {
            id: glyph
            anchors.horizontalCenter: parent.horizontalCenter
            y: hit.pressed ? 13 : 11
            name: place.icon
            size: 23
            color: place.on || hit.containsMouse ? Theme.ink : Theme.sub
        }
        T {
            anchors.horizontalCenter: parent.horizontalCenter
            y: 41
            width: parent.width - 4
            horizontalAlignment: Text.AlignHCenter
            elide: Text.ElideRight
            role: "tiny"
            text: place.label
            font.weight: 700
            color: place.on || hit.containsMouse ? Theme.ink : Theme.sub
        }
        Rectangle { visible: place.dot; x: 42; y: 9; width: 9; height: 9; radius: 2; color: Theme.danger }
        Rectangle {
            visible: place.fill >= 0
            anchors.horizontalCenter: parent.horizontalCenter
            y: 58; width: 40; height: 3; radius: 1
            color: Theme.wellHover
            Rectangle { height: 3; radius: 1; width: parent.width * Math.max(0, place.fill); color: Theme.accent; Behavior on width { NumberAnimation { duration: Theme.ms(200) } } }
        }
        MouseArea { id: hit; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: rail.go(place.key) }
    }
    Repeater {
        model: rail.places
        Place {
            required property var modelData
            key: modelData.key; icon: modelData.icon; label: modelData.label
            fill: key === "add" && B.working ? B.progress : -1
        }
    }
    Place { key: "settings"; icon: "settings"; label: Ui.t("nav_settings"); dot: B.update.state === "found" }
}
