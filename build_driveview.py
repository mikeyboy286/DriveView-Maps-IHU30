#!/usr/bin/env python3
"""Reproducibly build the DriveView Maps IHU 3.0 experimental Homebrew package.

Upstream: mazzarin/sensus-apps, Stormbreaker 0.1.8, source commit
370647b8c5763929c8fd7bc2e430e129adef8295. This fork changes branding and
package identity, not the CarPlay/DIM/decoder implementation. GPL notices
and all corresponding source are included. No firmware is fetched or flashed.
"""
from pathlib import Path, PurePosixPath
import hashlib
import json
import os
import re
import struct
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parent
UPSTREAM = ROOT / "Stormbreaker-0.1.8.zip"
UPSTREAM_SHA = "8f330b8b1e04a97281ee3068637c1b81b76d28bcfe06129d6b0f7342554d1018"
APP_ID = "0x4F49D133"
NAME = "DriveView Maps"
EXE = "DriveViewMaps.exe"
VERSION = "0.1.1-beta"
VERSION_CODE = 2
PART = "4F49D133AA"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def update(path, old, new):
    src = path.read_text(encoding="utf-8")
    if old not in src:
        raise RuntimeError(f"Expected original branding absent: {path.name}: {old}")
    path.write_text(src.replace(old, new), encoding="utf-8")


# The icon generator stays in the corresponding source. A neutral dark gauge
# with an original blue navigation arrow, not the upstream axe artwork.
BRAND_ICON = '''def axe():
    side = AXE * FINE
    pic = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    d = ImageDraw.Draw(pic)
    def S(q): return round(q * side / 128)
    def box(a): return tuple(S(x) for x in a)
    d.arc(box((11, 12, 117, 118)), 143, 397, fill="#93a9be", width=S(5))
    d.arc(box((17, 18, 111, 112)), 143, 222, fill="#50d5ff", width=S(4))
    d.arc(box((17, 18, 111, 112)), 318, 397, fill="#50d5ff", width=S(4))
    for angle in (150, 180, 210, 330, 360, 390):
        a = math.radians(angle)
        pts = [(S(64+math.cos(a)*r), S(65+math.sin(a)*r)) for r in (42,49)]
        d.line(pts, fill="#c4d2e0", width=S(2))
    # A route/navigation pointer in the space between the gauges.
    d.polygon([tuple(map(S,p)) for p in ((65, 27),(89,92),(65,80),(40,92))], fill="#19a9e7")
    d.polygon([tuple(map(S,p)) for p in ((65,27),(65,80),(40,92))], fill="#b9efff")
    d.rounded_rectangle(box((53,102,75,106)), radius=S(2), fill="#50d5ff")
    return pic


'''


