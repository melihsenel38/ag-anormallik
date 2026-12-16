#!/bin/bash
i=0
while true; do
  W=$("/Users/melih/Documents/ag-anormallik/experiments/lab_20261216_161845/pencere" 2>/dev/null)
  [ -n "$W" ] && screencapture -x -o -l$W "/Users/melih/Documents/ag-anormallik/experiments/lab_20261216_161845/ekran/$(printf %05d $i).png" && i=$((i+1))
  sleep 30
done
