#!/bin/bash
# Regenerate the Core Ink schematic excerpts and the block diagram, check
# them (ERC) and export them to ../img. Needs KiCad 10 (Flatpak here; set
# KC to your kicad-cli otherwise) and uv.
set -e
cd "$(dirname "$0")"
KC=${KC:-"flatpak run --command=kicad-cli org.kicad.KiCad"}
python3 gen.py .
python3 block.py ../img/coreink-block-diagram.svg
mkdir -p out
for f in coreink-power coreink-wake; do
  $KC sch erc --severity-all --exit-code-violations -o out/$f-erc.rpt $f.kicad_sch
  $KC sch export netlist --format kicadsexpr -o out/$f.net $f.kicad_sch >/dev/null
  $KC sch export svg --exclude-drawing-sheet --no-background-color -o out $f.kicad_sch >/dev/null
  uv run -q --no-project --with cairosvg --with pillow python crop.py out/$f.svg ../img/$f-sch.svg
done
python3 nets.py out/coreink-power.net out/coreink-wake.net > netlist.txt
echo "nets: netlist.txt (compare against the original schematic)"