def dutch_menu(src):
    """Translate presentation only; keep the original QML state machine and native commands."""
    path = src / "qml/main.qml"
    qml = path.read_text(encoding="utf-8")
    original_commands = sorted(re.findall(r"\b(?:plane\.)?command\([^;}\n]*", qml))
    original_objects = set(re.findall(r'objectName:\s*"([^"]+)"', qml))
    # Each entry matches an entire original string literal, including status fragments.
    translations = {
        "The test cannot operate in your car. The app made no changes.": "Deze test werkt niet in jouw auto. De app heeft niets gewijzigd.",
        "A different app changed CarPlay in your car. Restart your head unit.": "Een andere app heeft CarPlay gewijzigd. Start Sensus opnieuw op.",
        "The test did not start. The app made no changes. To try again, restart your head unit.": "De test is niet gestart. Er is niets gewijzigd. Start Sensus opnieuw op om opnieuw te proberen.",
        "The app cannot change CarPlay now. Restart your head unit.": "CarPlay kan nu niet worden aangepast. Start Sensus opnieuw op.",
        "The test stopped, because your iPhone did not send a picture. Start the test again.": "De test is gestopt: je iPhone stuurde geen beeld. Start de test opnieuw.",
        "An older version of the test is in the memory. Restart your head unit.": "Een oudere testversie staat in het geheugen. Start Sensus opnieuw op.",
        "CarPlay in your car stopped. Restart your head unit.": "CarPlay is gestopt. Start Sensus opnieuw op.",
        "The app could not show the map from your iPhone. The map of your car is there again. Start the test again.": "De iPhone-kaart kon niet worden getoond. De Sensus-kaart is hersteld. Start de test opnieuw.",
        "The app did not find the map between your gauges. Make the map visible. Then try again.": "De kaart tussen de meters is niet gevonden. Maak de Sensus-kaart zichtbaar en probeer opnieuw.",
        "The app cannot use the driver display now. The map of your car is there again. Start the test again. If you see this text again, restart your head unit.": "Het bestuurdersdisplay is nu niet beschikbaar. De Sensus-kaart is hersteld. Probeer opnieuw. Herstart Sensus als dit terugkomt.",
        "The app cannot show the map of your car again. Restart your head unit.": "De Sensus-kaart kan niet worden hersteld. Start Sensus opnieuw op.",
        "The picture from your iPhone stopped after a change of the size. The app opened CarPlay again, and the picture came back. The test is complete.": "Het iPhone-beeld stopte na de formaatwijziging. CarPlay is opnieuw geopend en het beeld is terug. Test afgerond.",
        "Disconnect your iPhone. Then connect it again. CarPlay opens automatically.": "Koppel je iPhone los en sluit hem opnieuw aan. CarPlay opent automatisch.",
        "Connect your iPhone now. CarPlay opens automatically.": "Sluit je iPhone aan. CarPlay opent automatisch.",
        "Your answer is in the log: ": "Je antwoord staat in het logboek: ",
        "yes": "ja",
        "no": "nee",
        ". The test is complete.": ". Test afgerond.",
        "Size button: ": "Formaatknop: ",
        " Then find the button with two arrows in CarPlay, and tap it.": " Tik daarna op de knop met twee pijlen in CarPlay.",
        "The size button test is complete. Did you see a button with two arrows in CarPlay?": "De formaattest is afgerond. Zag je een knop met twee pijlen in CarPlay?",
        "Size button: your iPhone is ready. Tap Open CarPlay.": "Formaatknop: je iPhone is klaar. Tik op Open CarPlay.",
        "Resize test: ": "Formaattest: ",
        " Then open a list, for example in Music. Move the list up and down slowly for one minute.": " Open daarna een lijst, bijvoorbeeld in Muziek. Scrol langzaam een minuut lang omhoog en omlaag.",
        "The resize test is complete. Did CarPlay become smaller, and then larger again?": "De formaattest is afgerond. Werd CarPlay kleiner en daarna weer groter?",
        "Resize test: your iPhone is ready. To start the steps, tap Open CarPlay.": "Formaattest: je iPhone is klaar. Tik op Open CarPlay.",
        "Map test: ": "DIM-test: ",
        " Then look between your gauges.": " Kijk daarna tussen de meters.",
        "Map test: the app waits for the map from your iPhone.": "DIM-test: wachten op de kaart van je iPhone.",
        "Map test: your iPhone sent ": "DIM-test: je iPhone stuurde ",
        " map pictures. The app prepares the map.": " kaartbeelden. De kaart wordt voorbereid.",
        "The map from your iPhone is between your gauges. To show the map of your car again, tap Stop the map test.": "De iPhone-kaart staat tussen de meters. Tik op DIM-test stoppen om de Sensus-kaart te herstellen.",
        "The map test is complete. Did you see the map from your iPhone between your gauges?": "DIM-test afgerond. Zag je de iPhone-kaart tussen de meters?",
        "The map test is complete. Your iPhone did not send its map. Open Maps in CarPlay. Then start the test again.": "DIM-test afgerond. Je iPhone stuurde geen kaart. Open Kaarten in CarPlay en start de test opnieuw.",
        "The app tries a second way. ": "De app probeert een tweede methode. ",
        "Look between your gauges.": "Kijk tussen de meters.",
        "Look between your gauges now. The test picture stays for 10 seconds.": "Kijk nu tussen de meters. Het testbeeld blijft 10 seconden zichtbaar.",
        "Did you see DriveView Maps between your gauges?": "Zag je DriveView Maps tussen de meters?",
        "The app cannot read the display data of your car. It made no changes.": "De displaygegevens zijn niet leesbaar. Er is niets gewijzigd.",
        "The test does not operate with the display software in your car. The app made no changes.": "De test werkt niet met de displaysoftware in jouw auto. Er is niets gewijzigd.",
        "Your car did not give the display data. The app made no changes.": "De auto gaf geen displaygegevens door. Er is niets gewijzigd.",
        "Your car did not answer the test. Restart your head unit.": "De auto reageerde niet op de test. Start Sensus opnieuw op.",
        "The app cannot use the display memory of your car. The map of your car did not change.": "Het displaygeheugen is niet beschikbaar. De Sensus-kaart is niet gewijzigd.",
        " Before you drive, make sure that the reversing camera operates.": " Controleer voor vertrek of de achteruitrijcamera werkt.",
        "Video test: wait. This can take 20 seconds. Do not connect your iPhone.": "Videotest: wacht maximaal 20 seconden. Sluit je iPhone niet aan.",
        "The video test is complete. Your head unit can decode two videos at the same time.": "Videotest afgerond. Sensus kan twee video's tegelijk decoderen.",
        "The video test is complete. Your head unit cannot decode two videos at the same time.": "Videotest afgerond. Sensus kan geen twee video's tegelijk decoderen.",
        "The video test did not try two videos. It could not divide the memory between them.": "Videotest kon geen twee video's proberen; het geheugen kon niet worden verdeeld.",
        "The video test is complete. Your head unit can decode CarPlay and the map together.": "Videotest afgerond. Sensus kan CarPlay en de kaart tegelijk decoderen.",
        "CarPlay, a call or the reversing camera used the screen. Start the video test again.": "Het scherm werd gebruikt door CarPlay, een oproep of de achteruitrijcamera. Start de test opnieuw.",
        "Your iPhone is connected. Disconnect it. Then start the video test again.": "Je iPhone is verbonden. Koppel hem los en start de videotest opnieuw.",
        "A different app uses the video function. Close that app. Then start the video test again.": "Een andere app gebruikt de videofunctie. Sluit die app en probeer opnieuw.",
        "Your head unit does not let this app use the video function.": "Sensus geeft deze app geen toegang tot de videofunctie.",
        "The video test has no result. More data is in the log.": "De videotest heeft geen resultaat. Meer informatie staat in het logboek.",
        "The app cannot read its test videos. Install the app again.": "De testvideo's zijn niet leesbaar. Installeer de app opnieuw.",
        "Your head unit did not complete the video test. Restart your head unit.": "Sensus heeft de videotest niet afgerond. Start Sensus opnieuw op.",
        "The app stopped during the last video test. Restart your head unit.": "De app stopte tijdens de vorige videotest. Start Sensus opnieuw op.",
        "The app used the video function for CarPlay. Close the app and open it again. Then start the video test.": "De videofunctie is gebruikt voor CarPlay. Sluit de app en open deze opnieuw.",
        "Restart your head unit before you use CarPlay again. This corrects a problem in its memory.": "Start Sensus opnieuw op voordat je CarPlay gebruikt. Hiermee wordt een geheugenprobleem hersteld.",
        "Do these tests only when you are parked.": "Test deze app uitsluitend wanneer de auto stilstaat.",
        "DriveView Maps cannot find CarPlay in your car. Tap Try again.": "DriveView Maps vindt CarPlay niet. Tik op Opnieuw proberen.",
        "CarPlay in your car did not answer. Tap Try again.": "CarPlay reageert niet. Tik op Opnieuw proberen.",
        "Your iPhone did not send a picture. Tap Try again.": "Je iPhone stuurde geen beeld. Tik op Opnieuw proberen.",
        "Your car cannot show the picture now. Tap Try again. If this does not help, restart your head unit.": "De auto kan het beeld nu niet tonen. Probeer opnieuw of herstart Sensus.",
        "DriveView Maps is taking over CarPlay. This can take a few seconds.": "DriveView Maps maakt verbinding met CarPlay. Dit kan enkele seconden duren.",
        "DriveView Maps does not operate with the CarPlay version in your car. It made no changes.": "DriveView Maps werkt niet met deze CarPlay-versie. Er is niets gewijzigd.",
        "DriveView Maps cannot connect to CarPlay in your car. It made no changes.": "DriveView Maps krijgt geen verbinding met CarPlay. Er is niets gewijzigd.",
        "Your iPhone connects again to get full view. This can take 30 seconds.": "Je iPhone maakt opnieuw verbinding voor volledig scherm. Dit kan 30 seconden duren.",
        "Your iPhone did not send a picture. Disconnect your iPhone. Then connect it again.": "Je iPhone stuurde geen beeld. Koppel hem los en sluit hem opnieuw aan.",
        "Your head unit stopped soon after the last start. To try full view again, tap Open CarPlay.": "Sensus stopte kort na de vorige start. Tik op Open CarPlay om opnieuw te proberen.",
        "DriveView Maps waits for the picture from your iPhone.": "Wachten op beeld van je iPhone.",
        "DriveView Maps looks for CarPlay in your car.": "CarPlay wordt gezocht...",
        "Your iPhone is not connected.": "Je iPhone is niet verbonden.",
        "Connect your iPhone.": "Sluit je iPhone aan.",
        "Your iPhone is connected.": "Je iPhone is verbonden.",
        "DRIVEVIEW MAPS": "DriveView Maps",
        "Open full view": "Open volledig scherm",
        "Yes": "Ja",
        "No": "Nee",
        "Stop the test picture": "Testbeeld stoppen",
        "Show the test picture": "Toon testbeeld",
        "Stop the map test": "DIM-test stoppen",
        "Show the map from your iPhone": "DIM-navigatie testen",
        "Stop the resize test": "Formaattest stoppen",
        "Resize test": "Formaattest",
        "Stop the size button test": "Knoptest stoppen",
        "Size button": "Formaatknop",
        "Stop the video test": "Videotest stoppen",
        "Start the video test": "Videotest starten",
        "Try again": "Opnieuw proberen",
        "To get full view, disconnect your iPhone. Then connect it again.": "Voor volledig scherm: koppel je iPhone los en sluit hem opnieuw aan.",
        "Map: on": "DIM: actief",
        "No map yet": "Geen kaart",
        "Map: wait": "DIM: wachten",
        "Small size": "Klein formaat",
        "Wait": "Wachten",
        "Not accepted": "Geweigerd",
        "No answer": "Geen antwoord",
        "Full size": "Volledig",
        "Stop test": "Stop test",
        "Zoom in": "Inzoomen",
        "Zoom out": "Uitzoomen",
        "CarPlay is small now. To make it large again, tap Full size. If CarPlay shows a button with two arrows, you can also tap that button.": "CarPlay is nu kleiner. Tik op Volledig om het scherm weer te vergroten, of gebruik de knop met twee pijlen in CarPlay.",
    }
    for old, new in translations.items():
        literal = '"' + old + '"'
        if literal not in qml:
            raise RuntimeError(f"Missing expected UI string: {old}")
        # Restrict to display strings; do not rename QObject identifiers.
        if old in ("yes", "no"):
            # The same literals are also stable QObject identifiers.
            continue
        else:
            qml = qml.replace(literal, '"' + new + '"')
    assert '(yes ? "yes" : "no")' in qml
    qml = qml.replace('(yes ? "yes" : "no")', '(yes ? "ja" : "nee")')

    def once(old, new):
        nonlocal qml
        assert qml.count(old) == 1, old
        qml = qml.replace(old, new, 1)

    # The warning remains visible even when a test returns its status message.
    once("    property bool full: layoutState === 4",
         "    property bool diagnosticsOpen: false\n    property bool full: layoutState === 4")
    once('x: 28; y: 20; width: 104; height: width',
         'x: 28; y: 25; width: 96; height: width')
    once('x: 152; y: 48\n                text: "DriveView Maps"; color: T.text; font.pixelSize: 40; font.bold: true; font.letterSpacing: 6\n            }',
         'x: 144; y: 32\n                text: "DriveView Maps"; color: T.text; font.pixelSize: 40; font.bold: true\n            }\n'
         '            Text {\n                x: 144; y: 84; width: parent.width - 180\n'
         '                text: "IHU 3.0  |  BETA  |  ALLEEN STILSTAAND"; color: T.warning; font.pixelSize: 20; font.bold: true\n            }')
    once('x: 36; y: 140; width: parent.width - 72\n                text: plane.stands; color: T.text2; font.pixelSize: 28;',
         'x: 36; y: 150; width: parent.width - 72\n                text: plane.stands; color: T.text2; font.pixelSize: 27;')
    once('text: plane.says; color: T.text; font.pixelSize: 28;',
         'text: plane.says; color: T.text; font.pixelSize: 26;')
    # Keep the native map start/stop command and display gating exactly as before,
    # plus a presentation-only view condition. Diagnostic controls are secondary.
    once('visible: plane.car !== 0 && plane.live < 1 && !plane.phoneTest && plane.asks === 0 && !plane.chipBusy',
         'visible: plane.diagnosticsOpen && plane.car !== 0 && plane.live < 1 && !plane.phoneTest && plane.asks === 0 && !plane.chipBusy')
    once('visible: plane.car > 0 && !plane.resizeOn && !plane.dimBusy && !plane.chipBusy && (plane.mapOn || plane.live < 1)',
         'visible: !plane.diagnosticsOpen && plane.car > 0 && !plane.resizeOn && !plane.dimBusy && !plane.chipBusy && (plane.mapOn || plane.live < 1)')
    once('label: plane.mapOn ? "DIM-test stoppen" : "DIM-navigatie testen"',
         'label: plane.mapOn ? "DIM-test stoppen" : "DIM-navigatie testen"; strong: true')
    once('visible: plane.car > 0 && !plane.mapOn && !plane.dimBusy && !plane.chipBusy && (plane.resizeOn || plane.live < 1)',
         'visible: plane.diagnosticsOpen && plane.car > 0 && !plane.mapOn && !plane.dimBusy && !plane.chipBusy && (plane.resizeOn || plane.live < 1)')
    once('visible: plane.chipBusy || (plane.car === 1 && plane.live < 1 && !plane.phoneTest && !plane.dimBusy && plane.asks === 0 && !plane.leftAlone)',
         'visible: false // The unrelated hardware video test is not offered in this menu.')
    once('visible: plane.car > 0 && !plane.dimBusy && !plane.chipBusy && plane.resizing !== 1 && plane.mapping !== 1',
         'visible: (!plane.diagnosticsOpen || plane.resizeOn) && plane.car > 0 && !plane.dimBusy && !plane.chipBusy && plane.resizing !== 1 && plane.mapping !== 1')
    # Put CarPlay before the DIM action, then the separate diagnostics page link.
    a = qml.index('                Key {\n                    objectName: "carplay"')
    b = qml.index('\n            }\n        }', a)
    carplay = qml[a:b]
    qml = qml[:a] + qml[b:]
    a = qml.index('                Key {\n                    objectName: "mapTest"')
    qml = qml[:a] + carplay + '\n' + qml[a:]
    a = qml.index('\n            }\n        }', qml.index('objectName: "chipTest"'))
    qml = qml[:a] + '''
                Key {
                    objectName: "diagnosticsMenu"
                    visible: plane.car !== 0 && plane.live < 1 && !plane.phoneTest && !plane.dimBusy && !plane.chipBusy && plane.asks === 0
                    width: parent.width
                    label: plane.diagnosticsOpen ? "Terug naar hoofdmenu" : "Diagnostiek"
                    onTapped: plane.diagnosticsOpen = !plane.diagnosticsOpen
                }''' + qml[a:]
    assert sorted(re.findall(r"\b(?:plane\.)?command\([^;}\n]*", qml)) == original_commands
    assert set(re.findall(r'objectName:\s*"([^"]+)"', qml)) == original_objects | {"diagnosticsMenu"}
    path.write_text(qml, encoding="utf-8")

    theme = src / "qml/Theme.js"
    for old, new in {
        "#131315": "#11151C", "#232329": "#222A36", "#3a3a44": "#38475A",
        "#ffffff": "#F5F7FA", "#a9a9b6": "#B1BDCC", "#3f7fe0": "#246FC7",
        "#2f63b3": "#1B5598",
    }.items():
        update(theme, old, new)
    with theme.open("a", encoding="utf-8") as f:
        f.write('\nvar warning = "#E8BE72"\n')
    key = src / "qml/Key.qml"
    update(key, "height: 92; radius: 18", "height: 92; radius: 14")
    update(key, "font.pixelSize: 32", "font.pixelSize: 29")
    update(key, "opacity: enabled ? 1 : 0.4", "opacity: enabled ? 1 : 0.4\n    border.width: 1; border.color: strong ? T.primary : T.line")


