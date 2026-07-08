import argparse
import os
import platform
import re
import xml.etree.ElementTree as xml
from datetime import datetime
from logging import error, warning
from pathlib import Path, PurePath
from typing import Iterable

from steam.webapi import WebAPI
from typing_extensions import Callable

rimworld_game_id = "294100"
default_mod_list_relative_dir = PurePath(
    "AppData\\LocalLow\\Ludeon Studios\\RimWorld by Ludeon Studios\\ModLists"
)


steam_mods_relative_dir = PurePath("steamapps\\workshop\\content\\" + rimworld_game_id)


# Global vars
steam_dir: Path | None = None
rimworld_dir: Path | None = None


def main():
    global steam_dir
    global rimworld_dir

    parser = argparse.ArgumentParser(
        description="RimWorld Steam mod collection to mod list parser."
    )
    add_arguments(parser)
    args = parser.parse_args()

    # Get collection id
    collection_id: int
    if args.collection_url is not None:
        collection_id = int(args.collection_url)
    elif args.collection_url is not None:
        id = get_id_from_url(args.collection_url)
        if id is None:
            error("Collection id not found in url: " + args.collection_url)
            return 1
        else:
            collection_id = id
    else:
        val = get_input(
            "Enter mods collection url or id", is_valid_collection_url_or_id
        )
        if val.isnumeric():
            collection_id = int(val)
        else:
            id = get_id_from_url(val)
            if id is None:
                error("Failed to get collection id from url: " + val)
                return 1
            else:
                collection_id = id

    # Get Output dir
    out_dir: Path
    if args.known_output_dir is not None:
        if args.known_output_dir == "default":
            out_dir = get_default_mod_lists_dir()
        else:
            raise ValueError(
                f'Invalid "known_output_dir" choise: "{args.known_output_dir}"'
            )
    elif args.output_dir is not None:
        if isinstance(args.output_dir, Path):
            out_dir = args.output_dir
        else:
            out_dir = Path(args.output_dir)
    else:
        val = input("Enter output dir (leave empty for RimWorld mod lists dir): ")

        if len(val) == 0 or val.isspace():
            out_dir = get_default_mod_lists_dir()
        else:
            out_dir = Path(val)

    # Get mod list name
    list_name: str
    if args.name is not None:
        list_name = args.name
    else:
        val = input("Enter mod list name (leave empty for default name): ")
        if len(val) == 0 or val.isspace():
            val = "New mod list " + datetime.now().strftime("%Y-%m-%d")
        list_name = val

    # Executing
    steam_dir = get_steam_dir()
    if steam_dir is None:
        steam_dir = Path(
            get_input("Enter steam directory path", lambda p: os.path.isdir(p))
        )

    steam_mods_dir = steam_dir / steam_mods_relative_dir
    if not steam_mods_dir.exists():
        error(f'Rimworld mods directory not exists at "{steam_mods_dir}"')
        return 1

    rimworld_dir = get_rimworld_dir()

    api = WebAPI(None)
    mod_ids = get_mods_ids_in_collection(api, collection_id)

    package_ids = get_mods(steam_mods_dir, mod_ids)
    list_file_path = out_dir / f"{list_name}.rml"
    write_mod_list(package_ids, list_file_path)

    print(f'Mod list saved to "{list_file_path}"')


def add_arguments(parser: argparse.ArgumentParser) -> None:
    collection_group = parser.add_mutually_exclusive_group()

    collection_group.add_argument(
        "-u",
        "--collection-url",
        type=validate_collection_url,
        required=False,
        help="Rimworld mods collection url.",
    )
    collection_group.add_argument(
        "-i",
        "--collection-id",
        type=int,
        required=False,
        help="Rimworld mods collection id.",
    )

    output_dir_group = parser.add_mutually_exclusive_group()
    output_dir_group.add_argument(
        "-o",
        "--output-dir",
        type=Path,
        required=False,
        help="Mod list file save directory.",
    )
    output_dir_group.add_argument(
        "--known-output-dir",
        type=str,
        choices=["default"],
        required=False,
        help=f"""
        A known location for the mods list save.
        default - Default RimWorld mod lists directory (C:\\Users\\USER\\{default_mod_list_relative_dir})
        """,
    )

    parser.add_argument("-n", "--name", type=str, required=False, help="Mod list name.")


