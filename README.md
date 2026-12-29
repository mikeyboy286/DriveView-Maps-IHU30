# DriveView Maps — Volvo Sensus IHU 3.0

Experimenteel Homebrew-pakket voor fullscreen CarPlay op het middenscherm en de echte secundaire iPhone-navigatiekaart tussen de meters (DIM). Versie **0.1.1-beta** heeft een Nederlandstalig hoofdmenu met CarPlay, DIM-navigatie en een apart diagnostiekmenu.

**Bron:** [mazzarin/sensus-apps](https://github.com/mazzarin/sensus-apps), Stormbreaker 0.1.8. De maker meldde iPhone-kaartweergave op 14-15 FPS in één IHU 3.0-auto. Deze aangepaste versie is **niet onafhankelijk getest in een auto**. Apple Kaarten is gedocumenteerd; Google Maps en Waze zijn afhankelijk van de ondersteuning van iOS en de app en zijn hier nog niet geverifieerd.

## Homebrew (SPAppstore)

Voeg `mikeyboy286/DriveView-Maps-IHU30` handmatig toe in Homebrew. Kies **DriveView Maps** of werk de bestaande installatie bij. Het app-ID blijft `0x4F49D133`. **DIM-navigatie testen** start de bestaande echte kaartimplementatie, geen afbeelding of simulatie. De diagnostische videotest wordt niet aangeboden in dit menu.

**Uitsluitend stilstaand testen.** Deze onofficiële app gebruikt de bestaande experimentele methode die het CarPlay-programma en het displaygeheugen benadert. Permanente schade is mogelijk. Dit is geen firmware-update. Gebruik de app niet gelijktijdig met Stormbreaker, Mjolnir, Nemoplay, Lysview of een andere CarPlay-aanpassing. Gebruik geen experimentele video- of chiptests in een voertuig. Stop de kaartweergave en controleer voor vertrek of de oorspronkelijke Sensus-kaart, alle instrumentmeldingen en de achteruitrijcamera normaal functioneren. Bij een probleem: sluit de app, koppel de iPhone los en herstart Sensus; rijd niet zolang er een storing is. De app start niet automatisch.

## Reproduceerbare build en licenties

`Stormbreaker-0.1.8.zip` is het volledige oorspronkelijke bronarchief, vastgezet op commit `370647b8c5763929c8fd7bc2e430e129adef8295`. SHA-256 `8f330b8b1e04a97281ee3068637c1b81b76d28bcfe06129d6b0f7342554d1018`.

`build_driveview.py` controleert het archief, past de app-identiteit, het icoon, de logmap en het Nederlandstalige QML-menu aan, bouwt de native Cortex-A9 Windows CE-app, controleert het pakket en genereert de Homebrew-catalogus. De oorspronkelijke kaart-, decoder-, capture-, herstelfuncties en gedeelde eigendomscontrole blijven ongewijzigd. Alle licenties en auteursvermeldingen blijven behouden. De volledige aangepaste broncode staat naast het pakket in `sources/`. Er worden geen OEM-binaries of firmware meegeleverd.

Buildvereisten: Python 3, ziglang en Pillow. `python build_driveview.py`.
