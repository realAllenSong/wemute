import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs
import QtQuick.Effects
import QtQuick.Layouts
import "."

// The first thing a new person sees: pick a language, watch one conversion, see what
// else there is, set four things, then try it on sample photos. It covers the window,
// can be skipped at any point, and Help ▸ Welcome Guide opens it again.
FocusScope {
    id: guide
    property int page: 0
    readonly property int pageCount: 4
    property bool shown: false
    readonly property bool compact: width < 900 || height < 620
    readonly property int sideMargin: compact ? 40 : 64

    signal closed()

    function tr(key) {
        i18n.language
        return i18n.t(key)
    }
    // QA: open on one stage of the demo.
    function openAt(at, stage) {
        open(at)
        demo.goTo(stage < 1 ? 0 : (stage < 3 ? 1 : 2))
        demo.stage = stage
    }
    function open(at) {
        page = Math.max(0, Math.min(pageCount - 1, at || 0))
        demo.goTo(0)
        shown = true
        home.forceActiveFocus()
    }
    function finish() {
        if (!shown)
            return
        shown = false
        welcomeGuide.finish()
        closed()
    }
    function go(step) {
        // On the how-to page each press is one of its three steps.
        if (page === 1 && step > 0 && demo.advance()) {
            home.forceActiveFocus()
            return
        }
        if (page === 1 && step < 0 && demo.step > 0) {
            demo.goTo(demo.done ? 2 : demo.step - 1)
            home.forceActiveFocus()
            return
        }
        const target = page + step
        if (target >= pageCount) {
            finish()
            return
        }
        if (target < 0)
            return
        // Forward starts the demo over; back finds it as it was left.
        if (target === 1 && step > 0)
            demo.goTo(0)
        page = target
        home.forceActiveFocus()
    }

    visible: opacity > 0
    enabled: shown
    opacity: shown ? 1 : 0
    Behavior on opacity { NumberAnimation { duration: Theme.reduceMotion ? 0 : 220; easing.type: Easing.OutCubic } }

    // Return presses the control that has the focus ring, else it continues.
    function press() {
        const item = guide.Window.activeFocusItem
        if (item && item.visualFocus && item.clicked)
            item.clicked()
        else if (item && item.choose)
            item.choose()
        else
            go(1)
    }
    Keys.onReturnPressed: press()
    Keys.onEnterPressed: press()
    Keys.onRightPressed: if (page < pageCount - 1) go(1)
    Keys.onLeftPressed: go(-1)
    Keys.onEscapePressed: finish()

    Accessible.role: Accessible.Dialog
    Accessible.name: tr("welcome_title")

    // Holds the focus on a fresh page, so Return means Continue until someone tabs.
    Item { id: home; focus: true }
    Glows { anchors.fill: parent }
    // Nothing underneath reacts while the guide is up.
    MouseArea { anchors.fill: parent; hoverEnabled: true; onClicked: home.forceActiveFocus(); onWheel: function(wheel) { wheel.accepted = true } }

    FolderDialog {
        id: folderDialog
        title: guide.tr("save_to")
        onAccepted: jobController.setDestination(selectedFolder.toString())
    }

    // ── building blocks ──────────────────────────────────────────────────

    component Title: Text {
        Layout.fillWidth: true
        horizontalAlignment: Text.AlignHCenter
        color: Theme.text
        font.family: Theme.font
        font.pixelSize: guide.compact ? 28 : 34
        font.weight: Font.ExtraBold
        wrapMode: Text.WordWrap
        Accessible.role: Accessible.Heading
    }
    component Lead: Text {
        Layout.fillWidth: true
        Layout.topMargin: 8
        horizontalAlignment: Text.AlignHCenter
        color: Theme.secondary
        font.family: Theme.font
        font.pixelSize: guide.compact ? 15 : 16
        font.weight: Font.Medium
        lineHeight: 1.25
        wrapMode: Text.WordWrap
    }
    // One page: fades and slides a little; only the current one is there.
    component Page: Item {
        id: pageItem
        property int index: 0
        default property alias body: pageColumn.data
        readonly property bool current: guide.page === index
        anchors.fill: parent
        visible: opacity > 0
        enabled: current
        opacity: current ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: Theme.reduceMotion ? 0 : 200 } }
        ColumnLayout {
            id: pageColumn
            anchors.verticalCenter: parent.verticalCenter
            width: parent.width
            x: Theme.reduceMotion || pageItem.current ? 0 : (guide.page > pageItem.index ? -28 : 28)
            Behavior on x { NumberAnimation { duration: Theme.reduceMotion ? 0 : 260; easing.type: Easing.OutCubic } }
            spacing: 0
        }
    }

    Item {
        id: stageArea
        anchors.top: parent.top
        anchors.topMargin: 48
        anchors.bottom: footer.top
        anchors.bottomMargin: 12
        anchors.horizontalCenter: parent.horizontalCenter
        width: Math.min(900, parent.width - guide.sideMargin * 2)

        // ── 1 language ───────────────────────────────────────────────────

        Page {
            index: 0
            Image {
                Layout.alignment: Qt.AlignHCenter
                Layout.preferredWidth: guide.compact ? 72 : 92
                Layout.preferredHeight: Layout.preferredWidth
                sourceSize: Qt.size(184, 184)
                source: "../assets/brand/wemute-app-icon-1024.png"
                mipmap: true
            }
            Title { Layout.topMargin: 18; text: guide.tr("welcome_title") }
            Lead { text: guide.tr("welcome_lead") }

            // Both languages: whoever cannot read the title still finds the choice.
            Text {
                Layout.alignment: Qt.AlignHCenter
                Layout.topMargin: guide.compact ? 26 : 38
                text: "选择语言  ·  Choose your language"
                color: Theme.secondary
                font.family: Theme.cjkFont
                font.pixelSize: 14
                font.weight: Font.DemiBold
            }
            RowLayout {
                Layout.alignment: Qt.AlignHCenter
                Layout.topMargin: 14
                spacing: 18
                Repeater {
                    // Each card is written in its own language, so either reader finds theirs.
                    model: [
                        { "key": "zh", "name": "中文", "lead": "把 3 张图片转成", "font": Theme.cjkFont },
                        { "key": "en", "name": "English", "lead": "Convert 3 images to", "font": Theme.latinFont }
                    ]
                    Rectangle {
                        id: languageCard
                        required property var modelData
                        readonly property bool selected: i18n.language === modelData.key
                        function choose() { i18n.setMode(modelData.key) }
                        Layout.preferredWidth: Math.min(290, (stageArea.width - 18) / 2)
                        Layout.preferredHeight: 132
                        radius: 22
                        color: Theme.card
                        border.width: selected ? 2 : 1
                        border.color: selected ? Theme.cobaltText : Theme.cardLine
                        activeFocusOnTab: true
                        Keys.onSpacePressed: choose()

                        Rectangle {
                            anchors.fill: parent
                            anchors.margins: -4
                            radius: 26
                            color: "transparent"
                            border.width: 2
                            border.color: Theme.kindLine("image")
                            visible: languageCard.activeFocus
                        }
                        Column {
                            anchors.left: parent.left
                            anchors.leftMargin: 24
                            anchors.verticalCenter: parent.verticalCenter
                            spacing: 12
                            Text {
                                text: languageCard.modelData.name
                                color: Theme.text
                                font.family: languageCard.modelData.font
                                font.pixelSize: 26
                                font.weight: Font.ExtraBold
                            }
                            Row {
                                spacing: 7
                                Text {
                                    anchors.verticalCenter: parent.verticalCenter
                                    text: languageCard.modelData.lead
                                    color: Theme.secondary
                                    font.family: languageCard.modelData.font
                                    font.pixelSize: 14
                                    font.weight: Font.DemiBold
                                }
                                Rectangle {
                                    width: sampleFormat.implicitWidth + 16
                                    height: 24
                                    radius: 8
                                    color: Theme.kindTint("image")
                                    Text {
                                        id: sampleFormat
                                        anchors.centerIn: parent
                                        text: "JPEG"
                                        color: Theme.cobaltText
                                        font.family: Theme.latinFont
                                        font.pixelSize: 13
                                        font.weight: Font.Bold
                                    }
                                }
                            }
                        }
                        Rectangle {
                            anchors.right: parent.right
                            anchors.top: parent.top
                            anchors.margins: 16
                            width: 24
                            height: 24
                            radius: 12
                            visible: languageCard.selected
                            color: Theme.cobalt
                            Image {
                                anchors.centerIn: parent
                                width: 13
                                height: 13
                                sourceSize: Qt.size(13, 13)
                                source: "image://icons/check/ffffff/3.4"
                            }
                        }
                        HoverHandler { cursorShape: Qt.PointingHandCursor }
                        TapHandler { onTapped: languageCard.choose() }
                        Accessible.role: Accessible.RadioButton
                        Accessible.name: modelData.name
                        Accessible.checked: selected
                        Accessible.onPressAction: choose()
                    }
                }
            }
        }

        // ── 2 how it works ───────────────────────────────────────────────

        Page {
            index: 1
            Title { text: guide.tr("welcome_how_title") }
            Lead { text: guide.tr("welcome_how_lead") }

            RowLayout {
                Layout.fillWidth: true
                Layout.topMargin: guide.compact ? 22 : 34
                spacing: guide.compact ? 22 : 34

                ColumnLayout {
                    Layout.preferredWidth: guide.compact ? 230 : 290
                    Layout.maximumWidth: Layout.preferredWidth
                    spacing: 18
                    Repeater {
                        model: 3
                        Rectangle {
                            id: stepRow
                            required property int index
                            readonly property bool current: demo.step === index && !demo.done
                            readonly property bool passed: demo.step > index || demo.done
                            Layout.fillWidth: true
                            implicitHeight: stepText.implicitHeight + 24
                            radius: 16
                            // Clear card colour, not "transparent" (clear black), which fades through grey.
                            color: current ? Theme.card : (stepHover.hovered ? Theme.hoverFill : Qt.rgba(Theme.card.r, Theme.card.g, Theme.card.b, 0))
                            border.width: 1
                            border.color: current ? Theme.cardLine : "transparent"
                            activeFocusOnTab: true
                            Behavior on color { ColorAnimation { duration: Theme.reduceMotion ? 0 : 200 } }
                            Keys.onSpacePressed: demo.goTo(index)
                            // One step leads to the next.
                            Image {
                                visible: stepRow.index < 2
                                x: 18
                                y: stepRow.height + 1
                                width: 16
                                height: 16
                                sourceSize: Qt.size(16, 16)
                                source: "image://icons/arrow-down/" + Theme.hex(stepRow.passed ? Theme.cobaltText : Theme.muted) + "/2.6"
                            }
                            Rectangle {
                                id: stepNumber
                                x: 14
                                y: 13
                                width: 24
                                height: 24
                                radius: 12
                                color: stepRow.passed ? "#0F8F7E" : (stepRow.current ? Theme.cobalt : Theme.track)
                                Image {
                                    anchors.centerIn: parent
                                    visible: stepRow.passed
                                    width: 13
                                    height: 13
                                    sourceSize: Qt.size(13, 13)
                                    source: "image://icons/check/ffffff/3.4"
                                }
                                Text {
                                    anchors.centerIn: parent
                                    visible: !stepRow.passed
                                    text: stepRow.index + 1
                                    color: stepRow.current ? "#FFFFFF" : Theme.secondary
                                    font.family: Theme.latinFont
                                    font.pixelSize: 13
                                    font.weight: Font.Bold
                                }
                            }
                            Column {
                                id: stepText
                                anchors.left: stepNumber.right
                                anchors.leftMargin: 12
                                anchors.right: parent.right
                                anchors.rightMargin: 14
                                y: 13
                                spacing: 4
                                Text {
                                    width: parent.width
                                    text: guide.tr("welcome_step" + (stepRow.index + 1))
                                    color: Theme.text
                                    font.family: Theme.font
                                    font.pixelSize: 16
                                    font.weight: Font.Bold
                                    wrapMode: Text.WordWrap
                                }
                                Text {
                                    width: parent.width
                                    text: guide.tr("welcome_step" + (stepRow.index + 1) + "_desc")
                                    color: Theme.secondary
                                    font.family: Theme.font
                                    font.pixelSize: 13
                                    font.weight: Font.Medium
                                    lineHeight: 1.2
                                    wrapMode: Text.WordWrap
                                }
                            }
                            HoverHandler { id: stepHover; cursorShape: Qt.PointingHandCursor }
                            TapHandler { onTapped: demo.goTo(stepRow.index) }
                            Accessible.role: Accessible.Button
                            Accessible.name: guide.tr("welcome_step" + (index + 1)) + ". " + guide.tr("welcome_step" + (index + 1) + "_desc")
                            Accessible.onPressAction: demo.goTo(index)
                        }
                    }
                }

                WelcomeDemo {
                    id: demo
                    objectName: "welcomeDemo"
                    Layout.fillWidth: true
                    Layout.preferredHeight: guide.compact ? 290 : 354
                }
            }
        }

        // ── 3 what it does ───────────────────────────────────────────────

        Page {
            index: 2
            Title { text: guide.tr("welcome_can_title") }
            Lead { text: guide.tr("welcome_can_lead") }

            GridLayout {
                Layout.fillWidth: true
                Layout.topMargin: guide.compact ? 22 : 34
                columns: 3
                uniformCellWidths: true
                uniformCellHeights: true
                rowSpacing: 14
                columnSpacing: 14
                Repeater {
                    model: [
                        { "key": "photos", "icon": "image", "tone": "image", "from": "HEIC", "to": "JPEG" },
                        { "key": "video", "icon": "film", "tone": "video", "from": "MOV", "to": "MP4" },
                        { "key": "audio", "icon": "audio-lines", "tone": "audio", "from": "FLAC", "to": "MP3" },
                        { "key": "docs", "icon": "file-text", "tone": "document", "from": "Word", "to": "PDF" },
                        { "key": "small", "icon": "shrink", "tone": "spreadsheet", "from": "5 MB", "to": "200 KB" },
                        { "key": "text", "icon": "scan-text", "tone": "pdf", "from": guide.tr("welcome_can_text_from"), "to": guide.tr("welcome_can_text_to") }
                    ]
                    Rectangle {
                        id: tile
                        required property var modelData
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        implicitHeight: tileText.implicitHeight + (guide.compact ? 32 : 40)
                        radius: 18
                        color: Theme.card
                        border.width: 1
                        border.color: Theme.cardLine
                        Column {
                            id: tileText
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.margins: guide.compact ? 16 : 20
                            anchors.top: parent.top
                            spacing: guide.compact ? 8 : 11
                            Row {
                                spacing: 10
                                Image {
                                    anchors.verticalCenter: parent.verticalCenter
                                    width: 20
                                    height: 20
                                    sourceSize: Qt.size(20, 20)
                                    source: "image://icons/" + tile.modelData.icon + "/" + Theme.hex(Theme.kindColor(tile.modelData.tone)) + "/2.2"
                                }
                                Text {
                                    anchors.verticalCenter: parent.verticalCenter
                                    text: guide.tr("welcome_can_" + tile.modelData.key)
                                    color: Theme.text
                                    font.family: Theme.font
                                    font.pixelSize: 15
                                    font.weight: Font.Bold
                                }
                            }
                            // The product's own sentence, at its shortest: from → to.
                            Row {
                                spacing: 9
                                Text {
                                    anchors.verticalCenter: parent.verticalCenter
                                    text: tile.modelData.from
                                    color: Theme.muted
                                    font.family: Theme.fontFor(text)
                                    font.pixelSize: guide.compact ? 18 : 21
                                    font.weight: Font.Bold
                                }
                                Image {
                                    anchors.verticalCenter: parent.verticalCenter
                                    width: 16
                                    height: 16
                                    sourceSize: Qt.size(16, 16)
                                    source: "image://icons/arrow-right/" + Theme.hex(Theme.muted) + "/2.4"
                                }
                                Rectangle {
                                    width: tileTo.implicitWidth + 20
                                    height: guide.compact ? 30 : 34
                                    radius: 10
                                    color: Theme.kindTint(tile.modelData.tone)
                                    Text {
                                        id: tileTo
                                        anchors.centerIn: parent
                                        text: tile.modelData.to
                                        color: Theme.kindColor(tile.modelData.tone)
                                        font.family: Theme.fontFor(text)
                                        font.pixelSize: guide.compact ? 18 : 21
                                        font.weight: Font.Bold
                                    }
                                }
                            }
                            Text {
                                width: parent.width
                                text: guide.tr("welcome_can_" + tile.modelData.key + "_desc")
                                color: Theme.secondary
                                font.family: Theme.font
                                font.pixelSize: 13
                                font.weight: Font.Medium
                                lineHeight: 1.25
                                wrapMode: Text.WordWrap
                            }
                        }
                    }
                }
            }
            Lead {
                Layout.topMargin: guide.compact ? 18 : 26
                font.pixelSize: 14
                text: guide.tr("welcome_can_more")
            }
        }

        // ── 4 first settings ─────────────────────────────────────────────

        Page {
            index: 3
            Title { text: guide.tr("welcome_set_title") }
            Lead { text: guide.tr("welcome_set_lead") }

            Rectangle {
                Layout.alignment: Qt.AlignHCenter
                Layout.topMargin: guide.compact ? 20 : 32
                Layout.preferredWidth: Math.min(680, stageArea.width)
                implicitHeight: settingsColumn.implicitHeight
                radius: 18
                color: Theme.card
                border.width: 1
                border.color: Theme.cardLine

                ColumnLayout {
                    id: settingsColumn
                    anchors.left: parent.left
                    anchors.right: parent.right
                    spacing: 0

                    SetRow {
                        divider: false
                        title: guide.tr("welcome_set_photos")
                        description: guide.tr("welcome_set_photos_desc")
                        Segmented {
                            id: photoFormat
                            property int revision: 0
                            current: (revision, jobController.defaultFormat("image"))
                            options: [
                                { "key": "JPEG", "label": "JPEG" },
                                { "key": "PNG", "label": "PNG" },
                                { "key": "WebP", "label": "WebP" }
                            ]
                            onActivated: function(key) { jobController.setDefaultFormat("image", key) }
                            Connections {
                                target: jobController
                                function onPreferencesChanged() { photoFormat.revision++ }
                            }
                        }
                    }
                    SetRow {
                        title: guide.tr("save_location")
                        description: jobController.hasCustomDestination ? jobController.destinationPath
                                                                        : guide.tr("save_location_desc")
                        Segmented {
                            current: jobController.hasCustomDestination ? "folder" : "same"
                            options: [
                                { "key": "same", "label": guide.tr("next_to_original") },
                                { "key": "folder", "label": guide.tr("welcome_set_folder") }
                            ]
                            onActivated: function(key) {
                                if (key === "same")
                                    jobController.resetDestination()
                                else
                                    folderDialog.open()
                            }
                        }
                    }
                    SetRow {
                        title: guide.tr("set_appearance")
                        Segmented {
                            current: appSettings.appearance
                            options: [
                                { "key": "system", "label": guide.tr("appearance_system") },
                                { "key": "light", "label": guide.tr("appearance_light") },
                                { "key": "dark", "label": guide.tr("appearance_dark") }
                            ]
                            onActivated: function(key) { appSettings.setAppearance(key) }
                        }
                    }
                    SetRow {
                        visible: integrations.finderActionAvailable
                        title: guide.tr("welcome_set_finder")
                        description: integrations.lastError.length > 0 ? integrations.lastError
                                                                       : guide.tr("welcome_set_finder_desc")
                        Toggle {
                            id: finderToggle
                            checked: integrations.finderActionsInstalled
                            onToggled: {
                                if (checked)
                                    integrations.installFinderActions()
                                else
                                    integrations.removeFinderActions()
                                checked = Qt.binding(() => integrations.finderActionsInstalled)
                            }
                            Accessible.name: guide.tr("welcome_set_finder")
                        }
                    }
                }
            }
        }
    }

    component SetRow: Item {
        id: setRow
        property string title: ""
        property string description: ""
        property bool divider: true
        default property alias trailing: trailingRow.data
        Layout.fillWidth: true
        implicitHeight: Math.max(guide.compact ? 58 : 66, setLabels.implicitHeight + 22)
        Rectangle {
            visible: setRow.divider
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.leftMargin: 20
            height: 1
            color: Theme.hairline
        }
        Column {
            id: setLabels
            anchors.left: parent.left
            anchors.leftMargin: 20
            anchors.right: trailingRow.left
            anchors.rightMargin: 16
            anchors.verticalCenter: parent.verticalCenter
            spacing: 3
            Text {
                width: parent.width
                text: setRow.title
                color: Theme.text
                font.family: Theme.font
                font.pixelSize: 15
                font.weight: Font.Bold
                wrapMode: Text.WordWrap
            }
            Text {
                width: parent.width
                visible: text.length > 0
                text: setRow.description
                color: Theme.secondary
                font.family: Theme.fontFor(text)
                font.pixelSize: 13
                font.weight: Font.Medium
                wrapMode: Text.WordWrap
                maximumLineCount: 2
                elide: Text.ElideRight
            }
        }
        Row {
            id: trailingRow
            anchors.right: parent.right
            anchors.rightMargin: 18
            anchors.verticalCenter: parent.verticalCenter
        }
    }

    // ── bottom bar ───────────────────────────────────────────────────────

    WButton {
        anchors.right: parent.right
        anchors.rightMargin: 16
        y: 10
        kind: "ghost"
        fontSize: 14
        visible: guide.page < guide.pageCount - 1
        text: guide.tr("welcome_skip")
        onClicked: guide.finish()
    }

    Item {
        id: footer
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.leftMargin: 28
        anchors.rightMargin: 28
        anchors.bottomMargin: guide.compact ? 20 : 28
        height: 48

        WButton {
            anchors.left: parent.left
            anchors.verticalCenter: parent.verticalCenter
            kind: "ghost"
            fontSize: 15
            implicitHeight: 44
            visible: guide.page > 0
            text: guide.tr("welcome_back")
            onClicked: guide.go(-1)
        }

        Row {
            anchors.centerIn: parent
            spacing: 8
            visible: footer.width > 860 || guide.page < guide.pageCount - 1
            Repeater {
                model: guide.pageCount
                Rectangle {
                    required property int index
                    anchors.verticalCenter: parent.verticalCenter
                    width: index === guide.page ? 22 : 8
                    height: 8
                    radius: 4
                    color: index === guide.page ? Theme.cobaltText : Theme.kindLine("neutral")
                    Behavior on width { NumberAnimation { duration: Theme.reduceMotion ? 0 : 200; easing.type: Easing.OutCubic } }
                }
            }
            Accessible.role: Accessible.StaticText
            Accessible.name: (guide.page + 1) + " / " + guide.pageCount
        }

        Row {
            anchors.right: parent.right
            anchors.verticalCenter: parent.verticalCenter
            spacing: 10
            WButton {
                visible: guide.page === guide.pageCount - 1
                fontSize: 15
                implicitHeight: 44
                implicitWidth: contentItem.children[0].implicitWidth + 40
                text: guide.tr("welcome_try")
                onClicked: {
                    welcomeGuide.trySamples()
                    guide.finish()
                }
            }
            WButton {
                kind: "primary"
                fontSize: 15
                implicitHeight: 44
                implicitWidth: Math.max(120, contentItem.children[0].implicitWidth + 48)
                text: guide.tr(guide.page === guide.pageCount - 1 ? "welcome_start" : "welcome_next") + (guide.page === guide.pageCount - 1 ? "" : "  →")
                onClicked: guide.go(1)
            }
        }
    }
}
