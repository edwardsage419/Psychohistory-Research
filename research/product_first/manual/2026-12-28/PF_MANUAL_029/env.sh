#!/bin/bash
PF29_HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$PF29_HERE/../pf28/env.sh"
export PYTHONPATH="$PF29_HERE:$PYTHONPATH"
