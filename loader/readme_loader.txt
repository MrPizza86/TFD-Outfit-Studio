TFD OFFLINE MOD LOADER 1.0
Loads outfit mods in TFD Offline.

YOU NEED
- TFD Offline 0.7.3, started at least once
- If you use TFD Outfit Studio you do not need this. Install the loader in its Settings instead.

INSTALL
1. Unpack the whole zip.
2. Close the game and TFD Offline.
3. Open "Mod Loader Setup.exe" and pick your TFD Offline folder. Windows may warn because the program is not signed: More info > Run anyway.

ADD A MOD
Put its files, or its whole folder, into TFD Offline\mods and start the game with TFD Offline.
Always all files of a mod: .pak .ucas .utoc, and .json when there is one.

REMOVE A MOD
Delete its files from TFD Offline\mods. New outfits get other names there (newskin_M001...). "New outfits.txt" says which is which.

After an update of TFD Offline: run the setup again.
To remove the loader: run the setup again and answer No, then Yes.

WHAT IT CHANGES
It adds 3 files, the folders "mods" and "modloader", and a few lines in backend\launcher_runtime.py. The game folder is not touched.
Before a new outfit is added to your save, the save is copied to TFD Offline\data\studio-backups.

Not made or supported by Nexon or by the TFD Offline team.
Free software under the GNU GPL 3, see LICENSE.txt. The source code is in the folder "files".
