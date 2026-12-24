import QtQuick
import "."

// 24×24 の線画アイコン
Item {
    id: icon
    property string name: ""
    property color color: Theme.ink
    property real size: 20
    property real weight: 1.7
    readonly property bool solid: name === "play" || name === "more"
    readonly property var paths: ({
        grid: "M4 4h6.4v6.4H4z M13.6 4H20v6.4h-6.4z M4 13.6h6.4V20H4z M13.6 13.6H20V20h-6.4z",
        rows: "M4 6h16 M4 12h16 M4 18h16",
        add: "M12 3.5v10.5 M7.6 9.8L12 14.2l4.4-4.4 M4 14.5V20h16v-5.5",
        log: "M5 5.5h14 M5 10h14 M5 14.5h9 M5 19h6",
        settings: "M4 7.5h8 M17 7.5h3 M14.5 5a2.5 2.5 0 1 0 0 5a2.5 2.5 0 1 0 0-5 M4 16.5h3 M12 16.5h8 M9.5 14a2.5 2.5 0 1 0 0 5a2.5 2.5 0 1 0 0-5",
        play: "M7 4.2v15.6l13-7.8z",
        more: "M5 10.2a1.8 1.8 0 1 0 0 3.6a1.8 1.8 0 1 0 0-3.6z M12 10.2a1.8 1.8 0 1 0 0 3.6a1.8 1.8 0 1 0 0-3.6z M19 10.2a1.8 1.8 0 1 0 0 3.6a1.8 1.8 0 1 0 0-3.6z",
        folder: "M3.5 5.5V19h17V8.2h-8.6L9.6 5.5z",
        zip: "M6 3.5h8.5L18.5 8v12.5H6z M14 3.5V8.5h4.5 M10 11.5h2 M12 14h2 M10 16.5h2",
        copy: "M8.5 8.5h11v11h-11z M15.5 8.5v-4h-11v11h4",
        check: "M4.5 12.5l5 5L19.5 7",
        down: "M6.5 9.5l5.5 5.5 5.5-5.5",
        back: "M14.5 5l-7 7 7 7",
        search: "M10.5 4a6.5 6.5 0 1 0 0 13a6.5 6.5 0 1 0 0-13 M15.4 15.4l5.1 5.1",
        close: "M6 6l12 12 M18 6L6 18",
        refresh: "M19.5 12a7.5 7.5 0 1 1-2.2-5.3 M19.5 3.8v4.7h-4.7",
        trash: "M4.5 6.5h15 M9 6.5V4h6v2.5 M6.5 6.5l1 13.5h9l1-13.5",
        link: "M13.5 4.5h6v6 M19.5 4.5l-9 9 M17.5 13.5v6h-13v-13h6",
        warn: "M12 4.2l8.8 15.6H3.2z M12 10v4.6 M12 17v.2"
    })
    width: size
    height: size
    Image {
        anchors.centerIn: parent
        width: Math.ceil(icon.size)
        height: width
        sourceSize: Qt.size(width, height)
        cache: true
        source: icon.paths[icon.name] ? "image://icon/" + String(icon.color).replace("#", "") + "/" + (icon.solid ? 0 : (icon.weight * 24 / icon.size * Math.min(1, icon.size / 20)).toFixed(2)) + "/" + encodeURIComponent(icon.paths[icon.name]) : ""
    }
}
