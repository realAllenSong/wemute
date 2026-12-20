import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "."

// 压缩到自定义大小: a number and KB / MB, for one line of the sentence.
Sheet {
    id: sheet
    width: Math.min(420, parent ? parent.width - 48 : 420)
    property string kind: ""

    function openFor(kindValue, currentKb) {
        kind = kindValue
        if (currentKb >= 1000 && currentKb % 100 === 0) {
            unit.current = "mb"
            sizeField.text = String(currentKb / 1000)
        } else if (currentKb > 0) {
            unit.current = "kb"
            sizeField.text = String(currentKb)
        } else {
            unit.current = "mb"
            sizeField.text = ""
        }
        open()
        sizeField.forceActiveFocus()
        sizeField.selectAll()
    }

    readonly property int kilobytes: {
        var value = parseFloat(sizeField.text)
        if (isNaN(value) || value <= 0)
            return 0
        return Math.round(unit.current === "mb" ? value * 1000 : value)
    }

    function apply() {
        if (kilobytes <= 0)
            return
        jobController.setGroupCompressSize(kind, kilobytes)
        close()
    }

    contentItem: ColumnLayout {
        spacing: 0

        Text {
            Layout.leftMargin: 28
            Layout.topMargin: 26
            text: sheet.tr("compress_custom_title")
            color: Theme.text
            font.family: Theme.font
            font.pixelSize: 22
            font.weight: Font.ExtraBold
        }
        Text {
            Layout.leftMargin: 28
            Layout.rightMargin: 28
            Layout.topMargin: 4
            Layout.fillWidth: true
            text: sheet.tr("compress_custom_hint")
            color: Theme.muted
            font.family: Theme.font
            font.pixelSize: 13
            font.weight: Font.DemiBold
            wrapMode: Text.WordWrap
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.leftMargin: 28
            Layout.rightMargin: 28
            Layout.topMargin: 22
            spacing: 12

            TextField {
                id: sizeField
                objectName: "compressSizeField"
                Layout.fillWidth: true
                implicitHeight: 40
                placeholderText: "2"
                placeholderTextColor: Theme.muted
                color: Theme.text
                font.family: Theme.font
                font.pixelSize: 16
                font.weight: Font.Bold
                font.features: { "tnum": 1 }
                leftPadding: 14
                inputMethodHints: Qt.ImhFormattedNumbersOnly
                validator: DoubleValidator { bottom: 0; top: 100000000; decimals: 2; notation: DoubleValidator.StandardNotation }
                onAccepted: sheet.apply()
                background: Rectangle {
                    radius: 12
                    color: Theme.field
                    border.width: sizeField.activeFocus ? 2 : 1
                    border.color: sizeField.activeFocus ? Theme.kindLine(sheet.kind || "image") : Theme.hairline
                }
            }
            Segmented {
                id: unit
                current: "mb"
                options: [
                    { "key": "kb", "label": "KB" },
                    { "key": "mb", "label": "MB" }
                ]
                onActivated: function(key) { current = key }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.leftMargin: 28
            Layout.rightMargin: 24
            Layout.topMargin: 24
            Layout.bottomMargin: 24
            Item { Layout.fillWidth: true }
            WButton {
                text: sheet.tr("cancel")
                implicitHeight: 38
                onClicked: sheet.close()
            }
            WButton {
                kind: "primary"
                text: sheet.tr("done_button")
                implicitHeight: 38
                enabled: sheet.kilobytes > 0
                onClicked: sheet.apply()
            }
        }
    }
}
