#!/usr/bin/env bash
# Place + route at each size given ("WxH"), keep each result in route/try_WxH/, print the outcome.
cd "$(dirname "$0")/.."
. ~/eda/env.sh
P=moto_ctl
for s in "$@"; do
  W=${s%x*}; H=${s#*x}; D=route/try_$s; mkdir -p $D
  if ! BOARD_W=$W BOARD_H=$H python3 tools/gen_pcb.py place > $D/place.log 2>&1; then
    echo "$s: PLACE FAILED $(grep -v 'memory leak' $D/place.log | tail -1)"; continue; fi
  rm -f route/$P.ses
  timeout 1700 ~/eda/dl/jre/bin/java -Xmx600m -jar ~/eda/dl/fr/freerouting-2.6.0.jar --gui.enabled=false \
    --usage_and_diagnostic_data.disable_analytics=true --router.max_threads=1 --router.automatic_neckdown=false \
    --router.autorouter.item_order_seed=42 --router.optimizer.enabled=false \
    -de route/$P.dsn -do route/$P.ses --router.autorouter.max_passes=40 > $D/freerouting.log 2>&1
  r=$(grep -o "final score: [^,]*([^)]*)" $D/freerouting.log | tail -1)
  BOARD_W=$W BOARD_H=$H python3 tools/gen_pcb.py finish > $D/finish.log 2>&1
  kicad-cli pcb drc --schematic-parity -o $D/drc.rpt $P.kicad_pcb >/dev/null 2>&1
  cp $P.kicad_pcb $D/
  echo "$s: $r | $(grep -E '^\*\* Found' $D/drc.rpt | tr '\n' ' ')"
done
