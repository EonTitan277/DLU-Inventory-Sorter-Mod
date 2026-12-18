#!/usr/bin/env python3
"""Add the Inventory Sorter item to cdclient.fdb or CDServer.sqlite."""

from __future__ import annotations

import argparse
import errno
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

DEFAULT_ITEM_ID = 17000
ICON_ASSET = r"..\..\textures\ui\inventory\misc\inventory_sorter.dds"


class PatchError(RuntimeError):
    pass


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Add the Inventory Sorter item to a CD database.",
    )
    parser.add_argument(
        "--directory",
        type=Path,
        default=Path(__file__).resolve().parent,
        help="Directory containing CDServer.sqlite and cdclient.fdb.",
    )
    parser.add_argument(
        "--assembly-manifest",
        type=Path,
        help="Path to LCDR Assembly/modules/fdb/Cargo.toml.",
    )
    parser.add_argument(
        "--target",
        choices=("cdclient", "cdserver", "both"),
        help="Database to patch (cdclient, cdserver, or both).",
    )
    parser.add_argument(
        "--item-id",
        type=int,
        help="Positive LOT/item ID for the Inventory Sorter.",
    )
    arguments = parser.parse_args()
    if len(sys.argv) == 1:
        parser.print_help()
        arguments.show_help = True
    else:
        arguments.show_help = False
    return arguments


def run_cargo(manifest: Path, example: str, *arguments: Path) -> None:
    cargo = shutil.which("cargo")
    if cargo is None:
        raise PatchError("Cargo is required but was not found on PATH.")
    command = [
        cargo,
        "run",
        "--quiet",
        "--features",
        "store,sqlite",
        "--example",
        example,
        "--manifest-path",
        str(manifest),
        "--",
        *(str(argument) for argument in arguments),
    ]
    result = subprocess.run(command, check=False)
    if result.returncode != 0:
        raise PatchError(f"Cargo conversion failed: {example}")


def item_id_exists(connection: sqlite3.Connection, item_id: int) -> bool:
    row = connection.execute(
        """
        SELECT EXISTS (
            SELECT 1 FROM Objects WHERE id = ?
            UNION ALL
            SELECT 1 FROM ComponentsRegistry
                WHERE id = ? AND component_type IN (2, 11)
            UNION ALL
            SELECT 1 FROM LootTable
                WHERE itemid = ? AND LootTableIndex IN (65, 190)
        )
        """,
        (item_id, item_id, item_id),
    ).fetchone()
    return bool(row[0])


def next_id(connection: sqlite3.Connection, table: str, column: str) -> int:
    allowed = {
        ("RenderComponent", "id"),
        ("ItemComponent", "id"),
        ("LootTable", "id"),
        ("Icons", "IconID"),
    }
    if (table, column) not in allowed:
        raise ValueError("Unexpected table or column")
    row = connection.execute(
        f"SELECT COALESCE(MAX({column}), 0) + 1 FROM {table}"
    ).fetchone()
    return int(row[0])


def patch_database(connection: sqlite3.Connection, item_id: int) -> None:
    render_id = next_id(connection, "RenderComponent", "id")
    item_component_id = next_id(connection, "ItemComponent", "id")
    loot_a_id = next_id(connection, "LootTable", "id")
    loot_b_id = loot_a_id + 1
    icon_id = next_id(connection, "Icons", "IconID")

    connection.execute(
        """
        INSERT INTO Objects
            (id, name, placeable, type, description, localize, npcTemplateID,
             displayName, interactionDistance, nametag, _internalNotes,
             locStatus, gate_version, HQ_valid)
        VALUES (?, 'inventory_sorter', 0, 'Loot',
                ?, 1, 0, ?,
                0, 0, '', 2, '1', 1)
        """,
        (
            item_id,
            f"Objects_{item_id}_description",
            f"Objects_{item_id}_name",
        ),
    )
    connection.execute(
        "INSERT INTO Icons (IconID, IconPath, IconName) VALUES (?, ?, ?)",
        (icon_id, ICON_ASSET, "inventory_sorter"),
    )
    connection.execute(
        """
        INSERT INTO RenderComponent (id, render_asset, icon_asset, IconID)
        VALUES (?, '', ?, ?)
        """,
        (render_id, ICON_ASSET, icon_id),
    )
    connection.execute(
        """
        INSERT INTO ItemComponent
            (id, equipLocation, baseValue, isKitPiece, rarity, itemType,
             itemInfo, inLootTable, inVendor, isUnique, isBOP, isBOE,
             stackSize, readyForQA, locStatus)
        VALUES (?, '', 500, 0, 2, 14, 1, 1, 1, 1, 0, 0, 1, 1, 2)
        """,
        (item_component_id,),
    )
    connection.executemany(
        "INSERT INTO ComponentsRegistry (id, component_type, component_id) VALUES (?, ?, ?)",
        ((item_id, 2, render_id), (item_id, 11, item_component_id)),
    )
    connection.execute(
        "DELETE FROM ObjectSkills WHERE objectTemplate = ?", (item_id,)
    )
    connection.executemany(
        """
        INSERT INTO LootTable
            (itemid, LootTableIndex, id, MissionDrop, sortPriority)
        VALUES (?, ?, ?, 0, 999)
        """,
        ((item_id, 65, loot_a_id), (item_id, 190, loot_b_id)),
    )


