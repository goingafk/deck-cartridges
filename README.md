# Cartridges — a Decky plugin

Plug an external SSD into your Steam Deck and the Steam game on it auto-launches,
like a game cartridge. The SSD carries a small `cartridge.json` at its root; this
plugin watches for the drive, reads that file, and fires Steam's launcher.

## Scope (locked)

**Steam games only.** Every cartridge is a Steam game identified by its App ID,
launched via Steam's own `RunGame`. Non-Steam games (emulators, GOG, itch) are
intentionally out of scope — they don't leave a self-describing manifest on the
drive, which would mean cross-referencing Steam's `shortcuts.vdf`. Cutting them
keeps one clean path with no special cases.

## How it works

- **Backend (`main.py`)** polls SteamOS's removable-mount folders. When a drive
  with a `cartridge.json` appears, it emits a `cartridge_inserted` event.
- **Frontend (`src/index.tsx`)** listens for that event, shows a toast, and calls
  `SteamClient.Apps.RunGame(appid)` to boot the game. There's also a Quick Access
  panel with a manual "Scan" button and a launch button per detected cartridge.

SteamOS already auto-detects external Steam library drives and lists their games —
this plugin adds the **auto-launch-on-insert** and the cartridge UX on top.

## The cartridge format

A `cartridge.json` at the root of each SSD. Steam-only, so it's just name + appid:

```json
{
  "id": "hollow-knight",
  "name": "Hollow Knight",
  "appid": "367520"
}
```

(`id` is an optional stable key; `appid` is the Steam App ID, e.g. from the store
URL or SteamDB. The same format will be readable by a future Windows build.)

## Status

Both modes are built and working on hardware.

- **Player mode.** Watch for insert → read JSON → `RunGame`. Works with the
  Quick Access panel open *or* closed (the insert listener is registered at
  module scope in `src/index.tsx`, not inside a component — closing the panel
  unmounts its components, which would otherwise kill a `useEffect` listener).
- **Creator mode.** Set a cartridge up from inside the plugin instead of
  hand-writing JSON (see below).

## Creator mode

Four independent controls in the **Create a cartridge** panel section:
**Drive** dropdown → **Scan drive for games** button → **Game** dropdown →
**Create config** / **Delete config on selected drive** buttons.

This works because a Steam library drive isn't a black box. Every installed game
leaves an `appmanifest_<appid>.acf` file in `<drive>/steamapps/` — plain text
containing the App ID (also in the filename) and the game's name. So the backend
globs those manifests, lists what's actually installed on the SSD, you pick the
one that *is* the cartridge, and it writes (or, via the delete button, removes)
`cartridge.json` at the drive root. No Steam API, no guessing — just reading
files Steam already wrote.

## Setting up a cartridge SSD

1. **Game Mode → Settings → Storage**, plug in the SSD and format it. It becomes
   a usable Steam library drive.
2. Install a Steam game to that drive.
3. Either use creator mode, or hand-write a `cartridge.json` at the drive root
   with the game's App ID.
4. These are old SSDs — worth a health check first. Desktop Mode:
   `sudo smartctl -a /dev/sdX`. Keep Steam Cloud saves on where you can.

## Build & deploy

The build scaffolding (`package.json`, `pnpm-lock.yaml`, `tsconfig.json`,
`rollup.config.js`) is pulled from the official
[decky-plugin-template](https://github.com/SteamDeckHomebrew/decky-plugin-template)
and already lives in this repo alongside the plugin's own logic files. Needs
Node 16.14+ and **pnpm v9** (`corepack prepare pnpm@9 --activate` if you don't
have it).

1. `pnpm i && pnpm run build` — compiles `src/index.tsx` into `dist/index.js`.
2. Copy the plugin folder to the Deck. `rsync` avoids a permissions fight with
   `plugin_loader` (which runs as root and reclaims ownership of files like
   `plugin.json` on load), since `-rtlvz` skips perm/owner preservation
   entirely instead of fighting over it:
   ```bash
   rsync -rtlvz --delete \
     --exclude node_modules --exclude src --exclude pnpm-lock.yaml \
     --exclude tsconfig.json --exclude rollup.config.js \
     ./ deck@<deck-ip>:~/homebrew/plugins/Cartridges/
   ```
3. Restart the loader so it picks up the new build (needs a TTY for the sudo
   prompt, hence `-t`): `ssh -t deck@<deck-ip> 'sudo systemctl restart plugin_loader'`
4. Quick Access menu (•••) → Decky plug icon → **Cartridges**. Plug in an SSD with
   a `cartridge.json` — it should toast and launch, panel open or closed.

## Development

[![CI](https://github.com/goingafk/deck-cartridges/actions/workflows/ci.yml/badge.svg)](https://github.com/goingafk/deck-cartridges/actions/workflows/ci.yml)

The backend has unit tests that run on any machine with Python 3.11 or 3.12, no
Steam Deck and nothing to install:

```bash
python -m unittest discover -s tests -t . -v
```

(Use `python3` if your system has no `python` command.)

They cover reading, writing and deleting cartridges, finding drives, scanning
for Steam games, the auto-launch setting and the watch loop. A fake `decky`
module and temporary folders stand in for the Deck. The frontend isn't tested.

## If something doesn't fire

- **Drive not detected** → SSH in, `ls -la /run/media/`, and add the real mount
  root to `MOUNT_ROOTS` at the top of `main.py`.
- **Backend logs** → `~/homebrew/logs/Cartridges/`
- **Frontend logs** → CEF console (`~/.steam/steam/logs/cef_log.txt`)
- **`RunGame` does nothing** → the library drive must be mounted/registered so
  Steam knows the appid, or the RunGame signature changed on your SteamOS build.

## Honest limits

- Built against the Decky 3.x API (`@decky/api` + `@decky/ui`). Won't work on 2.x.
- `SteamClient` / `RunGame` are undocumented Steam internals — the fragile bit
  across SteamOS updates.
- Decky is SteamOS-only. A Windows version would be a separate app reading the
  same `cartridge.json`.

## License

BSD-3-Clause (see `LICENSE`). Build scaffolding is from
[decky-plugin-template](https://github.com/SteamDeckHomebrew/decky-plugin-template),
also BSD-3-Clause.
