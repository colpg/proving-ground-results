#!/bin/bash
# sweep.sh JOBFILE SECONDS
# Runs the jobs of JOBFILE one after another, each for at most SECONDS. A job is a line:
#   NAME COMPOSITION SEED SYM GROW STOP
# One summary line a job goes to runs/sweep.txt: the largest good set the run reached.
cd "$(dirname "$0")" || exit 1
while read -r name comp seed sym grow stop; do
  [ -z "$name" ] && continue
  log="runs/sw_${name}.log"
  timeout "$2" ./c3 7 "$comp" "$seed" 2000000000000 "runs/sw_${name}" sym="$sym" grow="$grow" stop="$stop" > "$log" 2>&1
  best=$(grep -E "^FOUND" "$log" | sed 's/FOUND \([0-9]*\) points.*/\1/' | sort -n | tail -1)
  moves=$(grep -E "^  move" "$log" | tail -1 | sed 's/ *move \([0-9]*\):.*/\1/')
  echo "$name ($comp, sym $sym, towards $stop): best good set ${best:-none}; about ${moves:-under 5000000} moves" >> runs/sweep.txt
done < "$1"
