import QtQuick
import "."

Btn {
    id: more
    property string packId
    kind: "quiet"
    icon: "more"
    hint: Ui.t("more")
    onClicked: Ui.menuAsked(more, [
        { key: "game", label: Ui.t("open_game_folder"), icon: "folder" },
        { key: "mods", label: Ui.t("open_mods_folder"), icon: "folder" },
        { key: "logs", label: Ui.t("see_logs"), icon: "log" },
        { key: "remove", label: Ui.t("remove_title"), icon: "trash", danger: true }
    ], key => {
        if (key === "remove") { B.removePack(more.packId); return }
        if (key === "logs") { B.setLog("pack", more.packId); B.goTo("logs"); return }
        B.openFolderOf(more.packId, key)
    })
}