def brand(src):
    original = {p.relative_to(src).as_posix(): sha(p) for p in src.rglob("*") if p.is_file()}
    conf = src / "app.conf"
    entries = {
        "PackageID": APP_ID, "PartNumber": PART, "ApplicationName": NAME,
        "ViewProcess": EXE, "Version": str(VERSION_CODE), "VersionName": VERSION,
    }
    t = conf.read_text(encoding="utf-8")
    for field, value in entries.items():
        t, n = re.subn(r"(?m)^"+field+r"\s*=.*$", field+" = "+value, t)
        assert n == 1, field
    conf.write_text("; DriveView Maps - rebranded Stormbreaker 0.1.8, experimental.\n"+t, encoding="utf-8")

    for name in ("view/main.cpp", "view/log.c", "view/box.c", "view/shell.cpp"):
        update(src / name, "Stormbreaker", "DriveViewMaps" if name == "view/log.c" else NAME)
    update(src / "qml/main.qml", "Stormbreaker", NAME)
    update(src / "qml/main.qml", "STORMBREAKER", "DRIVEVIEW MAPS")
    dutch_menu(src)
    b = src / "build.py"
    t = b.read_text(encoding="utf-8")
    start = t.index("def axe():")
    stop = t.index("DRIVER_W, DRIVER_H", start)
    t = t[:start] + BRAND_ICON + t[stop:]
    t = t.replace('"STORMBREAKER"', '"DRIVEVIEW MAPS"')
    b.write_text(t, encoding="utf-8")

    n = src / "NOTICE.txt"
    with n.open("a", encoding="utf-8") as f:
        f.write(f"\nDriveView Maps {VERSION}, derived from mazzarin's Stormbreaker 0.1.8.\n"
                "Modified 2026-12-29: distinct package identity, version, visible name,\n"
                "log folder, original icon/test artwork and Dutch menu presentation. No changes to the\n"
                "CarPlay protocol, DIM logic, decoder, restore logic or shared ownership mutex.\n"
                "All original authors, licenses and restrictions in this notice remain.\n"
                "Source and changes: https://github.com/mikeyboy286/DriveView-Maps-IHU30\n")
    (src / "DRIVEVIEW.md").write_text((ROOT / "README.md").read_text(encoding="utf-8"), encoding="utf-8")

    allowed = {"app.conf", "view/main.cpp", "view/log.c", "view/box.c", "view/shell.cpp", "qml/main.qml", "qml/Key.qml", "qml/Theme.js", "build.py", "NOTICE.txt"}
    changed = {n for n, digest in original.items() if sha(src / n) != digest}
    assert changed == allowed, changed ^ allowed
    # Explicitly verify that the real live map and decoder paths did not change.
    for n in ("view/dim.c", "view/gauge.c", "view/resize.c", "view/graph30.c", "view/convert.c", "view/carplay.c", "resize/inside30.c", "resize/install30.c", "h264/decoder.c"):
        assert sha(src / n) == original[n], n
    print("Verified source: only intended package, branding and QML presentation files changed; map/decoder code identical.")


