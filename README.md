# CASE FILES

A noir pixel-art launcher for a portable collection of 90s/early-2000s queer PC games.

![preview](preview.png)

## Drive layout
```
GameLauncher.exe
assets/        pixel font (Press Start 2P, OFL)
dosbox/        DOSBox-X portable (SDL2 build) -> dosbox-x.exe
minivmac/      Mini vMac.exe + vMac.ROM (for Caper in the Castro)
games/<Name>/  one folder per game, optional game.json
saves/         save states + last played (back this up)
```

## game.json
```json
{"name":"Moonmist","type":"dos","exe":"MOONMIST.EXE","year":1986,"genre":"Text adventure","notes":"..."}
```
`type`: `dos` (DOSBox-X, save states), `windows` (native), `mac` (Mini vMac, needs `"disks": [...]`), `url`.

## Saving
- DOS games: Capture menu > Save state / Load state (per-game file in `saves/`).
- Windows games: in-game saves.
- Mac: progress saves inside the disk image.

## Build (Windows)
```
pip install pyinstaller
pyinstaller --onefile --noconsole --add-data "assets;assets" GameLauncher.py
```
Copy `dist\GameLauncher.exe` next to the folders above.

## Taglines
Edit the `TAGLINES` list at the top of `GameLauncher.py`.
