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
VERSION = "0.1.0-beta"
VERSION_CODE = 1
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
    b = src / "build.py"
    t = b.read_text(encoding="utf-8")
    start = t.index("def axe():")
    stop = t.index("DRIVER_W, DRIVER_H", start)
    t = t[:start] + BRAND_ICON + t[stop:]
    t = t.replace('"STORMBREAKER"', '"DRIVEVIEW MAPS"')
    b.write_text(t, encoding="utf-8")

    n = src / "NOTICE.txt"
    with n.open("a", encoding="utf-8") as f:
        f.write("\nDriveView Maps 0.1.0-beta, derived from mazzarin's Stormbreaker 0.1.8.\n"
                "Modified 2026-12-29: distinct package identity, version, visible name,\n"
                "log folder and original icon/test artwork only. No changes to the\n"
                "CarPlay protocol, DIM logic, decoder, restore logic or shared ownership mutex.\n"
                "All original authors, licenses and restrictions in this notice remain.\n"
                "Source and changes: https://github.com/mikeyboy286/DriveView-Maps-IHU30\n")
    (src / "DRIVEVIEW.md").write_text((ROOT / "README.md").read_text(encoding="utf-8"), encoding="utf-8")

    allowed = {"app.conf", "view/main.cpp", "view/log.c", "view/box.c", "view/shell.cpp", "qml/main.qml", "build.py", "NOTICE.txt"}
    changed = {n for n, digest in original.items() if sha(src / n) != digest}
    assert changed == allowed, changed ^ allowed
    # Explicitly verify that the real live map and decoder paths did not change.
    for n in ("view/dim.c", "view/gauge.c", "view/resize.c", "view/graph30.c", "view/convert.c", "view/carplay.c", "resize/inside30.c", "resize/install30.c", "h264/decoder.c"):
        assert sha(src / n) == original[n], n
    print("Verified source: only the eight intended package/branding files changed; map/decoder code identical.")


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
    assert "Map from your iPhone" in qml or "Show the map from your iPhone" in qml
    assert "Stop the map test" in qml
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
                      "summary": "Experimental IHU 3.0 full CarPlay plus the real iPhone navigation picture in the DIM. Based on mazzarin's Stormbreaker 0.1.8. Parked tests only; this rebrand is not tested on a vehicle. Source: " + source.relative_to(ROOT).as_posix(),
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
