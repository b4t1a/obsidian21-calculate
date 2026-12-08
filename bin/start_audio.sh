#!/bin/sh
sleep 1
pgrep -x pipewire >/dev/null || (pipewire &)
sleep 1
pgrep -f "pipewire-pulse" >/dev/null || (pipewire -c pipewire-pulse.conf &)
sleep 1
pgrep -x wireplumber >/dev/null || (wireplumber &)
