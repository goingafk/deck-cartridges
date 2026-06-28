import {
  ButtonItem,
  DropdownItem,
  PanelSection,
  PanelSectionRow,
  ToggleField,
  staticClasses,
} from "@decky/ui";
import {
  addEventListener,
  removeEventListener,
  call,
  definePlugin,
  toaster,
} from "@decky/api";
import { useEffect, useState } from "react";
import { FaCompactDisc } from "react-icons/fa";

// Mirrors the cartridge.json on each SSD. See cartridge.example.json.
interface Cartridge {
  id?: string;
  name: string;
  appid: string;
  _mount: string;
}

// `SteamClient` is a global object injected by Steam's own UI. RunGame is
// reverse-engineered, not officially documented, so this call is the most
// likely thing to need a tweak on a future SteamOS version.
declare const SteamClient: any;

function launchCartridge(cart: Cartridge) {
  SteamClient.Apps.RunGame(String(cart.appid), "", -1, 100);
}

// Source of truth for the module-level listener below, which can't read
// React state. Hydrated from the backend (persisted setting) once on load;
// the toggle in Content keeps this and the backend in sync after that.
let autoLaunchEnabled = true;

// Registered once when this script loads, not inside a React component.
// Auto-launch has to work while the QAM panel is closed, but closing it
// unmounts the panel's components — a listener registered in useEffect
// would get torn down right along with it. A module-level listener lives
// as long as the plugin's script does, regardless of panel visibility.
addEventListener<[Cartridge]>("cartridge_inserted", (cart) => {
  toaster.toast({ title: "Cartridge inserted", body: cart.name });
  if (autoLaunchEnabled) launchCartridge(cart);
});

function Content() {
  const [carts, setCarts] = useState<Cartridge[]>([]);
  const [autoLaunch, setAutoLaunch] = useState(autoLaunchEnabled);

  const scan = async () => {
    const found = await call<[], Cartridge[]>("list_cartridges");
    setCarts(found);
  };

  const onToggleAutoLaunch = async (checked: boolean) => {
    autoLaunchEnabled = checked;
    setAutoLaunch(checked);
    await call<[boolean], boolean>("set_auto_launch", checked);
  };

  useEffect(() => {
    scan();
    call<[], boolean>("get_auto_launch").then((v) => {
      autoLaunchEnabled = v;
      setAutoLaunch(v);
    });

    // Local listener just keeps the visible list in sync while the panel
    // is open; the module-level one above handles toast + auto-launch.
    const onInsert = (cart: Cartridge) => {
      setCarts((prev) => [
        ...prev.filter((c) => c._mount !== cart._mount),
        cart,
      ]);
    };

    addEventListener<[Cartridge]>("cartridge_inserted", onInsert);
    return () =>
      removeEventListener<[Cartridge]>("cartridge_inserted", onInsert);
  }, []);

  return (
    <PanelSection title="Cartridges">
      <PanelSectionRow>
        <ToggleField
          label="Auto-launch on insert"
          checked={autoLaunch}
          onChange={onToggleAutoLaunch}
        />
      </PanelSectionRow>

      <PanelSectionRow>
        <ButtonItem layout="below" onClick={scan}>
          Scan for cartridges
        </ButtonItem>
      </PanelSectionRow>

      {carts.length === 0 && (
        <PanelSectionRow>No cartridge detected — plug one in.</PanelSectionRow>
      )}

      {carts.map((cart) => (
        <PanelSectionRow key={cart._mount}>
          <ButtonItem layout="below" onClick={() => launchCartridge(cart)}>
            {"\u25B6  " + cart.name}
          </ButtonItem>
        </PanelSectionRow>
      ))}
    </PanelSection>
  );
}

// ---- Creator mode: pick drive -> scan installed Steam games -> write a
// cartridge.json for the one the user taps. -------------------------------
interface Drive {
  label: string;
  path: string;
}

interface SteamGame {
  appid: string;
  name: string;
}

