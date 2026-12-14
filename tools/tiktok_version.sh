#!/bin/bash
# TikTok copy of the daily VIP video: 2x speed + the owner's TikTok sound (looped, faded out).
# usage: tools/tiktok_version.sh in.mp4 out.mp4
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
IN="$1"; OUT="$2"
D=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$IN")
ND=$(python3 -c "print(round($D/2,3))")
FO=$(python3 -c "print(max(0,round($D/2-1.5,3)))")
ffmpeg -loglevel error -y -i "$IN" -stream_loop -1 -i "$HERE/sound/tiktok_sound.m4a" \
  -filter_complex "[0:v]setpts=0.5*PTS,fps=30[v];[1:a]atrim=0:$ND,afade=t=out:st=$FO:d=1.5[a]" \
  -map "[v]" -map "[a]" -c:v libx264 -preset veryfast -crf 18 -pix_fmt yuv420p -c:a aac -b:a 192k -t "$ND" -movflags +faststart "$OUT.tmp.mp4"
mv "$OUT.tmp.mp4" "$OUT"
echo "$OUT $ND"
