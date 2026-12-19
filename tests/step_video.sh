#!/bin/bash
# Usage: bash tests/step_video.sh /path/to/captured/frames
set -eu
frames=$1
ffmpeg -v error -y -framerate 10 -start_number 1 -i "$frames/0-%02d.png" \
 -framerate 10 -start_number 1 -i "$frames/1-%02d.png" -framerate 10 -start_number 1 -i "$frames/2-%02d.png" \
 -filter_complex "[0:v]crop=400:408:40:136[a];[1:v]crop=400:408:40:136[b];[2:v]crop=400:408:40:136[c];[a][b][c]hstack=inputs=3,pad=1200:550:0:86:color=0x101d2b,drawbox=x=399:y=0:w=2:h=494:t=fill:c=0x43596b,drawbox=x=799:y=0:w=2:h=494:t=fill:c=0x43596b,drawtext=font='DejaVu Sans':text='Two keys':fontsize=27:fontcolor=white:x=200-tw/2:y=29,drawtext=font='DejaVu Sans':text='Linear':fontsize=27:fontcolor=white:x=600-tw/2:y=29,drawtext=font='DejaVu Sans':text='Learned arc + step lift':fontsize=26:fontcolor=0x8bf0cf:x=1000-tw/2:y=29,drawtext=font='DejaVu Sans':text='ZERO POINT     /     17 FRAMES     /     ONE-THIRD SPEED':fontsize=16:fontcolor=0xb6cdda:x=32:y=515,drawbox=x=0:y=490:w=1200:h=4:t=fill:c=0x445c71,geq=r='if(between(Y,490,493)*lte(X,1200*N/16),139,r(X,Y))':g='if(between(Y,490,493)*lte(X,1200*N/16),240,g(X,Y))':b='if(between(Y,490,493)*lte(X,1200*N/16),207,b(X,Y))',tpad=start_mode=clone:start=4:stop_mode=clone:stop=7,loop=loop=2:size=28:start=0,setpts=N/(10*TB),fps=30,format=yuv420p" -c:v libx264 -pix_fmt yuv420p -crf 17 -movflags +faststart docs/step-comparison.mp4
