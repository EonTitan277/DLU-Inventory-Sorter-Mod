#!/usr/bin/env python3
"""Append Inventory Sorter phrases to a LEGO Universe locale.xml file."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Optional, Tuple

DEFAULT_ITEM_ID = 17000


class PatchError(RuntimeError):
    pass


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Append or update Inventory Sorter phrases in locale.xml.",
    )
    parser.add_argument(
        "--change-id",
        action="store_true",
        help="Change the IDs of existing Inventory Sorter locale phrases.",
    )
    return parser.parse_args()


def prompt_for_id(prompt: str, default: Optional[int] = None) -> int:
    try:
        suffix = f" (press Enter for {default})" if default is not None else ""
        value = input(f"{prompt}{suffix}: ").strip()
    except EOFError as error:
        raise PatchError("Run this script in a terminal to enter an item ID.") from error
    if not value:
        if default is not None:
            return default
        raise PatchError("The item ID must be a positive integer.")
    try:
        item_id = int(value)
    except ValueError as error:
        raise PatchError("The item ID must be a positive integer.") from error
    if item_id <= 0:
        raise PatchError("The item ID must be a positive integer.")
    return item_id


def prompt_for_item_id() -> int:
    return prompt_for_id(
        "Enter the item ID for locale phrases",
        default=DEFAULT_ITEM_ID,
    )


def append_phrases(locale_path: Path, item_id: int) -> Tuple[int, int]:
    if not locale_path.is_file():
        raise PatchError(f"Missing locale.xml: {locale_path}")

    with locale_path.open("r", encoding="utf-8", newline="") as locale_file:
        original = locale_file.read()

    description_id = f"Objects_{item_id}_description"
    name_id = f"Objects_{item_id}_name"
    for phrase_id in (description_id, name_id):
        if re.search(rf'<phrase\s+id=["\']{re.escape(phrase_id)}["\']', original):
            raise PatchError(
                f"Locale phrase {phrase_id} already exists in {locale_path}. "
                "No changes were made."
            )

    phrases_match = re.search(
        r"<phrases\b[^>]*count=\"([0-9]+)\"[^>]*>",
        original,
    )
    if phrases_match is None:
        raise PatchError(f"Could not find the <phrases> section in {locale_path}")

    closing_match = re.search(r"</phrases\s*>", original)
    if closing_match is None:
        raise PatchError(f"Could not find the end of the <phrases> section in {locale_path}")

    old_count = int(phrases_match.group(1))
    block = (
        f'        <phrase id="{description_id}">\n'
        '            <translation locale="en_US">Double-click to sort your items!</translation>\n'
        '            <translation locale="de_DE">Doppelklicken, um deine Gegenstände zu sortieren!</translation>\n'
        '            <translation locale="en_GB">Double-click to sort your items!</translation>\n'
        "        </phrase>\n"
        f'        <phrase id="{name_id}">\n'
        '            <translation locale="en_US">Inventory Sorter</translation>\n'
        '            <translation locale="de_DE">Inventarsortierer</translation>\n'
        '            <translation locale="en_GB">Inventory Sorter</translation>\n'
        "        </phrase>\n"
    )

    updated = original[: closing_match.start()] + block + original[closing_match.start():]
    updated = (
        updated[: phrases_match.start()]
        + re.sub(
            r'count="[0-9]+"',
            f'count="{old_count + 2}"',
            phrases_match.group(0),
            count=1,
        )
        + updated[phrases_match.end():]
    )

    with locale_path.open("w", encoding="utf-8", newline="") as locale_file:
        locale_file.write(updated)
    return old_count, old_count + 2


def change_phrase_id(locale_path: Path, old_item_id: int, new_item_id: int) -> None:
    if not locale_path.is_file():
        raise PatchError(f"Missing locale.xml: {locale_path}")
    if old_item_id == new_item_id:
        raise PatchError("The new item ID must be different from the old item ID.")

    with locale_path.open("r", encoding="utf-8", newline="") as locale_file:
        original = locale_file.read()

    phrase_patterns = {
        suffix: re.compile(
            rf'(<phrase\s+id=["\']){re.escape(f"Objects_{old_item_id}_{suffix}")}(["\'])'
        )
        for suffix in ("description", "name")
    }
    for suffix, pattern in phrase_patterns.items():
        old_count = len(pattern.findall(original))
        if old_count != 1:
            raise PatchError(
                f"Expected exactly one Objects_{old_item_id}_{suffix} phrase "
                f"in {locale_path}, found {old_count}. No changes were made."
            )
        new_phrase_id = f"Objects_{new_item_id}_{suffix}"
        if re.search(
            rf'<phrase\s+id=["\']{re.escape(new_phrase_id)}["\']',
            original,
        ):
            raise PatchError(
                f"Locale phrase {new_phrase_id} already exists in {locale_path}. "
                "No changes were made."
            )

    updated = original
    for suffix, pattern in phrase_patterns.items():
        new_phrase_id = f"Objects_{new_item_id}_{suffix}"
        updated = pattern.sub(rf"\g<1>{new_phrase_id}\g<2>", updated)

    with locale_path.open("w", encoding="utf-8", newline="") as locale_file:
        locale_file.write(updated)


def main() -> int:
    locale_path = Path(__file__).resolve().with_name("locale.xml")
    arguments = parse_args()
    if arguments.change_id:
        old_item_id = prompt_for_id("Enter the old item ID")
        new_item_id = prompt_for_id("Enter the new item ID")
        change_phrase_id(locale_path, old_item_id, new_item_id)
        print(
            f"Changed Inventory Sorter locale phrase IDs from LOT "
            f"{old_item_id} to {new_item_id} in {locale_path}."
        )
        return 0

    item_id = prompt_for_item_id()
    old_count, new_count = append_phrases(locale_path, item_id)
    print(
        f"Appended 2 phrases to {locale_path} "
        f"(phrase count {old_count} -> {new_count}, LOT {item_id})."
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (PatchError, OSError) as error:
        print(f"Error: {error}", file=sys.stderr)
        raise SystemExit(1) from error