def patch_sqlite_database(database: Path, item_id: int) -> None:
    connection = sqlite3.connect(database)
    try:
        connection.execute("BEGIN")
        if item_id_exists(connection, item_id):
            connection.rollback()
            raise PatchError(
                f"Item ID {item_id} already has records in {database.name}. No changes were made."
            )
        patch_database(connection, item_id)
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def prompt_for_item_id() -> int:
    try:
        value = input(
            f"Enter the item ID for Inventory Sorter (press Enter for {DEFAULT_ITEM_ID}): "
        ).strip()
    except EOFError as error:
        raise PatchError("Run this script in a terminal to enter an item ID.") from error
    if not value:
        return DEFAULT_ITEM_ID
    try:
        item_id = int(value)
    except ValueError as error:
        raise PatchError("The item ID must be a positive integer.") from error
    if item_id <= 0:
        raise PatchError("The item ID must be a positive integer.")
    return item_id


def prompt_for_target() -> str:
    try:
        value = input(
            "Database to patch (1=cdclient.fdb, 2=CDServer.sqlite, 3=both) [3]: "
        ).strip()
    except EOFError as error:
        raise PatchError("Run this script in a terminal to choose a database.") from error
    choices = {"": "both", "1": "cdclient", "2": "cdserver", "3": "both"}
    if value not in choices:
        raise PatchError("Choose 1, 2, or 3.")
    return choices[value]


def patch_cdclient(directory: Path, manifest: Path, item_id: int) -> None:
    client_fdb = directory / "cdclient.fdb"
    if not client_fdb.is_file():
        raise PatchError(f"Missing cdclient.fdb: {client_fdb}")

    with tempfile.TemporaryDirectory(
        prefix="inventory-sorter-",
        dir=directory,
    ) as temporary_directory:
        temporary_path = Path(temporary_directory)
        temporary_database = temporary_path / "cdclient.sqlite"
        run_cargo(manifest, "fdb-to-sqlite", client_fdb, temporary_database)
        patch_sqlite_database(temporary_database, item_id)
        temporary_fdb = temporary_path / "cdclient.fdb"
        run_cargo(manifest, "sqlite-to-fdb", temporary_database, temporary_fdb)
        try:
            os.replace(temporary_fdb, client_fdb)
        except OSError as error:
            if getattr(error, "winerror", None) != 17 and error.errno != errno.EXDEV:
                raise
            shutil.copyfile(temporary_fdb, client_fdb)
            temporary_fdb.unlink()


def patch_cdserver(directory: Path, item_id: int) -> None:
    server_database = directory / "CDServer.sqlite"
    if not server_database.is_file():
        raise PatchError(f"Missing CDServer.sqlite: {server_database}")
    patch_sqlite_database(server_database, item_id)


def main() -> int:
    arguments = parse_args()
    if getattr(arguments, "show_help", False):
        return 0

    directory = arguments.directory.expanduser().resolve()
    target = arguments.target or prompt_for_target()
    item_id = arguments.item_id or prompt_for_item_id()
    if item_id <= 0:
        raise PatchError("The item ID must be a positive integer.")

    if target in ("cdserver", "both"):
        server_database = directory / "CDServer.sqlite"
        if not server_database.is_file():
            raise PatchError(f"Missing CDServer.sqlite: {server_database}")
        if target == "both":
            connection = sqlite3.connect(server_database)
            try:
                if item_id_exists(connection, item_id):
                    raise PatchError(
                        f"Item ID {item_id} already has records in CDServer.sqlite. "
                        "No changes were made."
                    )
            finally:
                connection.close()

    if target in ("cdclient", "both"):
        if arguments.assembly_manifest is None:
            raise PatchError(
                "--assembly-manifest is required when patching cdclient.fdb."
            )
        manifest = arguments.assembly_manifest.expanduser().resolve()
        if not manifest.is_file():
            raise PatchError(f"Missing Assembly manifest: {manifest}")
        patch_cdclient(directory, manifest, item_id)
        print(f"Patched cdclient.fdb in {directory}")

    if target in ("cdserver", "both"):
        patch_cdserver(directory, item_id)
        print(f"Patched CDServer.sqlite in {directory}")

    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (PatchError, OSError, EOFError, sqlite3.Error, subprocess.SubprocessError) as error:
        print(f"Error: {error}", file=sys.stderr)
        raise SystemExit(1) from error
