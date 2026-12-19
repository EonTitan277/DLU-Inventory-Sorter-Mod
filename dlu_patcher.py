#!/usr/bin/env python3
"""Install Inventory Sorter server patches or change their LOT."""

from __future__ import annotations

import argparse
import difflib
import re
import shutil
import sys
from pathlib import Path
from typing import List, Optional, Tuple

DEFAULT_ITEM_ID = 18000
SERVER_PATCH_DIRECTORY = Path(__file__).resolve().parent / "server_patch"
SERVER_SOURCE_PATTERNS = {
    Path("dGame/dGameMessages/GameMessages.cpp"): (
        (r"^[ \t]*if\s*\(itemLot\s*==\s*", r"(?=[ \t]*\)\s*\{)", 1),
    ),
    Path("dGame/dInventory/Inventory.cpp"): (
        (
            r"^[ \t]*const bool lhsIsSorter = lhs\.item->GetLot\(\)\s*==\s*",
            r"(?=[ \t]*;)",
            1,
        ),
        (
            r"^[ \t]*const bool rhsIsSorter = rhs\.item->GetLot\(\)\s*==\s*",
            r"(?=[ \t]*;)",
            1,
        ),
    ),
    Path("tests/dGameTests/dComponentsTests/InventoryGroupTests.cpp"): (
        (
            r"^[ \t]*AddItemLot\(",
            r'(?=[ \t]*,[ \t]*1,[ \t]*eItemType::CONSUMABLE,[ \t]*"Inventory Sorter"\))',
            1,
        ),
        (
            r"^[ \t]*AddItemLot\(",
            r"(?=[ \t]*,[ \t]*10[ \t]*\))",
            1,
        ),
        (
            r"^[ \t]*AddItemBehavior\(",
            r"(?=[ \t]*,[ \t]*3000,[ \t]*4000,[ \t]*BehaviorTemplate::HEAL\))",
            1,
        ),
        (
            r"^[ \t]*inventory->AddItem\(",
            r"(?=[ \t]*,[ \t]*1,[ \t]*eLootSourceType::NONE,[ \t]*eInventoryType::ITEMS\))",
            1,
        ),
        (
            r"^[ \t]*inventory->AddItem\(",
            r"(?=[ \t]*,[ \t]*15,[ \t]*eLootSourceType::NONE,[ \t]*eInventoryType::ITEMS\))",
            1,
        ),
        (
            r"^[ \t]*EXPECT_EQ\(slots\.at\(0\)->GetLot\(\),\s*",
            r"(?=[ \t]*\))",
            1,
        ),
        (r"^[ \t]*if\s*\(item->GetLot\(\)\s*==\s*", r"(?=[ \t]*\))", 1),
    ),
}


class PatchError(RuntimeError):
    pass


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Copy Inventory Sorter server patches or change their LOT.",
    )
    parser.add_argument(
        "--server-directory",
        type=Path,
        help="DarkflameServer source directory to copy patches to or change IDs in.",
    )
    parser.add_argument(
        "--change-id",
        action="store_true",
        help="Change the Inventory Sorter LOT in existing server source files instead of copying mod files.",
    )
    parser.add_argument(
        "--old-item-id",
        type=int,
        help="Existing Inventory Sorter LOT in the server sources.",
    )
    parser.add_argument(
        "--item-id",
        type=int,
        help="New Inventory Sorter LOT.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show the proposed changes without modifying any files.",
    )
    arguments = parser.parse_args()
    if not arguments.change_id and (
        arguments.old_item_id is not None or arguments.item_id is not None
    ):
        parser.error("--old-item-id and --item-id require --change-id.")
    if len(sys.argv) == 1:
        parser.print_help()
        arguments.show_help = True
    else:
        arguments.show_help = False
    return arguments


def prompt_integer(prompt: str, default: Optional[int] = None) -> int:
    try:
        value = input(prompt).strip()
    except EOFError as error:
        raise PatchError("Run this script in a terminal to enter IDs.") from error
    if not value and default is not None:
        return default
    try:
        item_id = int(value)
    except ValueError as error:
        raise PatchError("The item ID must be a positive integer.") from error
    if item_id <= 0:
        raise PatchError("The item ID must be a positive integer.")
    return item_id


def prompt_for_server_directory() -> Path:
    try:
        value = input("DarkflameServer source directory: ").strip()
    except EOFError as error:
        raise PatchError("Run this script in a terminal to enter a path.") from error
    if not value:
        raise PatchError("A DarkflameServer source directory is required.")
    return Path(value).expanduser().resolve()


