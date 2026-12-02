#!/usr/bin/env bash
# Full rebuild from tools/design.py: library, schematic, placement, routing, pours, checks, JLC files.
# Pipeline after WLED-Mobos indoor-revA/tools/build.sh; needs the user-space toolchain in ~/eda.
#   BOARD_W / BOARD_H (mm) override the board size; PASSES the Freerouting pass limit.
set -euo pipefail
cd "$(dirname "$0")/.."
. ~/eda/env.sh
P=moto_ctl
FR=(~/eda/dl/jre/bin/java -Xmx600m -jar ~/eda/dl/fr/freerouting-2.6.0.jar --gui.enabled=false
    --usage_and_diagnostic_data.disable_analytics=true --router.max_threads=1
    --router.automatic_neckdown=false --router.autorouter.item_order_seed=42
    --router.optimizer.enabled=false)
[ "${1:-}" = "--skip-lib" ] || python3 tools/gen_lib.py 2>&1 | grep -v "memory leak"
python3 tools/gen_sch.py
python3 tools/gen_pcb.py place 2>&1 | grep -v "memory leak"
rm -f route/$P.ses
"${FR[@]}" -de route/$P.dsn -do route/$P.ses --router.autorouter.max_passes=${PASSES:-60} > route/freerouting.log 2>&1
grep -o "final score: [^,]*([^)]*)" route/freerouting.log | tail -1
python3 tools/gen_pcb.py finish 2>&1 | grep -v "memory leak"
mkdir -p checks
kicad-cli sch erc -o checks/erc.rpt $P.kicad_sch | tail -1
kicad-cli sch export netlist -o checks/$P.net $P.kicad_sch >/dev/null
python3 tools/check_netlist.py checks/$P.net | tail -1
kicad-cli pcb drc --schematic-parity -o checks/drc.rpt $P.kicad_pcb >/dev/null || true
grep -E "^\*\* Found" checks/drc.rpt

# ---- JLC files + documentation
python3 tools/gen_fab.py 2>&1 | grep -v "memory leak"
(unset PYTHONPATH; ~/stepvenv/bin/python tools/fix_steps.py >/dev/null 2>&1)   # align EasyEDA STEP bodies to their WRL
kicad-cli pcb export step --subst-models --include-silkscreen --include-soldermask -f \
    -o docs/moto_ctl_3D_assembly.step $P.kicad_pcb >/dev/null 2>&1
kicad-cli pcb export step --board-only --include-pads --include-silkscreen --include-soldermask -f \
    -o route/bare_board.step $P.kicad_pcb >/dev/null 2>&1
(unset PYTHONPATH; SP=tools/step_preview.py; PY=~/stepvenv/bin/python
 $PY $SP docs/moto_ctl_3D_assembly.step docs/pcb_3d.png >/dev/null 2>&1
 $PY $SP route/bare_board.step docs/pcb_3d_bare_top.png >/dev/null 2>&1
 $PY $SP route/bare_board.step docs/pcb_3d_bare_bottom.png -35 38 --bottom >/dev/null 2>&1)
kicad-cli sch export pdf -o docs/schematic.pdf $P.kicad_sch >/dev/null
python3 tools/assembly_drawing.py $P.kicad_pcb docs/assembly_top.pdf 2>&1 | grep -v "memory leak"
~/eda/venv/bin/python -I tools/raster.py docs/assembly_top.pdf docs/assembly_top.png 500 99 49 28 24
echo "fab/ and docs/ written"
