import QtQuick
import QtQuick.Effects
import "."

// A small Wemute window to try the three steps on, at the reader's own pace. Whatever
// glows can be clicked: the photos (or drag them in), the blue word, the button.
// Continue does the same thing for them.
Item {
    id: demo
    // 0 photos wait · 1 the sentence · 2 its menu is open · 3 format picked · 4 converting · 5 done
    property int stage: 0
    property string format: "WebP"
    // The step the reader is on: 0 drop, 1 the sentence, 2 convert.
    readonly property int step: stage === 0 ? 0 : (stage < 3 ? 1 : 2)
    readonly property bool done: stage === 5

    readonly property var photos: ["fjord", "oranges", "cat"]
    readonly property bool narrow: width < 460
    readonly property int cardSize: Math.min(narrow ? 88 : 112, (width - 72) / 3 - 12)
    readonly property int move: Theme.reduceMotion ? 0 : 520

    function goTo(step) {
        autoPick.stop()
        converting.stop()
        if (step < 2)
            format = "WebP"
        else if (stage < 2)
            format = "JPEG"
        stage = [0, 1, 3][step]
    }
    function drop() { if (stage === 0) stage = 1 }
    function pick(name) {
        autoPick.stop()
        format = name
        stage = 3
    }
    function convert() {
        if (stage !== 3)
            return
        stage = 4
        converting.restart()
    }
    // Continue: one step on. False when there is nothing left to show here.
    function advance() {
        if (stage === 0)
            drop()
        else if (stage === 1) {
            // Open the menu first, so it is clear where the format came from.
            stage = 2
            autoPick.restart()
        } else if (stage === 2)
            pick("JPEG")
        else if (stage === 3)
            convert()
        else if (stage === 4) {
            converting.stop()
            stage = 5
        } else
            return false
        return true
    }

    Timer { id: autoPick; interval: Theme.reduceMotion ? 500 : 850; onTriggered: demo.pick("JPEG") }
    Timer { id: converting; interval: Theme.reduceMotion ? 300 : 1100; onTriggered: demo.stage = 5 }

    function guideText(key) {
        i18n.language
        return i18n.t(key)
    }

    // Says "this one": a ring that breathes out from the thing to click.
    component Beacon: Rectangle {
        id: beacon
        property bool active: false
        property real grow: 0
        anchors.fill: parent
        anchors.margins: -3 - 7 * grow
        radius: 12 + 3 + 7 * grow
        color: "transparent"
        border.width: 2.5
        border.color: Theme.cobaltText
        opacity: active ? 0.75 * (1 - grow) : 0
        visible: active
        NumberAnimation on grow {
            running: beacon.active && !Theme.reduceMotion
            loops: Animation.Infinite
            from: 0
            to: 1
            duration: 1300
            easing.type: Easing.OutCubic
        }
    }
    component Words: Text {
        property bool quiet: false
        anchors.verticalCenter: parent ? parent.verticalCenter : undefined
        color: quiet ? Theme.muted : Theme.text
        font.family: Theme.font
        font.pixelSize: demo.narrow ? 17 : 21
        font.weight: Font.Bold
    }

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
        anchors.bottomMargin: 24
        radius: 22
        color: Theme.dark ? "#151B2B" : "#F8FAFF"
        border.width: 1
        border.color: Theme.dark ? Theme.panelLine : Theme.cardLine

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
            id: dropZone
            anchors.fill: parent
            anchors.margins: 16
            anchors.topMargin: 36
            radius: 16
            color: Theme.kindTint("image")
            border.width: 1.5
            border.color: Theme.kindLine("image")
            visible: opacity > 0
            opacity: demo.stage === 0 ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: demo.move / 2 } }
            HoverHandler { cursorShape: Qt.PointingHandCursor }
            TapHandler { enabled: demo.stage === 0; onTapped: demo.drop() }
            Column {
                anchors.horizontalCenter: parent.horizontalCenter
                y: parent.height * (demo.narrow ? 0.1 : 0.14)
                spacing: demo.narrow ? 6 : 10
                Image {
                    anchors.horizontalCenter: parent.horizontalCenter
                    width: demo.narrow ? 24 : 32
                    height: width
                    sourceSize: Qt.size(32, 32)
                    source: "image://icons/download/" + Theme.hex(Theme.cobaltText) + "/2.2"
                }
                Text {
                    text: demo.guideText("ice_drop_title")
                    color: Theme.text
                    font.family: Theme.font
                    font.pixelSize: demo.narrow ? 18 : 22
                    font.weight: Font.ExtraBold
                }
            }
        }

        // Steps 2 and 3: the sentence.
        Row {
            id: sentence
            x: 24
            y: 38
            z: 3
            spacing: 8
            visible: opacity > 0
            opacity: demo.stage === 0 ? 0 : 1
            Behavior on opacity { NumberAnimation { duration: demo.move } }
            Words { text: demo.guideText("sentence_lead"); quiet: true }
            Words { text: demo.guideText("welcome_demo_count") }
            Words { text: demo.guideText("sentence_to"); quiet: true }
            Rectangle {
                id: pill
                objectName: "demoPill"
                readonly property bool live: demo.stage >= 1 && demo.stage <= 3
                anchors.verticalCenter: parent.verticalCenter
                width: pillText.implicitWidth + 40
                height: demo.narrow ? 32 : 38
                radius: 12
                color: pillHover.hovered && live ? Theme.pillHover : Theme.pill
                border.width: demo.step === 1 ? 2 : 1
                border.color: demo.step === 1 ? Theme.cobaltText : Theme.kindLine("image")
                Behavior on width { NumberAnimation { duration: demo.move / 3; easing.type: Easing.OutCubic } }
                Beacon { active: demo.stage === 1 }
                Text {
                    id: pillText
                    x: 12
                    anchors.verticalCenter: parent.verticalCenter
                    text: demo.format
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
                HoverHandler { id: pillHover; cursorShape: pill.live ? Qt.PointingHandCursor : Qt.ArrowCursor }
                TapHandler {
                    enabled: pill.live
                    onTapped: {
                        autoPick.stop()
                        demo.stage = demo.stage === 2 ? 1 : 2
                    }
                }
                Accessible.role: Accessible.Button
                Accessible.name: demo.format
                Accessible.onPressAction: if (live) demo.stage = 2
            }
        }

        // Step 3: the button.
        Rectangle {
            id: action
            objectName: "demoButton"
            readonly property bool live: demo.stage === 3
            anchors.right: parent.right
            anchors.rightMargin: 18
            anchors.bottom: parent.bottom
            anchors.bottomMargin: 14
            z: 2
            width: actionText.implicitWidth + 34
            height: 36
            radius: 12
            visible: opacity > 0
            opacity: demo.stage === 0 || demo.done ? 0 : (demo.stage < 3 ? 0.4 : (demo.stage === 4 ? 0.6 : 1))
            scale: demo.stage === 4 ? 0.96 : 1
            Behavior on opacity { NumberAnimation { duration: demo.move / 2 } }
            Behavior on scale { NumberAnimation { duration: 160 } }
            gradient: Gradient {
                GradientStop { position: 0; color: actionHover.hovered && action.live ? "#4D6AFF" : Theme.gradientTop }
                GradientStop { position: 1; color: Theme.gradientBottom }
            }
            Beacon { active: action.live }
            Text {
                id: actionText
                anchors.centerIn: parent
                text: demo.guideText("start_convert")
                color: "#FFFFFF"
                font.family: Theme.font
                font.pixelSize: 14
                font.weight: Font.Bold
            }
            HoverHandler { id: actionHover; cursorShape: action.live ? Qt.PointingHandCursor : Qt.ArrowCursor }
            TapHandler { enabled: action.live; onTapped: demo.convert() }
            Accessible.role: Accessible.Button
            Accessible.name: actionText.text
            Accessible.onPressAction: demo.convert()
        }
        // Then what it did.
        Rectangle {
            x: 24
            anchors.verticalCenter: action.verticalCenter
            width: parent.width * 0.42
            height: 6
            radius: 3
            color: Theme.track
            opacity: demo.stage === 4 ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: demo.move / 3 } }
            Rectangle {
                height: parent.height
                radius: 3
                color: Theme.cobaltText
                width: demo.stage >= 4 ? parent.width : 0
                Behavior on width { enabled: demo.stage === 4; NumberAnimation { duration: converting.interval } }
            }
        }
        Text {
            x: 24
            anchors.verticalCenter: action.verticalCenter
            text: demo.guideText("welcome_demo_done")
            color: Theme.teal
            font.family: Theme.font
            font.pixelSize: 15
            font.weight: Font.Bold
            opacity: demo.done ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: demo.move } }
        }
    }

    // The photos: held at the edge of the window, then lined up inside it.
    Item {
        id: photoLayer
        objectName: "demoPhotos"
        anchors.fill: parent
        property real dragX: 0
        property real dragY: 0
        readonly property bool waiting: demo.stage === 0

        Repeater {
            model: demo.photos
            Item {
                id: photo
                required property string modelData
                required property int index
                readonly property real slot: (frame.width - demo.cardSize * 3) / 4
                readonly property real fanX: frame.width / 2 - width / 2 + (index - 1) * demo.cardSize * 0.62
                readonly property real fanY: demo.height - height - (index === 1 ? 12 : 0)
                width: demo.cardSize
                height: demo.cardSize + 24
                z: photoLayer.waiting && index === 1 ? 1 : 0
                x: photoLayer.waiting ? fanX + photoLayer.dragX : slot + index * (demo.cardSize + slot)
                y: photoLayer.waiting ? fanY + photoLayer.dragY - (photoHover.hovered ? 8 : 0) : frame.height - height - 62
                rotation: photoLayer.waiting ? [-9, 0, 9][index] : [-3, 1.5, -1.5][index]
                Behavior on x { enabled: !dropDrag.active; NumberAnimation { duration: demo.move + photo.index * 90; easing.type: Easing.OutCubic } }
                Behavior on y { enabled: !dropDrag.active; NumberAnimation { duration: demo.move + photo.index * 90; easing.type: Easing.OutCubic } }
                Behavior on rotation { NumberAnimation { duration: demo.move } }

                RectangularShadow {
                    anchors.fill: card
                    offset.y: 10
                    blur: 20
                    spread: -10
                    radius: 14
                    color: Theme.cardShadow
                }
                Beacon { active: photoLayer.waiting && photo.index === 1 && !dropDrag.active }
                Rectangle {
                    id: card
                    anchors.fill: parent
                    radius: 14
                    color: Theme.card
                    border.width: 1
                    border.color: Theme.cardLine
                    antialiasing: true
                    Image {
                        x: 6
                        y: 6
                        width: parent.width - 12
                        height: width
                        sourceSize: Qt.size(240, 240)
                        source: "../assets/samples/" + photo.modelData + ".png"
                        smooth: true
                        mipmap: true
                        antialiasing: true
                    }
                    Text {
                        anchors.horizontalCenter: parent.horizontalCenter
                        anchors.bottom: parent.bottom
                        anchors.bottomMargin: 4
                        text: demo.done ? ({ "JPEG": ".jpg", "PNG": ".png", "WebP": ".webp" })[demo.format] : ".heic"
                        color: demo.done ? Theme.teal : Theme.secondary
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
                    scale: demo.done ? 1 : 0
                    Behavior on scale { NumberAnimation { duration: demo.done ? demo.move / 2 + photo.index * 130 : 0; easing.type: Easing.OutBack } }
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

        // Click the photos or drag them up: both drop them in.
        Item {
            id: photoHandle
            visible: photoLayer.waiting
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.bottom: parent.bottom
            width: demo.cardSize * 2.3
            height: demo.cardSize + 36
            HoverHandler { id: photoHover; cursorShape: dropDrag.active ? Qt.ClosedHandCursor : Qt.OpenHandCursor }
            TapHandler { onTapped: demo.drop() }
            DragHandler {
                id: dropDrag
                target: null
                onActiveTranslationChanged: {
                    if (!active)
                        return
                    photoLayer.dragX = activeTranslation.x
                    photoLayer.dragY = activeTranslation.y
                }
                onActiveChanged: {
                    if (active)
                        return
                    if (photoLayer.dragY < -24)
                        demo.drop()
                    photoLayer.dragX = 0
                    photoLayer.dragY = 0
                }
            }
            Accessible.role: Accessible.Button
            Accessible.name: demo.guideText("welcome_step1")
            Accessible.onPressAction: demo.drop()
        }
    }

    // Step 2: the open format menu, over the photos.
    Rectangle {
        id: menu
        objectName: "demoMenu"
        x: Math.min(frame.width - width - 14, sentence.x + pill.x)
        y: sentence.y + sentence.height + 6
        z: 5
        width: 132
        height: menuColumn.height + 12
        radius: 14
        color: Theme.menu
        border.width: 1
        border.color: Theme.menuLine
        visible: opacity > 0
        enabled: demo.stage === 2
        opacity: demo.stage === 2 ? 1 : 0
        scale: demo.stage === 2 ? 1 : 0.96
        transformOrigin: Item.TopLeft
        Behavior on opacity { NumberAnimation { duration: demo.move / 4 } }
        Behavior on scale { NumberAnimation { duration: demo.move / 3; easing.type: Easing.OutCubic } }
        Column {
            id: menuColumn
            x: 6
            y: 6
            width: parent.width - 12
            Repeater {
                model: ["JPEG", "PNG", "WebP"]
                Rectangle {
                    id: choice
                    required property string modelData
                    width: menuColumn.width
                    height: 30
                    radius: 9
                    color: choiceHover.hovered || (modelData === "JPEG" && autoPick.running) ? Theme.kindTint("image") : "transparent"
                    Text {
                        x: 12
                        anchors.verticalCenter: parent.verticalCenter
                        text: choice.modelData
                        color: choice.modelData === demo.format ? Theme.cobaltText : Theme.text
                        font.family: Theme.latinFont
                        font.pixelSize: 14
                        font.weight: Font.Bold
                    }
                    HoverHandler { id: choiceHover; cursorShape: Qt.PointingHandCursor }
                    TapHandler { onTapped: demo.pick(choice.modelData) }
                    Accessible.role: Accessible.MenuItem
                    Accessible.name: modelData
                    Accessible.onPressAction: demo.pick(modelData)
                }
            }
        }
    }
}
