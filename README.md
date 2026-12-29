# DriveView Maps — Volvo Sensus IHU 3.0

Experimental, independently branded Homebrew package for the original iPhone CarPlay secondary navigation picture between the gauges and fullscreen CarPlay on the centre display.

**Upstream:** [mazzarin/sensus-apps](https://github.com/mazzarin/sensus-apps), Stormbreaker 0.1.8. Upstream reported iPhone map output at 14–15 FPS in one IHU 3.0 car. This rebrand is **not independently tested in a vehicle**. Apple Maps is documented; Google Maps and Waze depend on iOS/app support and have not been verified here.

## Homebrew (SPAppstore)

After the build has succeeded and `spappstore.json` is present, add `mikeyboy286/DriveView-Maps-IHU30` manually in Homebrew. Choose **DriveView Maps**. It is labelled as IHU 3.0 and uses a separate package ID `0x4F49D133`. The native upstream map-test button starts real map output; it is not an image or mock.

**Parked testing only.** This unofficial app uses the existing experimental upstream method and accesses the car's CarPlay program and display in memory; permanent damage is possible. It is not a firmware update. Do not run simultaneously with Stormbreaker, Mjolnir, Nemoplay, Lysview or another CarPlay modification. Do not use the unrelated video/chip tests on a vehicle. Stop map output and confirm the original Sensus map, all instrument warnings and reversing camera work before driving; if anything is wrong, close the app, disconnect the iPhone and restart the IHU before driving. No automatic startup is added.

## Reproducible build and licensing

`Stormbreaker-0.1.8.zip` is the complete upstream source archive, pinned to commit `370647b8c5763929c8fd7bc2e430e129adef8295`. SHA-256 `8f330b8b1e04a97281ee3068637c1b81b76d28bcfe06129d6b0f7342554d1018`.

`build_driveview.py` verifies the archive, applies only the new identity, label, icon, test artwork and log folder, builds the native Cortex-A9 Windows CE executable through the upstream toolchain, verifies the package and creates the Homebrew catalog. The exact upstream map, capture, decoder, restore and shared ownership code is preserved. All original licenses and attribution are retained. The complete *modified* source archive goes alongside the built package in `sources/`. See the upstream notices there, GPL and third-party licenses. No OEM binaries or firmware are bundled.

Build dependency: Python 3, ziglang and Pillow. `python build_driveview.py`.
