#!/bin/sh
data=$(curl -4 -s --max-time 5 "wttr.in/Arkhangelsk?format=%c|%t|%w|%P")
[ -z "$data" ] && echo "Нет сети" && exit 0

echo "$data" | awk -F'|' '{
    gsub(/^ +| +$/, "", $1);
    gsub(/^\+| /, "", $2);
    dir = $3; gsub(/[0-9a-zA-Z\/ ]/, "", dir);
    spd = $3; gsub(/[^0-9]/, "", spd);
    prs = $4; gsub(/[^0-9]/, "", prs);
    printf "%s %s°C  %s%.0f м/с  %.0f мм\n", $1, $2+0, dir, spd/3.6, prs*0.75006
}'
