#!/bin/bash
# Usage: bash tests/ramp_video.sh /path/to/captured/frames
set -eu
frames=$1
ffmpeg -v error -y -framerate 15 -start_number 1 -i "$frames/0-%02d.png" \
 -framerate 15 -start_number 1 -i "$frames/1-%02d.png" \
 -filter_complex "[0:v]crop=410:380:115:70[a];[1:v]crop=410:380:115:70[b];[a][b]hstack,pad=820:500:0:70:color=0x101d2b,drawbox=x=409:y=0:w=2:h=450:t=fill:c=0x43596b,drawtext=font='DejaVu Sans':text='Draft':fontsize=26:fontcolor=white:x=205-tw/2:y=21,drawtext=font='DejaVu Sans':text='Ramp correction':fontsize=26:fontcolor=0x8bf0cf:x=615-tw/2:y=21,drawtext=font='DejaVu Sans':text='ZERO POINT     /     RAMP JUMP     /     FRAMES 1–45':fontsize=16:fontcolor=0xb6cdda:x=(w-tw)/2:y=467,tpad=start_mode=clone:start=4:stop_mode=clone:stop=6,loop=loop=1:size=55:start=0,setpts=N/(15*TB),fps=30,format=yuv420p" -c:v libx264 -crf 17 -movflags +faststart docs/ramp-comparison.mp4
