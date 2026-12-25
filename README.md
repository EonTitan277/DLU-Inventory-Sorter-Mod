# 📦 DLU Inventory Sorter Mod

>I will no longer keep this mod up to date. Use [LU Client Inventory Sorter](https://github.com/EonTitan277/LU_Client_Inventory_Sorter) instead.

DLU Inventory Sorter Mod adds a new item that rearranges a player's backpack when double-clicked.

## 🔧 What it does

- Sorts the Items bag into these categories:
  1. ❤️‍🩹 Healing items
  2. 🛡️ Armor-restoring items
  3. 💡 Imagination-restoring items
  4. 🧩 Miscellaneous items
  5. 🧰 Gear
  6. ⚔️ Weapons
- Places the Inventory Sorter item in the first slot.
- Orders items alphabetically within each category.
- Keeps existing stack counts unchanged. It does not merge or split stacks.
- Reassigns items to sequential backpack slots so the sorted order is reflected by the client.

## ✅ Requirements

- 🐍 Python
- 👷 [lcdr's Assembly](https://github.com/lcdr/Assembly)
- 📂 Unpacked LU Client
- 🖥️ [DarkflameServer](https://github.com/DarkflameUniverse/DarkflameServer) Installation (commit **def1a30**)

## 📥 How to install

1. Copy the contents of the `client_patch` folder into your unpacked LU client folder.
   - If you have a `client` folder inside your unpacked LU client folder, then paste the contents of `client_patch` there too.
2. Copy `cdclient.fdb` from your unpacked LU client's `res` folder and paste it in this mod's root folder (next to the `README.md` file).
   - Make sure `cdclient.fdb` is not Read-only.
3. Copy `locale.xml` from the unpacked LU client's `locale` folder and paste it in this mod's root folder.
4. Copy `CDServer.sqlite` from your pre-configured/pre-built DLU server's `res` folder and paste it in this mod's root folder.
5. Open a terminal in this mod's root folder and run:

   ```powershell
   python database_patcher.py --assembly-manifest "path\to\LCDR\Assembly\modules\fdb\Cargo.toml"
   ```

   Choose both databases when prompted and enter the same item LOT for both. The Assembly manifest is required because the script uses it to convert the FDB database file.
6. Run `python locale_patcher.py` and enter the same item LOT.
7. Run `python dlu_item-id_patcher.py --server-directory "path\to\your\DarkflameServer\source\directory"`. The script copies the modded server files into that source tree.

Use the default LOT of `18000` throughout unless you intentionally require a different one.

**After patching**:
- Replace the original client/server *database* and *locale* files with the patched copies and restart the DLU server.