def make_zip(folder, dest, omit_build=False):
    dest.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for p in sorted(folder.rglob("*")):
            if not p.is_file():
                continue
            rel = p.relative_to(folder)
            if omit_build and (rel.parts[0] == "build" or "__pycache__" in rel.parts or p.suffix == ".pyc"):
                continue
            z.write(p, rel.as_posix())
    with zipfile.ZipFile(dest) as z:
        assert z.testzip() is None


def validate_package(pkg):
    expected = {"ManifestFile.ini", EXE, "app_pane.png", "icon.png", "mini.png", "tile_icon.png", "qml/main.qml", "qml/Key.qml", "qml/Theme.js", "qml/axe.png", "driver.bin", "chip-both.bin", "chip-main.bin", "chip-map.bin", "licenses/GPL-2.0.txt", "licenses/NOTICE.txt", "licenses/AndroidAuto-GPL-3.0.txt", "licenses/AndroidAuto-THIRD-PARTY.md", "licenses/FFmpeg-LGPL-2.1.txt", "licenses/openihu.txt"}
    have = {p.relative_to(pkg).as_posix() for p in pkg.rglob("*") if p.is_file()}
    assert have == expected, have ^ expected
    manifest = (pkg / "ManifestFile.ini").read_text(encoding="utf-16")
    for k,v in {"PackageID":APP_ID,"PartNumber":PART,"ApplicationName":NAME,"ViewProcessName":EXE,"ApplicationVersion":str(VERSION_CODE),"BuildVersion":"v"+VERSION}.items():
        assert re.search(r"(?m)^"+k+r'\s*=\s*"?'+re.escape(v)+r'"?\s*$', manifest), (k,v)
    assert "0x000000CC" not in manifest
    exe = (pkg / EXE).read_bytes()
    assert exe[:2] == b"MZ"
    pe = struct.unpack_from("<I", exe, 0x3c)[0]
    assert exe[pe:pe+4] == b"PE\0\0" and struct.unpack_from("<H", exe, pe+4)[0] == 0x1C2
    assert b"[graph] scan %d" in exe
    driver = (pkg / "driver.bin").read_bytes()
    assert len(driver) == 640*480*4 and set(driver[3::4]) == {255}
    qml = (pkg / "qml/main.qml").read_text(encoding="utf-8")
    for label in ("DIM-navigatie testen", "DIM-test stoppen", "Diagnostiek", "ALLEEN STILSTAAND", "Open CarPlay", "Je iPhone is verbonden."):
        assert label in qml, label
    assert 'plane.command(11, plane.mapOn ? 0 : 1)' in qml
    assert 'plane.command(plane.mapOn ? 11 : 6, 0)' in qml
    assert 'visible: false // The unrelated hardware video test' in qml
    print("Verified native ARM PE, manifest identity, real graph, complete package and map controls.")


