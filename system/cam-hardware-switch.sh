#!/usr/bin/env bash
DRV_DIR="/sys/bus/usb/drivers/uvcvideo"
STATE_FILE="/var/run/cam_usb_ids"

if [ "$1" = "off" ]; then
    > "$STATE_FILE"
    if [ -d "$DRV_DIR" ]; then
        for dev in "$DRV_DIR"/*:*; do
            [ -e "$dev" ] || continue
            id=$(basename "$dev")
            echo "$id" >> "$STATE_FILE"
            echo -n "$id" > "$DRV_DIR/unbind" 2>/dev/null || true
        done
    fi
    modprobe -r uvcvideo 2>/dev/null || true
elif [ "$1" = "on" ]; then
    modprobe uvcvideo 2>/dev/null || true
    if [ -f "$STATE_FILE" ] && [ -d "$DRV_DIR" ]; then
        while read -r id; do
            [ -n "$id" ] && echo -n "$id" > "$DRV_DIR/bind" 2>/dev/null || true
        done < "$STATE_FILE"
    fi
fi
