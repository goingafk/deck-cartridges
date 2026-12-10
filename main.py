import os
import re
import json
import glob
import asyncio

# Decky's Python helper (renamed from decky_plugin -> decky in Decky 3.x).
# Gives us decky.logger and decky.emit(...) for pushing events to the frontend.
import decky

# --- Where SteamOS mounts removable drives ----------------------------------
# SteamOS auto-mounts external drives under one of these. The exact path is the
# single most likely thing to differ on your SteamOS version, so if detection
# isn't working, SSH in and run:  ls -la /run/media/  and adjust this list.
MOUNT_ROOTS = [
    f"/run/media/{os.environ.get('USER', 'deck')}",
    "/run/media/deck",
    "/run/media",
]

CARTRIDGE_FILE = "cartridge.json"   # lives at the root of each SSD
POLL_SECONDS = 3                    # how often we re-scan for inserted drives


class Plugin:
    # ---- lifecycle ---------------------------------------------------------
    async def _main(self):
        decky.logger.info("Cartridges: starting up")
        self._seen = set()
        self._watch_task = asyncio.create_task(self._watch_loop())

    async def _unload(self):
        decky.logger.info("Cartridges: shutting down")
        task = getattr(self, "_watch_task", None)
        if task:
            task.cancel()

    # ---- methods callable from the frontend via call("...") ----------------
    async def list_cartridges(self):
        """Scan every mounted drive for a cartridge.json. Returns a list."""
        results = []
        for mount_dir in self._mount_dirs():
            cart = self._read_cartridge(mount_dir)
            if cart:
                results.append(cart)
        return results

    async def list_drives(self):
        """Mounted drives for the creator-mode dropdown: [{label, path}]."""
        return [{"label": os.path.basename(d), "path": d} for d in self._mount_dirs()]

    async def scan_steam_games(self, mount):
        """Glob <mount>/steamapps/appmanifest_*.acf for installed Steam games.
        Appid comes from the filename (most reliable); name from a regex over
        the file body. A manifest that doesn't parse is skipped, not fatal."""
        games = []
        pattern = os.path.join(glob.escape(mount), "steamapps", "appmanifest_*.acf")
        for path in glob.glob(pattern):
            m = re.search(r"appmanifest_(\d+)\.acf$", os.path.basename(path))
            if not m:
                continue
            try:
                with open(path, "r", encoding="utf-8", errors="ignore") as f:
                    body = f.read()
                name_match = re.search(r'"name"\s+"([^"]+)"', body)
                if not name_match:
                    continue
                games.append({"appid": m.group(1), "name": name_match.group(1)})
            except Exception as e:
                decky.logger.warning(f"Cartridges: bad manifest {path}: {e}")
        return games

    async def write_cartridge(self, mount, appid, name):
        """Write cartridge.json to the drive root: {id, name, appid}."""
        slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
        path = os.path.join(mount, CARTRIDGE_FILE)
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump({"id": slug, "name": name, "appid": str(appid)}, f, indent=2)
            decky.logger.info(f"Cartridges: wrote {path}")
            return True
        except Exception as e:
            decky.logger.error(f"Cartridges: write_cartridge failed: {e}")
            return False

    async def delete_cartridge(self, mount):
        """Remove cartridge.json from the drive root, if it's there."""
        path = os.path.join(mount, CARTRIDGE_FILE)
        try:
            if os.path.isfile(path):
                os.remove(path)
                decky.logger.info(f"Cartridges: deleted {path}")
            return True
        except Exception as e:
            decky.logger.error(f"Cartridges: delete_cartridge failed: {e}")
            return False

    async def get_auto_launch(self):
        """Whether an insert should trigger RunGame. Defaults on."""
        return self._load_settings().get("auto_launch", True)

    async def set_auto_launch(self, enabled):
        settings = self._load_settings()
        settings["auto_launch"] = bool(enabled)
        self._save_settings(settings)
        return True

    # ---- internals ---------------------------------------------------------
    def _settings_path(self):
        # decky.DECKY_PLUGIN_SETTINGS_DIR is the recommended, auto-created
        # location for plugin config (see decky.pyi) — not resolved until a
        # method actually runs, since it depends on env vars decky sets up.
        return os.path.join(decky.DECKY_PLUGIN_SETTINGS_DIR, "settings.json")

    def _load_settings(self):
        try:
            with open(self._settings_path(), "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}

    def _save_settings(self, settings):
        try:
            with open(self._settings_path(), "w", encoding="utf-8") as f:
                json.dump(settings, f, indent=2)
        except Exception as e:
            decky.logger.error(f"Cartridges: failed to save settings: {e}")

    def _mount_dirs(self):
        # MOUNT_ROOTS has overlapping fallback entries by design (e.g. the
        # literal "/run/media/deck" alongside the $USER-derived path, which
        # resolves to the same thing on a stock Deck) — dedupe so a drive
        # under more than one root isn't listed/scanned twice.
        dirs = []
        seen = set()
        for root in MOUNT_ROOTS:
            if not os.path.isdir(root):
                continue
            for name in os.listdir(root):
                p = os.path.join(root, name)
                if os.path.isdir(p) and p not in seen:
                    seen.add(p)
                    dirs.append(p)
        return dirs

    def _read_cartridge(self, mount_dir):
        path = os.path.join(mount_dir, CARTRIDGE_FILE)
        try:
            if os.path.isfile(path):
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                data["_mount"] = mount_dir
                return data
        except Exception as e:
            decky.logger.warning(f"Cartridges: bad {path}: {e}")
        return None

    async def _watch_loop(self):
        """Poll for new cartridges. When one appears that we haven't seen,
        emit 'cartridge_inserted' so the frontend can toast + auto-launch."""
        while True:
            try:
                current = {}
                for cart in await self.list_cartridges():
                    key = cart.get("id") or cart["_mount"]
                    current[key] = cart

                for key in (set(current) - self._seen):
                    decky.logger.info(f"Cartridges: inserted {key}")
                    await decky.emit("cartridge_inserted", current[key])

                self._seen = set(current)
            except Exception as e:
                decky.logger.error(f"Cartridges: watch loop error: {e}")
            await asyncio.sleep(POLL_SECONDS)
