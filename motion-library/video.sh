#!/bin/bash
set -eu
frames=$1
for kind in walk run; do
  magick montage "$frames"/"$kind"-{front,side,rear}-*.png -tile 6x3 -geometry '210x232+1+1' -background '#102030' "motion-library/$kind.png"
done
ffmpeg -v error -y -framerate 30 -start_number 1 -i "$frames/walk-play-%03d.png" -framerate 30 -start_number 1 -i "$frames/run-play-%03d.png" \
-filter_complex "[0:v]loop=loop=1:size=83:start=0,setpts=N/(30*TB)[l];[1:v]loop=loop=3:size=41:start=0,setpts=N/(30*TB)[r];[l][r]hstack=shortest=1,pad=864:590:0:64:color=0x101d2b,drawbox=x=431:y=0:w=2:h=544:t=fill:c=0x43596b,drawtext=font='DejaVu Sans':text='Walk    /    02_01':fontsize=22:fontcolor=white:x=216-tw/2:y=20,drawtext=font='DejaVu Sans':text='Run    /    02_03':fontsize=22:fontcolor=0x8bf0cf:x=648-tw/2:y=20,drawtext=font='DejaVu Sans':text='ZERO POINT     /     CMU MOTION CAPTURE     /     30 FPS':fontsize=15:fontcolor=0xb6cdda:x=(w-tw)/2:y=560,format=yuv420p" -c:v libx264 -crf 16 -movflags +faststart motion-library/preview.mp4
