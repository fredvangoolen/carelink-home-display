# Housing for the display

A 3D-printed housing for the M5Stack Core Ink, with a name on the front.

| File | What |
|---|---|
| `CoreInk_Name.3mf` | front and back |
| `CoreInk_Name_front.3mf` | the front alone |
| `name_housing.py` | makes the same files with another name |

The front prints face down. The housing, the letters and their outline are
separate parts, colours 1, 2 and 3 in the slicer. They are 0.4 mm deep: two
layers of 0.2 mm.

## Another name

With [uv](https://docs.astral.sh/uv/), which fetches what the script needs:

```bash
cd docs/drawings
uv run name_housing.py Sam
```

Without uv: `pip install manifold3d matplotlib numpy`, then
`python3 name_housing.py Sam`. It writes `CoreInk_Sam.3mf` in the current
folder.

| Option | Does |
|---|---|
| `--size 6` | capitals 6 mm high. Default: as large as fits, at most 7.5 mm |
| `--colors 1` | one colour: letters only. Default `2`: letters and an outline |
| `--outline 1.2` | width of the outline in mm. Default 0.8 |
| `--font FILE` | a `.ttf` or `.otf` file. Default DejaVu Sans Bold |
| `--front-only` | the front without the back |
| `-o FILE` | another file name |
| `--preview PNG` | also draws the front as an image |

`""` as the name makes a front without one. A name that would touch a screw
hole, the window or an edge is refused, with the largest size that fits;
strokes thinner than a 0.4 mm nozzle give a warning.

Git ignores the files the script writes (`CoreInk_*.3mf`): real names do not
belong in this repository.
