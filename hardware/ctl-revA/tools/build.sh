#!/usr/bin/env bash
# Full rebuild from tools/design.py: library, schematic, placement, routing, pours, checks, JLC files.
# Pipeline after WLED-Mobos indoor-revA/tools/build.sh; needs the user-space toolchain in ~/eda.
#   BOARD_W / BOARD_H (mm) override the board size; PASSES the Freerouting pass limit.
set -euo pipefail
cd "$(dirname "$0")/.."
. ~/eda/env.sh
P=moto_ctl
# Freerouting 2.6 ignores the DSN via_at_smd/attach settings: these two flags are what keep vias out of
# SMD pads (moto-4L 2026-12-04 lesson; pcb-design-check skill, hard gate 1).
FR=(~/eda/dl/jre/bin/java -Xmx600m -jar ~/eda/dl/fr/freerouting-2.6.0.jar --gui.enabled=false
    --usage_and_diagnostic_data.disable_analytics=true --router.max_threads=1
    --router.automatic_neckdown=false --router.optimizer.enabled=false
    --router.autorouter.via_in_pad=false --router.autorouter.via_touching_pad=false)
VIPCHECK=~/.claude/skills/pcb-design-check/scripts/check_vias_in_pads.py
[ "${1:-}" = "--skip-lib" ] || python3 tools/gen_lib.py 2>&1 | grep -v "memory leak"
python3 tools/gen_sch.py
# Size loop: start at BOARD_W x BOARD_H; if no router seed gives a clean board, grow 1 mm per side
# (Scotty: never more than 2 mm per attempt). Seed loop: a seed is clean only with 0 unconnected,
# 0 DRC violations and 0 vias in component pads (U2's exposed-pad thermal vias are the only exception).
W0=${BOARD_W:-28}; H0=${BOARD_H:-24}; CLEAN=""   # 28 x 24: clean with seed 7 (2026-12-04)
for G in ${GROW_STEPS:-0 1 2 3}; do
    export BOARD_W=$(python3 -c "print($W0 + $G)") BOARD_H=$(python3 -c "print($H0 + $G)")
    echo "== board ${BOARD_W} x ${BOARD_H} mm"
    if ! python3 tools/gen_pcb.py place > route/place.log 2>&1; then
        grep -v "memory leak" route/place.log | tail -1; continue          # parts don't fit: next size
    fi
    grep -v "memory leak" route/place.log
    cp $P.kicad_pcb route/placed.kicad_pcb
    for SEED in ${SEEDS:-42 7 99 123 2024}; do
        rm -f route/$P.ses
        "${FR[@]}" --router.autorouter.item_order_seed=$SEED -de route/$P.dsn -do route/$P.ses \
            --router.autorouter.max_passes=${PASSES:-60} > route/freerouting.log 2>&1 || true
        echo "   seed $SEED: $(grep -o "final score: [^,]*([^)]*)" route/freerouting.log | tail -1)"
        [ -f route/$P.ses ] || continue
        cp route/placed.kicad_pcb $P.kicad_pcb            # every seed starts from the same unrouted board
        python3 tools/gen_pcb.py finish 2>&1 | grep -v "memory leak"
        kicad-cli pcb drc --schematic-parity -o route/drc_try.rpt $P.kicad_pcb >/dev/null || true
        grep -E "^\*\* Found" route/drc_try.rpt | tr '\n' ' '; echo
        if grep -q "Found 0 DRC violations" route/drc_try.rpt && grep -q "Found 0 unconnected" route/drc_try.rpt \
           && python3 $VIPCHECK $P.kicad_pcb --allow U2.33 > route/vip.txt; then
            CLEAN="${BOARD_W}x${BOARD_H} seed $SEED"; break 2
        fi
        [ -f route/vip.txt ] && sed -n 2,3p route/vip.txt; rm -f route/vip.txt
    done
done
[ -n "$CLEAN" ] || { echo "NO CLEAN BOARD FOUND"; exit 1; }
echo "clean: $CLEAN" | tee route/clean.txt
mkdir -p checks
kicad-cli sch erc -o checks/erc.rpt $P.kicad_sch | tail -1
kicad-cli sch export netlist -o checks/$P.net $P.kicad_sch >/dev/null
python3 tools/check_netlist.py checks/$P.net | tail -1
kicad-cli pcb drc --schematic-parity -o checks/drc.rpt $P.kicad_pcb >/dev/null || true
grep -E "^\*\* Found" checks/drc.rpt
python3 $VIPCHECK $P.kicad_pcb --allow U2.33 | head -3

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
~/eda/venv/bin/python -I tools/raster.py docs/assembly_top.pdf docs/assembly_top.png 500 99 49 $(python3 -c "print($BOARD_W + 2)") $(python3 -c "print($BOARD_H + 2)")
echo "fab/ and docs/ written"
# copper layer images + layers PDF (bottom seen from the top, like an X-ray); sized to the board
for s in "1_top_copper:F.Cu,F.Silkscreen,Edge.Cuts" "2_inner1_gnd:In1.Cu,Edge.Cuts" \
         "3_inner2_3v3_and_signals:In2.Cu,Edge.Cuts" "4_bottom_wire_pads:B.Cu,B.Silkscreen,Edge.Cuts"; do
    kicad-cli pcb export pdf --mode-single -l ${s#*:} -o /tmp/_kl.pdf $P.kicad_pcb >/dev/null
    ~/eda/venv/bin/python -I tools/raster.py /tmp/_kl.pdf docs/layers/${s%%:*}.png 600 99.6 49.6 \
        $(python3 -c "print($BOARD_W + 0.8)") $(python3 -c "print($BOARD_H + 0.8)")
done
kicad-cli pcb export pdf --mode-multipage -l F.Cu,In1.Cu,In2.Cu,B.Cu,F.Silkscreen,B.Silkscreen,Edge.Cuts --cl Edge.Cuts \
    -o docs/ $P.kicad_pcb >/dev/null && mv docs/$P.pdf docs/pcb_layers.pdf
