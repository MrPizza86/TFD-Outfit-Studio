# TFD Outfit Studio

Edit, import and make outfits for The First Descendant.

![Cover](docs/1.jpg)

| | |
|---|---|
| ![](docs/2.jpg) | ![](docs/3.jpg) |
| ![](docs/4.jpg) | ![](docs/5.jpg) |
| ![](docs/6.jpg) | ![](docs/7.jpg) |

## Need

- Windows 10 or 11
- The First Descendant
- [TFD Offline](https://github.com/Auth3r/TFD-offline) 0.7.3
- Blender (tested with 5.1), for importing and cutting

## Install

1. Unpack `TFD Outfit Studio.zip` and open `TFD Outfit Studio.exe`
2. Settings: pick your TFD Offline folder, press Install next to Mod loader

Only want to wear mods? Unpack `TFD Offline Mod Loader.zip`, open `Mod Loader Setup.exe`, then put mods into `TFD Offline\mods`.

## Run from source

Python 3.13:

```
pip install -r requirements.txt
python start.py
```

## Build the zips

```
python release.py
```

## License

GPL 3. Not made or supported by Nexon or the TFD Offline team.
