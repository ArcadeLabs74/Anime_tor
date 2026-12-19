#!/bin/bash
# Usage: bash tests/gait_video.sh /path/to/viewport/frames
set -eu
frames=$1
ffmpeg -v error -y -framerate 15 -start_number 1 -i "$frames/0-%02d.png" \
 -framerate 15 -start_number 1 -i "$frames/1-%02d.png" \
 -filter_complex "[0:v]crop=512:380:64:80[a];[1:v]crop=512:380:64:80[b];[a][b]hstack,pad=1024:500:0:70:color=0x101d2b,drawbox=x=511:y=0:w=2:h=450:t=fill:c=0x43596b,drawtext=font='DejaVu Sans':text='Original walk':fontsize=26:fontcolor=white:x=256-tw/2:y=21,drawtext=font='DejaVu Sans':text='Corrected walk':fontsize=26:fontcolor=0x8bf0cf:x=768-tw/2:y=21,drawtext=font='DejaVu Sans':text='ZERO POINT     /     STEPS AND INCLINE     /     HALF SPEED':fontsize=16:fontcolor=0xb6cdda:x=(w-tw)/2:y=467,tpad=start_mode=clone:start=4:stop_mode=clone:stop=6,loop=loop=1:size=75:start=0,setpts=N/(15*TB),fps=30,format=yuv420p" -c:v libx264 -crf 17 -movflags +faststart docs/gait-comparison.mp4
ffmpeg -v error -y -i "$frames/0-41.png" -i "$frames/1-41.png" \
 -filter_complex "[0:v]crop=300:340:174:96[a];[1:v]crop=300:340:174:96[b];[a][b]hstack,pad=600:394:0:54:color=0x101d2b,drawbox=x=299:y=0:w=2:h=394:t=fill:c=0x43596b,drawtext=font='DejaVu Sans':text='Before  /  41':fontsize=19:fontcolor=white:x=150-tw/2:y=17,drawtext=font='DejaVu Sans':text='Corrected  /  41':fontsize=19:fontcolor=0x8bf0cf:x=450-tw/2:y=17" -frames:v 1 docs/frame-41.png
