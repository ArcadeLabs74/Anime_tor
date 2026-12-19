#!/bin/bash
set -euo pipefail
frames=$1
labels=(Walk Run Jump Land Stop)
starts=(0 73 120 150 173 191)
graph="drawtext=font='DejaVu Sans Mono':text='ZERO POINT   /   019':fontcolor=0xa9c4d5:fontsize=15:x=32:y=31"
for i in {0..4}; do
    left=$((510+88*i))
    start=${starts[i]}
    end=${starts[i+1]}
    pos=$((32+896*start/191))
    width=$((896*end/191-pos+29))
    graph+=",drawtext=font='DejaVu Sans':text='${labels[i]}':fontsize=18:fontcolor=0x9ab0c3:x=$left-tw/2:y=28"
    graph+=",drawtext=font='DejaVu Sans':text='${labels[i]}':fontsize=18:fontcolor=0x7ff6d4:x=$left-tw/2:y=28:enable='between(n,$start,$((end-1)))'"
    graph+=",drawbox=x=$pos:y=510:w=$width:h=3:c=0x4d6173:t=fill"
    graph+=",drawbox=x=$pos:y=510:w=$width:h=3:c=0x74dbc0:t=fill:enable='gte(n,$start)'"
done
graph+=",drawtext=font='DejaVu Sans':text='●':fontsize=14:fontcolor=white:x=26+893*n/190:y=506,format=yuv420p"
ffmpeg -y -loglevel error -framerate 30 -start_number 1 -i "$frames/frame-%04d.png" -frames:v 191 \
    -vf "$graph" -c:v libx264 -crf 15 -movflags +faststart docs/sequence.mp4
