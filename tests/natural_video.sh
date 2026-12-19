#!/bin/bash
# Run from the project root with the capture directory and optional output directory.
set -euo pipefail
frames=$1
out=${2:-docs}
read -r kind n picks < "$frames/capture.txt"
case "$kind" in walk|run|jump) ;; *) exit 1 ;; esac
[[ "$n" =~ ^[0-9]+$ ]]
mkdir -p "$out"
prefix="$out/natural-$kind"
ffmpeg -v error -y -framerate 15 -start_number 1 -i "$frames/0-%03d.png" \
 -framerate 15 -start_number 1 -i "$frames/1-%03d.png" \
 -filter_complex "[0:v][1:v]hstack,pad=864:600:0:70:color=0x101d2b,drawbox=x=431:y=0:w=2:h=550:t=fill:c=0x43596b,drawtext=font='DejaVu Sans':text='Before':fontsize=25:fontcolor=white:x=216-tw/2:y=20,drawtext=font='DejaVu Sans':text='After':fontsize=25:fontcolor=0x8bf0cf:x=648-tw/2:y=20,drawtext=font='DejaVu Sans':text='ZERO POINT     /     ${kind^^}     /     HALF SPEED     /     FRAME %{n}':start_number=1:fontsize=16:fontcolor=0xb6cdda:x=185:y=568,tpad=start_mode=clone:start=4:stop_mode=clone:stop=6,loop=loop=1:size=$((n+10)):start=0,setpts=N/(15*TB),fps=30,format=yuv420p" -frames:v $((4*(n+10))) -c:v libx264 -crf 17 -movflags +faststart "$prefix.mp4"
rows=()
for angle in front side rear; do
    cells=()
    for frame in $picks; do
        printf -v file '%s/%s-%03d.png' "$frames" "$angle" "$frame"
        cells+=( '(' "$file" -resize 234x260 -gravity North -background '#101d2b' -splice 0x34 -font DejaVu-Sans -fill '#b6cdda' -pointsize 16 -annotate +0+7 "${angle^^}    /    $frame" ')' )
    done
    rows+=( '(' "${cells[@]}" +append ')' )
done
magick "${rows[@]}" -append "$prefix.png"
