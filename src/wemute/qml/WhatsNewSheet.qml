import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "."

// 「已更新到 0.9.3」: once after an update (at a quiet moment, see Main.qml), a few plain
// lines of what is new, the full changelog one click away, and OK. Settings ▸ 新功能
// opens it again any time.
Sheet {
    id: sheet
    width: 440

    // Opened from Settings rather than after an update.
    property bool fromSettings: false

    readonly property var lines: fromSettings ? whatsNew.highlightLines : whatsNew.lines
    readonly property string shownVersion: fromSettings ? whatsNew.highlightsVersion : whatsNew.version

    function openAfterUpdate() {
        fromSettings = false
        open()
    }
    function openFromSettings() {
        fromSettings = true
        open()
    }

    onClosed: if (!fromSettings) whatsNew.seen()

    contentItem: ColumnLayout {
        spacing: 0

        Text {
            Layout.fillWidth: true
            Layout.leftMargin: 28
            Layout.rightMargin: 28
            Layout.topMargin: 26
            text: sheet.tr(sheet.fromSettings ? "whats_new_title_settings" : "whats_new_title")
                  .replace("{version}", sheet.shownVersion)
            color: Theme.text
            font.family: Theme.font
            font.pixelSize: 20
            font.weight: Font.ExtraBold
            Accessible.role: Accessible.Heading
        }

        ColumnLayout {
            Layout.fillWidth: true
            Layout.leftMargin: 28
            Layout.rightMargin: 28
            Layout.topMargin: 18
            spacing: 12

            Repeater {
                model: sheet.lines
                RowLayout {
                    required property string modelData
                    Layout.fillWidth: true
                    spacing: 11
                    Rectangle {
                        Layout.alignment: Qt.AlignTop
                        Layout.topMargin: 8
                        width: 6
                        height: 6
                        radius: 3
                        color: Theme.cobaltText
                    }
                    Text {
                        Layout.fillWidth: true
                        text: parent.modelData
                        color: Theme.ink
                        font.family: Theme.font
                        font.pixelSize: 14
                        lineHeight: 1.3
                        wrapMode: Text.Wrap
                    }
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.leftMargin: 28
            Layout.rightMargin: 22
            Layout.topMargin: 26
            Layout.bottomMargin: 20

            Text {
                id: changelogLink
                text: sheet.tr("whats_new_changelog") + "  ↗"
                color: linkHover.hovered ? Theme.cobaltText : Theme.secondary
                font.family: Theme.font
                font.pixelSize: 13
                font.weight: Font.DemiBold
                Accessible.role: Accessible.Link
                Accessible.name: sheet.tr("whats_new_changelog")
                HoverHandler { id: linkHover; cursorShape: Qt.PointingHandCursor }
                TapHandler { onTapped: Qt.openUrlExternally(whatsNew.changelogUrl) }
            }
            Item { Layout.fillWidth: true }
            WButton {
                kind: "primary"
                text: sheet.tr("ok")
                implicitWidth: Math.max(76, implicitWidth)
                onClicked: sheet.close()
                Keys.onReturnPressed: sheet.close()
                Component.onCompleted: forceActiveFocus()
            }
        }
    }

    onOpened: okFocus.restart()
    Timer { id: okFocus; interval: 0; onTriggered: sheet.contentItem.forceActiveFocus() }
    Keys.onReturnPressed: sheet.close()
    Keys.onEnterPressed: sheet.close()
}