// The Quick Access flyout can unmount this component (e.g. while a
// DropdownItem's popup has focus) and remount it moments later, which would
// reset plain useState back to its initial value mid-flow. Module-scope
// vars survive that since the JS module itself stays loaded, so the
// component re-hydrates from here instead of losing the in-progress pick.
const creatorState: {
  mount?: string;
  games: SteamGame[];
  selectedGame?: SteamGame;
} = { games: [] };

function CreatorSection() {
  const [drives, setDrives] = useState<Drive[]>([]);
  const [mount, setMountState] = useState(creatorState.mount);
  const [games, setGamesState] = useState(creatorState.games);
  const [selectedGame, setSelectedGameState] = useState(
    creatorState.selectedGame
  );

  const setMount = (v: string | undefined) => {
    creatorState.mount = v;
    setMountState(v);
  };
  const setGames = (v: SteamGame[]) => {
    creatorState.games = v;
    setGamesState(v);
  };
  const setSelectedGame = (v: SteamGame | undefined) => {
    creatorState.selectedGame = v;
    setSelectedGameState(v);
  };

  useEffect(() => {
    call<[], Drive[]>("list_drives").then(setDrives);
  }, []);

  const onScan = async () => {
    if (!mount) {
      toaster.toast({ title: "Pick a drive first", body: "" });
      return;
    }
    try {
      const found = await call<[string], SteamGame[]>("scan_steam_games", mount);
      setGames(found);
      setSelectedGame(undefined);
      toaster.toast({
        title: found.length ? `Found ${found.length} game(s)` : "No games found",
        body: mount,
      });
    } catch (e) {
      toaster.toast({ title: "Scan failed", body: String(e) });
    }
  };

  const onCreate = async () => {
    if (!mount || !selectedGame) {
      toaster.toast({ title: "Pick a drive and a game first", body: "" });
      return;
    }
    try {
      const ok = await call<[string, string, string], boolean>(
        "write_cartridge",
        mount,
        selectedGame.appid,
        selectedGame.name
      );
      toaster.toast(
        ok
          ? { title: "Cartridge created", body: selectedGame.name }
          : { title: "Failed to write cartridge", body: selectedGame.name }
      );
    } catch (e) {
      toaster.toast({ title: "Failed to write cartridge", body: String(e) });
    }
  };

  const onDelete = async () => {
    if (!mount) {
      toaster.toast({ title: "Pick a drive first", body: "" });
      return;
    }
    try {
      const ok = await call<[string], boolean>("delete_cartridge", mount);
      toaster.toast(
        ok
          ? { title: "Cartridge config deleted", body: mount }
          : { title: "Failed to delete config", body: mount }
      );
    } catch (e) {
      toaster.toast({ title: "Failed to delete config", body: String(e) });
    }
  };

  return (
    <PanelSection title="Create a cartridge">
      <PanelSectionRow>
        <DropdownItem
          label="Drive"
          strDefaultLabel="Pick a drive"
          rgOptions={drives.map((d) => ({ data: d.path, label: d.label }))}
          selectedOption={mount}
          onChange={(opt) => setMount(opt.data)}
        />
      </PanelSectionRow>

      <PanelSectionRow>
        <ButtonItem layout="below" onClick={onScan}>
          Scan drive for games
        </ButtonItem>
      </PanelSectionRow>

      <PanelSectionRow>
        <DropdownItem
          label="Game"
          strDefaultLabel="Pick a game"
          rgOptions={games.map((g) => ({ data: g, label: g.name }))}
          selectedOption={selectedGame}
          onChange={(opt) => setSelectedGame(opt.data)}
        />
      </PanelSectionRow>

      <PanelSectionRow>
        <ButtonItem layout="below" onClick={onCreate}>
          Create config
        </ButtonItem>
      </PanelSectionRow>

      <PanelSectionRow>
        <ButtonItem layout="below" onClick={onDelete}>
          Delete config on selected drive
        </ButtonItem>
      </PanelSectionRow>
    </PanelSection>
  );
}

export default definePlugin(() => ({
  name: "Cartridges",
  titleView: <div className={staticClasses.Title}>Cartridges</div>,
  content: (
    <>
      <Content />
      <CreatorSection />
    </>
  ),
  icon: <FaCompactDisc />,
}));
