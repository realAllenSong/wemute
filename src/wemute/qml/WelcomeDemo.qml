import QtQuick
import QtQuick.Effects
import "."

// A small Wemute window that plays one conversion in three steps: photos land, the
// sentence's format is changed to JPEG, the photos come out converted.
Item {
    id: demo
    property bool playing: false
    property int step: 0
    // Picked by hand: stay on that step.
    property bool held: false
    // Step 2: the menu is open first, then JPEG is chosen. Step 3: running, then done.
    property bool settled: false

    readonly property var photos: ["fjord", "oranges", "cat"]
    readonly property bool narrow: width < 460
    readonly property int cardSize: Math.min(narrow ? 92 : 116, (width - 72) / 3 - 12)

    function show(next) {
        step = next
        settled = Theme.reduceMotion
        settle.restart()
    }
    function restart() {
        held = false
        show(0)
    }
    function hold(index) {
        held = true
        show(index)
    }

    Timer { id: settle; interval: demo.step === 0 ? 100 : 1500; onTriggered: demo.settled = true }
    Timer {
        id: advance
        interval: demo.step === 0 ? 2600 : 3600
        repeat: true
        running: demo.playing && !demo.held
        onTriggered: demo.show((demo.step + 1) % 3)
    }

    Accessible.role: Accessible.Animation
    Accessible.name: i18n.t("welcome_how_title")

    RectangularShadow {
        anchors.fill: frame
        offset.y: 24
        blur: 50
        spread: -26
        radius: frame.radius
        color: Theme.panelShadow
    }
    Rectangle {
        id: frame
        anchors.fill: parent
        radius: 22
        color: Theme.dark ? "#151B2B" : "#F8FAFF"
        border.width: 1
        border.color: Theme.dark ? Theme.panelLine : Theme.cardLine
        clip: true

        Row {
            x: 16
            y: 14
            spacing: 6
            Repeater {
                model: 3
                Rectangle { width: 9; height: 9; radius: 4.5; color: Theme.kindLine("neutral") }
            }
        }

        // Step 1: where files land.
        Rectangle {
            anchors.fill: parent
            anchors.margins: 16
            anchors.topMargin: 36
            radius: 16
            color: Theme.kindTint("image")
            border.width: 1.5
            border.color: Theme.kindLine("image")
            opacity: demo.step === 0 ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: 200 } }
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                y: parent.height * 0.14
                text: guideText("ice_drop_title")
                color: Theme.text
                font.family: Theme.font
                font.pixelSize: demo.narrow ? 18 : 22
                font.weight: Font.ExtraBold
            }
        }

        // Steps 2 and 3: the sentence.
        Row {
            id: sentence
            x: 24
            y: 38
            spacing: 8
            opacity: demo.step === 0 ? 0 : 1
            Behavior on opacity { NumberAnimation { duration: 220 } }
            Words { text: guideText("sentence_lead"); quiet: true }
            Words { text: guideText("welcome_demo_count") }
            Words { text: guideText("sentence_to"); quiet: true }
            Rectangle {
                id: pill
                anchors.verticalCenter: parent.verticalCenter
                readonly property bool jpg: demo.step === 2 || demo.settled
                width: pillText.implicitWidth + 40
                height: demo.narrow ? 32 : 38
                radius: 12
                color: Theme.pill
                border.width: demo.step === 1 ? 2 : 1
                border.color: demo.step === 1 ? Theme.cobaltText : Theme.kindLine("image")
                Text {
                    id: pillText
                    x: 12
                    anchors.verticalCenter: parent.verticalCenter
                    text: pill.jpg ? "JPEG" : "WebP"
                    color: Theme.cobaltText
                    font.family: Theme.latinFont
                    font.pixelSize: demo.narrow ? 17 : 21
                    font.weight: Font.Bold
                }
                Image {
                    anchors.right: parent.right
                    anchors.rightMargin: 9
                    anchors.verticalCenter: parent.verticalCenter
                    width: 12
                    height: 12
                    sourceSize: Qt.size(12, 12)
                    source: "image://icons/chevron-down/" + Theme.hex(Theme.cobaltText) + "/3"
                }
            }
        }

        // The photos: scattered as they land, then lined up.
        Repeater {
            model: demo.photos
            Item {
                id: photo
                required property string modelData
                required property int index
                readonly property bool landed: demo.step > 0 || demo.settled
                readonly property real slot: (frame.width - demo.cardSize * 3) / 4
                width: demo.cardSize
                height: demo.cardSize + 26
                x: slot + index * (demo.cardSize + slot) + (landed ? 0 : 60)
                y: landed ? (demo.step === 0 ? frame.height * 0.36 : frame.height - height - 60) : -height
                rotation: Theme.reduceMotion ? 0 : (landed ? [-4, 2, -2][index] : 14)
                Behavior on x { NumberAnimation { duration: Theme.reduceMotion ? 0 : 520 + photo.index * 130; easing.type: Easing.OutCubic } }
                Behavior on y { NumberAnimation { duration: Theme.reduceMotion ? 0 : 520 + photo.index * 130; easing.type: Easing.OutBack; easing.overshoot: 0.8 } }
                Behavior on rotation { NumberAnimation { duration: Theme.reduceMotion ? 0 : 620 } }

                RectangularShadow {
                    anchors.fill: card
                    offset.y: 10
                    blur: 20
                    spread: -10
                    radius: 14
                    color: Theme.cardShadow
                }
                Rectangle {
                    id: card
                    anchors.fill: parent
                    radius: 14
                    color: Theme.card
                    border.width: 1
                    border.color: Theme.cardLine
                    Image {
                        x: 6
                        y: 6
                        width: parent.width - 12
                        height: width
                        sourceSize: Qt.size(240, 240)
                        source: "../assets/samples/" + photo.modelData + ".png"
                        smooth: true
                        mipmap: true
                    }
                    Text {
                        anchors.horizontalCenter: parent.horizontalCenter
                        anchors.bottom: parent.bottom
                        anchors.bottomMargin: 5
                        text: demo.step === 2 && demo.settled ? ".jpg" : ".heic"
                        color: demo.step === 2 && demo.settled ? Theme.teal : Theme.secondary
                        font.family: Theme.latinFont
                        font.pixelSize: 12
                        font.weight: Font.Bold
                    }
                }
                Rectangle {
                    anchors.right: parent.right
                    anchors.top: parent.top
                    anchors.margins: -6
                    width: 26
                    height: 26
                    radius: 13
                    color: "#0F8F7E"
                    scale: demo.step === 2 && demo.settled ? 1 : 0
                    Behavior on scale { NumberAnimation { duration: Theme.reduceMotion ? 0 : 260 + photo.index * 120; easing.type: Easing.OutBack } }
                    Image {
                        anchors.centerIn: parent
                        width: 14
                        height: 14
                        sourceSize: Qt.size(14, 14)
                        source: "image://icons/check/ffffff/3.4"
                    }
                }
            }
        }

        // Step 2: the open format menu.
        Rectangle {
            x: Math.min(frame.width - width - 14, sentence.x + pill.x)
            y: sentence.y + sentence.height + 6
            width: 128
            height: menuColumn.height + 12
            radius: 14
            color: Theme.menu
            border.width: 1
            border.color: Theme.menuLine
            visible: opacity > 0
            opacity: demo.step === 1 && (!demo.settled || Theme.reduceMotion) ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: 160 } }
            Column {
                id: menuColumn
                x: 6
                y: 6
                width: parent.width - 12
                Repeater {
                    model: ["WebP", "JPEG", "PNG"]
                    Rectangle {
                        required property string modelData
                        width: menuColumn.width
                        height: 30
                        radius: 9
                        color: modelData === "JPEG" ? Theme.kindTint("image") : "transparent"
                        Text {
                            x: 12
                            anchors.verticalCenter: parent.verticalCenter
                            text: parent.modelData
                            color: parent.modelData === "JPEG" ? Theme.cobaltText : Theme.text
                            font.family: Theme.latinFont
                            font.pixelSize: 14
                            font.weight: Font.Bold
                        }
                    }
                }
            }
        }

        // The button, then what it did.
        Rectangle {
            anchors.right: parent.right
            anchors.rightMargin: 18
            anchors.bottom: parent.bottom
            anchors.bottomMargin: 14
            width: actionText.implicitWidth + 34
            height: 34
            radius: 12
            opacity: demo.step === 0 ? 0 : 1
            scale: demo.step === 2 && !demo.settled && !Theme.reduceMotion ? 0.95 : 1
            Behavior on opacity { NumberAnimation { duration: 200 } }
            Behavior on scale { NumberAnimation { duration: 160 } }
            gradient: Gradient {
                GradientStop { position: 0; color: Theme.gradientTop }
                GradientStop { position: 1; color: Theme.gradientBottom }
            }
            Text {
                id: actionText
                anchors.centerIn: parent
                text: demo.step === 2 && demo.settled ? guideText("show_results") : guideText("start_convert")
                color: "#FFFFFF"
                font.family: Theme.font
                font.pixelSize: 14
                font.weight: Font.Bold
            }
        }
        Rectangle {
            anchors.left: parent.left
            anchors.leftMargin: 24
            anchors.bottom: parent.bottom
            anchors.bottomMargin: 28
            width: parent.width * 0.42
            height: 6
            radius: 3
            color: Theme.track
            opacity: demo.step === 2 && !demo.settled ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: 160 } }
            Rectangle {
                height: parent.height
                radius: 3
                color: Theme.cobaltText
                width: demo.step === 2 ? parent.width : 0
                Behavior on width { NumberAnimation { duration: demo.step === 2 ? 1400 : 0 } }
            }
        }
    }

    function guideText(key) {
        i18n.language
        return i18n.t(key)
    }

    component Words: Text {
        property bool quiet: false
        anchors.verticalCenter: parent ? parent.verticalCenter : undefined
        color: quiet ? Theme.muted : Theme.text
        font.family: Theme.font
        font.pixelSize: demo.narrow ? 17 : 21
        font.weight: Font.Bold
    }
}
