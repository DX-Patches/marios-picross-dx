# Mario's Picross DX

A Game Boy Color colorization of *Mario's Picross*, the 1995 picture puzzle game for the Game Boy by Nintendo, Jupiter, and Ape. This patch colors the title, the menus, the three courses' select screens, the puzzles with Mario's portrait, and the Time Trial ranking. Every screen keeps the original drawing pixel for pixel. The patched game plays on a Game Boy Color only. This is an IPS and BPS patch for the original ROM.

<p align="center"><img src="mpicross/images/title.png" width="320" height="288" alt="The title screen: Mario's face up close in his own skin tone, with blue eyes and a big shaded nose, over a cobalt plaque with MARIO'S in white, PICROSS in yellow, and a small DX mark on its bottom edge. The copyright lines are below."></p>

## Screenshots

<p align="center">
  <img src="mpicross/images/course_select.png" width="320" height="288" alt="Course Select: two sandstone pillars carved with Mario's face on either side of a KINOKO plaque in red with a mushroom, and a STAR plaque in gray stone."><br>
  <em>Course Select, between two sandstone pillars carved with Mario's face.</em>
</p>

<p align="center">
  <img src="mpicross/images/easy_select.png" width="320" height="288" alt="Select a Problem for Easy Picross: a brown record plaque and the grid of puzzles, over a desert of sand pyramids, green palms, and the sphinx, with Yoshi in green with orange spikes on the EASY PICROSS sign."><br>
  <em>Choosing an Easy Picross puzzle, over a desert of pyramids and palms.</em>
</p>

<p align="center">
  <img src="mpicross/images/kinoko_play.png" width="320" height="288" alt="A 15x15 Kinoko puzzle: Mario's portrait beside the column clues on cream stripes, and the light board divided by dark lines in a sandstone brick frame."><br>
  <em>A 15x15 Kinoko puzzle, with Mario's portrait.</em>
</p>

## Patching

1. Find your own copy of the ROM.
   - File: `Mario's Picross (USA, Europe) (SGB Enhanced).gb`
   - CRC32: `F2D652AD`
   - SHA-1: `9712f37171b8a0cdc99a60170ea7b2aed161195e`
2. Download `mpicross-dx.bps` or `mpicross-dx.ips` from the [latest release](https://github.com/DX-Patches/marios-picross-dx/releases/latest). Use the BPS patch if your patcher supports it.
3. Apply it with a patcher, such as [Rom Patcher JS](https://www.marcrobledo.com/RomPatcher.js/) in a browser or [Floating IPS](https://github.com/Alcaro/Flips). The BPS patch refuses a ROM that isn't the one above. The IPS patch doesn't check.
4. Check the result. The build names it `mpicross-dx.gbc`. The current build has CRC32 `FA0F3AFE` and SHA-1 `a3492937659baa0160931c7205dd781644c4fc50`.

## Playing

The patched ROM is 512 KB, twice the size of the original, and still uses the MBC1 mapper with its battery save. It needs a Game Boy Color, or an emulator or flash cart that runs Game Boy Color games. A Game Boy Advance plays Game Boy Color games too.

## Building

To build the patch yourself, see [BUILDING.md](mpicross/BUILDING.md).

## Credits

- **Mario's Picross** by Nintendo, Jupiter, and Ape
- **RGBDS** by gbdev, the assembler and linker
- **mGBA** by endrift, the emulator it was tested in
- **PyBoy** by Mads Ynddal, the emulator that runs the random play and the sprite and portrait checks

## License

Mario's Picross DX is free software under the [GNU General Public License, version 3 or later](LICENSE).

Mario's Picross DX isn't affiliated with Nintendo, Jupiter, or Ape.

---

*This project was made with AI assistance. For more information, see [my AI usage statement](https://github.com/cmyksoda/cmyksoda/blob/main/AI_USAGE.md).*