def copy_server_patch(server_directory: Path, dry_run: bool) -> None:
    if not SERVER_PATCH_DIRECTORY.is_dir():
        raise PatchError(f"Missing server patch directory: {SERVER_PATCH_DIRECTORY}")
    if not server_directory.is_dir():
        raise PatchError(f"Server directory does not exist: {server_directory}")

    files = sorted(path for path in SERVER_PATCH_DIRECTORY.rglob("*") if path.is_file())
    if not files:
        raise PatchError(f"No server patch files found in {SERVER_PATCH_DIRECTORY}")

    relative_paths = [path.relative_to(SERVER_PATCH_DIRECTORY) for path in files]
    if dry_run:
        for relative_path in relative_paths:
            print(f"Would copy {relative_path} to {server_directory / relative_path}")
        print("Dry run: no files were copied.")
        return

    for source, relative_path in zip(files, relative_paths):
        destination = server_directory / relative_path
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)
    print(f"Copied {len(files)} modded server files to {server_directory}.")


def patch_server_item_id(
    server_directory: Path,
    old_item_id: int,
    new_item_id: int,
) -> List[Tuple[Path, str, int, str]]:
    pending_writes: List[Tuple[Path, str, int, str]] = []

    for relative_path, pattern_specs in SERVER_SOURCE_PATTERNS.items():
        path = server_directory / relative_path
        if not path.is_file():
            raise PatchError(f"Missing server source file: {path}")

        with path.open("r", encoding="utf-8", newline="") as source_file:
            original = source_file.read()

        updated = original
        replacement_count = 0
        for prefix, suffix, expected_count in pattern_specs:
            old_pattern = re.compile(
                rf"(?m)({prefix}){re.escape(str(old_item_id))}(?![\w.]){suffix}"
            )
            target_pattern = re.compile(
                rf"(?m)({prefix}){re.escape(str(new_item_id))}(?![\w.]){suffix}"
            )
            old_matches = list(old_pattern.finditer(updated))
            target_count = len(target_pattern.findall(updated))

            if old_item_id == new_item_id:
                found_count = target_count
            else:
                found_count = len(old_matches) + target_count

            if found_count != expected_count:
                raise PatchError(
                    f"Expected {expected_count} exact Inventory Sorter LOT "
                    f"reference(s) in {path}, found {found_count} for LOT "
                    f"{old_item_id} or {new_item_id}."
                )

            if old_item_id != new_item_id:
                updated, count = old_pattern.subn(
                    lambda match: f"{match.group(1)}{new_item_id}",
                    updated,
                )
                replacement_count += count

        if replacement_count:
            diff = "".join(
                difflib.unified_diff(
                    original.splitlines(keepends=True),
                    updated.splitlines(keepends=True),
                    fromfile=str(relative_path),
                    tofile=f"{relative_path} (proposed)",
                )
            )
            pending_writes.append((path, updated, replacement_count, diff))

    return pending_writes


def main() -> int:
    arguments = parse_args()
    if getattr(arguments, "show_help", False):
        return 0

    server_directory = (
        arguments.server_directory.expanduser().resolve()
        if arguments.server_directory is not None
        else prompt_for_server_directory()
    )
    if not arguments.change_id:
        copy_server_patch(server_directory, arguments.dry_run)
        return 0

    old_item_id = (
        arguments.old_item_id
        if arguments.old_item_id is not None
        else prompt_integer(
            "Enter the old LOT currently used in the server source files: "
        )
    )
    new_item_id = (
        arguments.item_id
        if arguments.item_id is not None
        else prompt_integer(
            f"Enter the new LOT (press Enter for {DEFAULT_ITEM_ID}): ",
            default=DEFAULT_ITEM_ID,
        )
    )

    if old_item_id <= 0 or new_item_id <= 0:
        raise PatchError("Both item IDs must be positive integers.")

    planned_changes = patch_server_item_id(
        server_directory,
        old_item_id,
        new_item_id,
    )
    if arguments.dry_run:
        if planned_changes:
            for _, _, _, diff in planned_changes:
                print(diff, end="")
            print("Dry run: no files were changed.")
        else:
            print(
                f"Server source files already use LOT {new_item_id}; "
                "no replacements were needed."
            )
        return 0

    if planned_changes:
        for path, updated, _, _ in planned_changes:
            with path.open("w", encoding="utf-8", newline="") as source_file:
                source_file.write(updated)
        details = ", ".join(
            f"{path.relative_to(server_directory)} ({count} replacements)"
            for path, _, count, _ in planned_changes
        )
        print(f"Patched DLU server LOT {old_item_id} to {new_item_id}: {details}")
    else:
        print(
            f"Server source files already use LOT {new_item_id}; "
            "no replacements were needed."
        )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (PatchError, OSError) as error:
        print(f"Error: {error}", file=sys.stderr)
        raise SystemExit(1) from error
