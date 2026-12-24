import QtQuick
import "."

Item {
    id: page
    readonly property var c: B.cfg
    readonly property var i: B.info
    readonly property var u: B.update
    readonly property var parts: [["general", general], ["look", look], ["install", install], ["update", update], ["data", data_]]
    property string pinned: ""
    readonly property string near: {
        if (pinned) return pinned
        let hit = "general"
        for (const [k, item] of parts) if (item.y <= scroll.contentY + 90) hit = k
        return scroll.view.atYEnd && scroll.contentY > 0 ? "data" : hit
    }
    function jump(key) {
        const item = parts.find(p => p[0] === key)[1]
        pinned = key
        glide.to = Math.max(0, Math.min(item.y, scroll.contentHeight - scroll.height))
        glide.restart()
    }
    NumberAnimation { id: glide; target: scroll.view; property: "contentY"; duration: Theme.ms(340); easing.type: Easing.OutCubic }
    Connections { target: scroll.view; function onMovementStarted() { page.pinned = "" } }

    T { id: title; role: "title"; text: Ui.t("nav_settings") }

    Item {
        id: index
        anchors.top: title.bottom
        anchors.topMargin: 24
        width: 156
        height: 200
        Rectangle {
            width: 3; height: 20; radius: 1; color: Theme.accent
            y: page.parts.findIndex(p => p[0] === page.near) * 38 + 9
            Behavior on y { NumberAnimation { duration: Theme.ms(200); easing.type: Easing.OutCubic } }
        }
        Column {
            x: 16
            Repeater {
                model: page.parts
                Item {
                    id: entry
                    required property var modelData
                    readonly property bool on: page.near === modelData[0]
                    width: 140; height: 38
                    activeFocusOnTab: true
                    Accessible.role: Accessible.Button
                    Accessible.name: label.text
                    Keys.onReturnPressed: page.jump(modelData[0])
                    T { id: label; height: 38; text: Ui.t("set_" + entry.modelData[0]); font.weight: entry.on ? 700 : 400; font.underline: entry.activeFocus; color: entry.on || hit.containsMouse ? Theme.ink : Theme.sub }
                    MouseArea { id: hit; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: page.jump(entry.modelData[0]) }
                }
            }
        }
    }

    component Part: Column {
        property string name
        width: scroll.width
        T { height: 44; role: "head"; text: Ui.t("set_" + parent.name) }
    }

    Scroller {
        id: scroll
        anchors.top: title.bottom
        anchors.topMargin: 18
        anchors.bottom: parent.bottom
        anchors.left: index.right
        anchors.leftMargin: 28
        width: Math.min(720, page.width - index.width - 28)
        contentHeight: data_.y + data_.height + 60

        Part {
            id: general
            name: "general"
            SettingRow {
                title: Ui.t("s_language")
                Select { current: page.c.language; options: [{ key: "auto", label: Ui.t("same_as_windows") }].concat(B.languages); onPicked: (k) => B.set("language", k) }
            }
            SettingRow {
                title: Ui.t("s_after_play"); hint: Ui.t("s_after_play_hint")
                Select { current: page.c.after_play; options: ["keep", "minimize", "close"].map(k => ({ key: k, label: Ui.t("after_" + k) })); onPicked: (k) => B.set("after_play", k) }
            }
            SettingRow {
                title: Ui.t("s_guide"); hint: Ui.t("s_guide_hint")
                Toggle { checked: page.c.play_guide; label: Ui.t("s_guide"); onToggled: (on) => B.set("play_guide", on) }
            }
            SettingRow {
                last: true
                title: Ui.t("s_notify"); hint: Ui.t("s_notify_hint")
                Toggle { checked: page.c.notify; label: Ui.t("s_notify"); onToggled: (on) => B.set("notify", on) }
            }
        }

        Part {
            id: look
            name: "look"
            y: general.y + general.height + 40
            SettingRow {
                title: Ui.t("s_theme")
                Segment { current: page.c.theme; options: ["system", "light", "dark"].map(k => ({ key: k, label: Ui.t("theme_" + k) })); onPicked: (k) => B.set("theme", k) }
            }
            SettingRow {
                title: Ui.t("s_accent"); hint: Ui.t("s_accent_hint")
                Row {
                    spacing: 6
                    Repeater {
                        model: ["mono", "green", "blue", "red", "orange", "purple"]
                        Item {
                            id: sw
                            required property string modelData
                            readonly property bool on: page.c.accent === modelData
                            width: 32; height: 32
                            activeFocusOnTab: true
                            Accessible.role: Accessible.RadioButton
                            Accessible.name: Ui.t("accent_" + modelData)
                            Accessible.checked: on
                            Keys.onReturnPressed: B.set("accent", modelData)
                            Keys.onSpacePressed: B.set("accent", modelData)
                            Rectangle { anchors.fill: parent; radius: 8; color: "transparent"; border.width: 2; border.color: sw.on ? Theme.ink : sw.activeFocus ? Theme.faint : "transparent" }
                            Rectangle {
                                anchors.centerIn: parent
                                width: swHit.containsMouse || sw.on ? 20 : 22; height: width; radius: 5
                                color: Theme.accents[sw.modelData][Theme.dark ? 1 : 0]
                                Behavior on width { NumberAnimation { duration: Theme.ms(120) } }
                            }
                            MouseArea {
                                id: swHit; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                onClicked: B.set("accent", sw.modelData)
                                onContainsMouseChanged: containsMouse ? Ui.showTip(sw, 16, 38, Ui.t("accent_" + sw.modelData)) : Ui.hideTip()
                            }
                        }
                    }
                }
            }
            SettingRow {
                title: Ui.t("s_motion"); hint: Ui.t("s_motion_hint")
                Segment { current: page.c.motion; options: ["full", "less", "off"].map(k => ({ key: k, label: Ui.t("motion_" + k) })); onPicked: (k) => B.set("motion", k) }
            }
            SettingRow {
                title: Ui.t("s_scale"); hint: Ui.t("after_restart")
                Select { current: page.c.scale; options: [90, 100, 110, 125, 150].map(k => ({ key: k, label: k + "%" })); onPicked: (k) => B.set("scale", k) }
            }
            SettingRow {
                last: true
                title: Ui.t("s_renderer"); hint: Ui.t("s_renderer_hint")
                Select { current: page.c.renderer; options: ["auto", "software"].map(k => ({ key: k, label: Ui.t("renderer_" + k) })); onPicked: (k) => B.set("renderer", k) }
            }
            Item {
                width: parent.width
                height: page.i.needsRestart ? 58 : 0
                clip: true
                Behavior on height { NumberAnimation { duration: Theme.ms(200); easing.type: Easing.OutCubic } }
                Rectangle {
                    y: 6; width: parent.width; height: 52; radius: 8; color: Theme.well
                    T { x: 16; height: parent.height; font.pixelSize: 13; text: Ui.t("restart_needed") }
                    Btn { anchors.right: parent.right; anchors.rightMargin: 7; anchors.verticalCenter: parent.verticalCenter; kind: "primary"; text: Ui.t("restart_now"); onClicked: B.restart() }
                }
            }
        }

        Part {
            id: install
            name: "install"
            y: look.y + look.height + 40
            SettingRow {
                title: Ui.t("launcher_folder"); path: page.i.launcher || Ui.t("not_found"); hint: Ui.t("launcher_folder_hint")
                Row {
                    spacing: 6
                    Btn { visible: !page.i.launcherAuto || !page.i.launcher; kind: "quiet"; text: Ui.t("find_auto"); onClicked: B.autoLauncher() }
                    Btn { text: Ui.t("change"); onClicked: B.pickLauncher() }
                }
            }
            SettingRow {
                title: Ui.t("s_instances"); path: page.i.instances || "—"; hint: Ui.t("s_instances_hint")
                Row {
                    spacing: 6
                    Btn { visible: !page.i.instancesAuto; kind: "quiet"; text: Ui.t("use_default"); onClicked: B.set("instances_dir", "") }
                    Btn { text: Ui.t("change"); onClicked: B.pickInstances() }
                }
            }
            SettingRow {
                title: Ui.t("s_memory"); hint: Ui.t("s_memory_hint", { n: page.i.ram })
                Select {
                    current: page.c.memory_mb
                    options: {
                        const out = [{ key: 0, label: Ui.t("memory_auto") }]
                        for (let g = 2; g <= page.i.memoryMax; g++) out.push({ key: g * 1024, label: g + " GB" })
                        return out
                    }
                    onPicked: (k) => B.set("memory_mb", k)
                }
            }
            SettingRow {
                title: Ui.t("s_game_language"); hint: Ui.t("s_game_language_hint")
                Select {
                    current: page.c.game_language
                    options: [{ key: "app", label: Ui.t("game_language_app") }, { key: "keep", label: Ui.t("game_language_keep") },
                              { key: "ja_jp", label: "日本語" }, { key: "en_us", label: "English" }, { key: "ko_kr", label: "한국어" },
                              { key: "zh_cn", label: "简体中文" }, { key: "zh_tw", label: "繁體中文" }]
                    onPicked: (k) => B.set("game_language", k)
                }
            }
            SettingRow {
                title: Ui.t("s_add_server"); hint: Ui.t("s_add_server_hint")
                Toggle { checked: page.c.add_server; label: Ui.t("s_add_server"); onToggled: (on) => B.set("add_server", on) }
            }
            SettingRow {
                title: Ui.t("s_scan"); hint: Ui.t("s_scan_hint")
                Toggle { checked: page.c.scan_downloads; label: Ui.t("s_scan"); onToggled: (on) => B.set("scan_downloads", on) }
            }
            SettingRow {
                title: Ui.t("s_keep_old"); hint: Ui.t("s_keep_old_hint")
                Toggle { checked: page.c.keep_old; label: Ui.t("s_keep_old"); onToggled: (on) => B.set("keep_old", on) }
            }
            SettingRow {
                last: true
                title: Ui.t("s_parallel"); hint: Ui.t("s_parallel_hint")
                Segment { current: page.c.parallel; options: [1, 2, 4, 8].map(k => ({ key: k, label: String(k) })); onPicked: (k) => B.set("parallel", k) }
            }
        }

        Part {
            id: update
            name: "update"
            y: install.y + install.height + 40
            SettingRow {
                title: Ui.t("s_check"); hint: page.i.lastCheck ? Ui.t("s_last_check", { when: page.i.lastCheck }) : ""
                Toggle { checked: page.c.check_update; label: Ui.t("s_check"); onToggled: (on) => B.set("check_update", on) }
            }
            SettingRow {
                last: true
                title: Ui.t("s_version", { v: page.i.version })
                hint: page.u.text
                Btn {
                    readonly property bool found: page.u.state === "found"
                    kind: found ? "primary" : "plain"
                    enabled: ["checking", "downloading", "installing"].indexOf(page.u.state) < 0
                    text: found ? Ui.t("update_now") : Ui.t("check_update")
                    onClicked: found ? B.startUpdate() : B.checkUpdate(true)
                }
            }
            Rectangle {
                visible: page.u.state === "downloading" || page.u.state === "installing"
                width: parent.width; height: 6; radius: 2; color: Theme.well
                Rectangle { height: 6; radius: 2; color: Theme.accent; width: parent.width * page.u.percent / 100; Behavior on width { NumberAnimation { duration: Theme.ms(180) } } }
            }
        }

        Part {
            id: data_
            name: "data"
            y: update.y + update.height + 40
            SettingRow {
                title: Ui.t("s_temp"); hint: Ui.t("s_temp_hint")
                Btn { text: Ui.t("clean") + (page.i.storage ? "  " + page.i.storage : ""); onClicked: B.clean() }
            }
            SettingRow {
                title: Ui.t("s_data_folder")
                Btn { icon: "folder"; text: Ui.t("open"); onClicked: B.open("data") }
            }
            SettingRow {
                title: Ui.t("settings_reset"); hint: Ui.t("settings_reset_hint")
                Btn { text: Ui.t("settings_reset_yes"); onClicked: B.resetSettings() }
            }
            SettingRow {
                last: true
                title: Ui.t("s_source"); hint: Ui.t("s_source_hint")
                Btn { icon: "link"; text: "GitHub"; onClicked: B.openUrl("https://github.com/mellowhq/modpack-setup-tool") }
            }
        }
    }
}
