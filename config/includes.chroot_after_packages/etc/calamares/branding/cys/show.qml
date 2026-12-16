import QtQuick 2.0
import calamares.slideshow 1.0

Presentation {
    id: presentation

    function onActivate() { presentation.currentSlide = 0 }
    function onLeave() { }

    Timer {
        interval: 12000
        running: presentation.activatedInCalamares
        repeat: true
        onTriggered: presentation.goToNextSlide()
    }

    Rectangle { anchors.fill: parent; color: "#101228"; z: -1 }

    component Tip: Slide {
        property string heading
        property string body
        Column {
            anchors.centerIn: parent
            width: parent.width * 0.75
            spacing: 18
            Image { source: "logo.png"; width: 96; height: 96; anchors.horizontalCenter: parent.horizontalCenter }
            Text { text: heading; color: "#ffffff"; font.pixelSize: 26; font.bold: true; width: parent.width; wrapMode: Text.WordWrap; horizontalAlignment: Text.AlignHCenter }
            Text { text: body; color: "#c9c9e6"; font.pixelSize: 16; width: parent.width; wrapMode: Text.WordWrap; horizontalAlignment: Text.AlignHCenter }
        }
    }

    Tip { heading: "Your disk is being encrypted"; body: "You will type your passphrase each time the computer starts. Without it, nobody can read your files." }
    Tip { heading: "Cys remembers your files"; body: "It keeps earlier versions every hour, so you can bring back a file you changed or lost. Open File Time Machine to look." }
    Tip { heading: "Updates can be undone"; body: "If an update causes trouble, choose Go back to before an update when the computer starts." }
    Tip { heading: "Keep a copy somewhere else"; body: "Earlier versions live on this disk. Back up to a USB drive too, and unplug it afterwards." }
}