class Mod:
    def __init__(self, steam_id: str, package_id: str, name: str):
        self.steam_id = steam_id
        self.package_id = package_id
        self.name = name


def get_default_mod_lists_dir() -> Path:
    return Path.home() / default_mod_list_relative_dir


def get_id_from_url(url: str) -> int | None:
    match = re.search(r"[?&]id=(\d+)", url)
    if match:
        return int(match.group(1))
    return None


def get_input(prompt: str, validate: Callable[[str], bool]) -> str:
    prompt = prompt + ": "
    while True:
        val = input(prompt)
        if validate(val):
            return val


def is_valid_collection_url_or_id(val: str) -> bool:
    if len(val) == 0:
        return False

    if val.isnumeric():
        return True
    else:
        match = re.search(r"[?&]id=(\d+)", val)
        return match is not None


def validate_collection_url(val: str) -> None:
    match = re.search(r"[?&]id=(\d+)", val)
    if match is None:
        raise argparse.ArgumentTypeError(
            'Invalid mods collection url, it must contain "?id=NUMBERS", was ' + val
        )


def get_steam_dir() -> Path | None:
    current_os = platform.system()

    if current_os == "Windows":
        import winreg

        registry_paths = [
            (winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam"),
            (winreg.HKEY_LOCAL_MACHINE, r"Software\Valve\Steam"),
            (
                winreg.HKEY_LOCAL_MACHINE,
                r"Software\Wow6432Node\Valve\Steam",
            ),
        ]

        for root, subkey in registry_paths:
            try:
                with winreg.OpenKey(root, subkey) as key:
                    path_str, _ = winreg.QueryValueEx(key, "SteamPath")
                    steam_path = Path(path_str)
                    if steam_path.exists():
                        return steam_path
            except FileNotFoundError:
                continue

        program_files = Path(
            os.environ.get("ProgramFiles(x86)", "C:\\Program Files (x86)")
        )
        default_win = program_files / "Steam"
        if default_win.exists():
            return default_win

    elif current_os == "Darwin":
        mac_path = Path.home() / "Library/Application Support/Steam"
        if mac_path.exists():
            return mac_path

    elif current_os == "Linux":
        linux_paths = [
            Path.home() / ".local/share/Steam",
            Path.home() / ".steam/steam",
            Path.home() / ".var/app/com.valvesoftware.Steam/.local/share/Steam",
        ]
        for path in linux_paths:
            if path.exists():
                return path

    return None


def get_mods_ids_in_collection(api: WebAPI, id: int) -> Iterable[str]:
    params = {"collectioncount": 1, "publishedfileids": [id]}

    try:
        response = api.ISteamRemoteStorage.GetCollectionDetails(**params)  # pyright: ignore[reportAttributeAccessIssue]

        collection_details = response.get("response", {}).get("collectiondetails", [])

        if collection_details and "children" in collection_details[0]:
            children = collection_details[0]["children"]

            mod_ids = [item["publishedfileid"] for item in children]
            return mod_ids

        else:
            print(f"Collection with id {id} is empty or not found.")

    except Exception as e:
        error(f"Error while processing the request: {e}")
    return []


def get_rimworld_dir() -> Path:
    global steam_dir
    if steam_dir is None:
        steam_dir = get_steam_dir()
        if steam_dir is None:
            raise FileNotFoundError("Steam directory not found")

    rimworld_manifest_path = steam_dir / f"steamapps/appmanifest_{rimworld_game_id}.acf"
    if not rimworld_manifest_path.exists():
        raise FileNotFoundError(
            f'RimWorld appmanifest not found at "{rimworld_manifest_path}"'
        )

    dir_prop_name = "installdir"

    with rimworld_manifest_path.open("r") as f:
        for line in f:
            index: int
            try:
                index = line.index(dir_prop_name)
            except ValueError:
                continue

            index += len(dir_prop_name) + 1
            match = re.search(r'"(.*?)"', line[index:])
            relative_dir: str
            if match:
                relative_dir = match.group(1)
            else:
                raise LookupError(
                    f'"{dir_prop_name}" property in "{rimworld_manifest_path}" is not contain path'
                )

            return steam_dir / "steamapps\\common" / relative_dir

    raise LookupError(
        f'"{dir_prop_name}" not found in appmanifest file at "{rimworld_manifest_path}"'
    )


def get_rimworld_version() -> str:
    global rimworld_dir
    if rimworld_dir is None:
        rimworld_dir = get_rimworld_dir()

    version_file_path = rimworld_dir / "Version.txt"
    with version_file_path.open("r") as f:
        rimworld_version = f.readline()
        if len(rimworld_version) == 0 or rimworld_version.isspace():
            raise LookupError(f'Version file is empty at "{version_file_path}"')

        return rimworld_version.strip()


def get_mods(mods_dir: Path, mod_steam_ids: Iterable[str]) -> Iterable[Mod]:
    for steam_id in mod_steam_ids:
        mod_dir = mods_dir / str(steam_id)

        if not mod_dir.exists():
            warning(
                f'Missing mod, maybe is not downloaded. Mod id: {steam_id}, path: "{mod_dir}"'
            )
            continue

        about_path = mod_dir / "About\\About.xml"
        if not about_path.exists():
            warning(
                f'Mod About.xml not exists. Mod id: {steam_id}, path: "{about_path}"'
            )
            continue

        tree = xml.parse(about_path)
        root = tree.getroot()
        id_element = root.find("packageId")
        if (
            id_element is None
            or id_element.text is None
            or len(id_element.text) == 0
            or id_element.text.isspace()
        ):
            warning(
                f'"packageId" element not found or is empty in About.xml. Mod id: {steam_id}, path: {about_path}'
            )
            continue

        name_element = root.find("name")
        if (
            name_element is None
            or name_element.text is None
            or len(name_element.text) == 0
            or name_element.text.isspace()
        ):
            warning(
                f'"name" element not found or is empty in About.xml. Mod id: {steam_id}, path: {about_path}'
            )
            continue

        package_id = id_element.text.lower()
        yield Mod(steam_id, package_id, name_element.text)


def write_mod_list(mods: Iterable[Mod], file_path: Path) -> None:
    root = xml.Element("savedModList")

    # Meta
    meta = xml.Element("meta")
    root.append(meta)

    game_version = xml.Element("gameVersion")
    game_version.text = get_rimworld_version()
    meta.append(game_version)

    meta_mod_ids = xml.Element("modIds")
    meta.append(meta_mod_ids)

    meta_mod_steam_ids = xml.Element("modSteamIds")
    meta.append(meta_mod_steam_ids)

    meta_mod_names = xml.Element("modNames")
    meta.append(meta_mod_names)

    # Mod list
    mod_list = xml.Element("modList")
    root.append(mod_list)

    mod_list_ids = xml.Element("ids")
    mod_list.append(mod_list_ids)

    mod_list_names = xml.Element("names")
    mod_list.append(mod_list_names)

    for mod in mods:
        # Package id
        package_id_el = xml.Element("li")
        package_id_el.text = mod.package_id

        meta_mod_ids.append(package_id_el)
        mod_list_ids.append(package_id_el)

        # Steam id
        steam_id_el = xml.Element("li")
        steam_id_el.text = mod.steam_id

        meta_mod_steam_ids.append(steam_id_el)

        # Name
        name_el = xml.Element("li")
        name_el.text = mod.name

        meta_mod_names.append(name_el)
        mod_list_names.append(name_el)

    tree = xml.ElementTree(root)
    xml.indent(tree, space="\t", level=0)
    tree.write(file_path, encoding="utf-8", xml_declaration=True)


if __name__ == "__main__":
    main()