def main():
    assert sha(UPSTREAM) == UPSTREAM_SHA, "Source archive hash mismatch"
    with tempfile.TemporaryDirectory(prefix="driveview-build-") as temp:
        src = Path(temp)
        with zipfile.ZipFile(UPSTREAM) as z:
            assert z.testzip() is None
            for name in z.namelist():
                path = PurePosixPath(name)
                assert not path.is_absolute() and ".." not in path.parts and "\\" not in name, name
            z.extractall(src)
        brand(src)
        # Never use the upstream mocked graph option.
        env = os.environ.copy()
        env.pop("NEMFAKEGRAPH", None)
        subprocess.check_call([sys.executable, "build.py"], cwd=src, env=env)
        pkg = src / "build/pkg"
        validate_package(pkg)
        package = ROOT / "packages" / f"{APP_ID}-{VERSION}.zip"
        source = ROOT / "sources" / f"DriveViewMaps-{VERSION}.zip"
        make_zip(pkg, package)
        make_zip(src, source, omit_build=True)
        manifest = {
            "format": 1, "name": "DriveView Maps IHU 3.0 beta", "discoverable": False,
            "apps": [{"id": APP_ID, "name": NAME, "version": VERSION, "versionCode": VERSION_CODE,
                      "summary": "Nederlandstalige beta voor IHU 3.0: CarPlay en de iPhone-kaart in de DIM. Gebaseerd op Stormbreaker 0.1.8 van mazzarin. Alleen stilstaand testen; niet in een auto geverifieerd. Bron: " + source.relative_to(ROOT).as_posix(),
                      "author": "mikeyboy286 / mazzarin (upstream)", "url": package.relative_to(ROOT).as_posix(),
                      "size": package.stat().st_size, "sha256": sha(package), "ihu": ["3.0"]}]
        }
        (ROOT / "spappstore.json").write_text(json.dumps(manifest, indent=2)+"\n", encoding="utf-8")
        with zipfile.ZipFile(package) as z:
            assert "ManifestFile.ini" in z.namelist() and EXE in z.namelist()
        print("Homebrew package SHA-256:", sha(package))
        print("PASS: source and ARM Homebrew package generated; vehicle runtime not verified.")


if __name__ == "__main__":
    main()
