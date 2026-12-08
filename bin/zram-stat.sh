#!/bin/sh
zramctl -n -b -o DATA,COMPR /dev/zram0 2>/dev/null | awk '{
    if ($1 == 0) {
        printf "zRam: 0M\n"
    } else {
        printf "zRam: %.0fM→%.0fM\n", $1/1048576, $2/1048576
    }
}'
