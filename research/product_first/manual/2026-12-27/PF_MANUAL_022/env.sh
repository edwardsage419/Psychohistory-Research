#!/bin/bash
PF22_HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$PF22_HERE/../pf21/env.sh"
export PYTHONPATH="$PF22_HERE:$PYTHONPATH"
