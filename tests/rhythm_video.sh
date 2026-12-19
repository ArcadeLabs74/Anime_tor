#!/bin/bash
set -euo pipefail
frames=$1
for kind in Walk Run Jump; do
    case "$kind" in
        Walk) code=02_01 ;;
        Run) code=02_03 ;;
        Jump) code=02_04 ;;
    esac
    for angle in side front rear; do
        inputs=()
        for tag in old new cmu; do
            inputs+=(-framerate 7.5 -i "$frames/$kind-$angle-$tag-%03d.png")
        done
        ffmpeg -loglevel error -y "${inputs[@]}" -filter_complex "
        [0:v][1:v][2:v]hstack=inputs=3,pad=960:520:0:66:color=0x101d2b,
        drawbox=x=319:y=0:w=2:h=466:t=fill:c=0x43596b,
        drawbox=x=639:y=0:w=2:h=466:t=fill:c=0x43596b,
        drawtext=font='DejaVu Sans':text='Previous':fontsize=23:fontcolor=white:x=160-tw/2:y=21,
        drawtext=font='DejaVu Sans':text='Coordinated':fontsize=23:fontcolor=0x8bf0cf:x=480-tw/2:y=21,
        drawtext=font='DejaVu Sans':text='CMU $code':fontsize=23:fontcolor=white:x=800-tw/2:y=21,
        drawtext=font='DejaVu Sans':text='ZERO POINT     /     ${kind^^}     /     ${angle^^}     /     HALF SPEED     /     CMU RETIMED':fontsize=15:fontcolor=0xb6cdda:x=(w-tw)/2:y=485,
        tpad=stop_mode=clone:stop=3,fps=30,format=yuv420p" -c:v libx264 -crf 16 "$frames/$kind-$angle.mp4"
    done
    printf "file '%s-%s.mp4'\n" "$kind" side "$kind" front "$kind" rear >"$frames/$kind.txt"
    ffmpeg -loglevel error -y -f concat -i "$frames/$kind.txt" -c copy -movflags +faststart "docs/rhythm-${kind,,}.mp4"
done
