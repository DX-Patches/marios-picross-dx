# Building Mario's Picross DX

The build reads the original ROM, assembles the color engine with RGBDS, and writes the patched ROM (`mpicross-dx.gbc`) and both patches to `project-data/mpicross/build/`. It applies each patch to the original ROM and compares the result with the ROM it built. Run the commands from the repository's root folder.

1. Install [RGBDS](https://rgbds.gbdev.io/) (`rgbasm` and `rgblink`), Python 3, and [Pillow](https://python-pillow.org/). The patch was built with RGBDS 1.0.4.
2. Put the ROM in `project-data/roms/mpicross/` under its file name above, or give its path to the build.
3. Build:

   ```sh
   python3 mpicross/build.py
   ```

   `--title sky` or `--title sun` picks another background for the title (`skin` is the default), `--dx-line-ends above` puts a short red line above the white line beside DX instead of reddening its ends, `--helmet red` gives Mario a red helmet, and `--out DIR` writes the build somewhere else.

The build also reads recordings of the original's screens from `project-data/mpicross/snapshots/`. They're made from the ROM, so they aren't in the repository. The build records the title and one of the select screens itself the first time, but the recording of the four select screens (`select_snaps.json`) has no tool here that makes it.
