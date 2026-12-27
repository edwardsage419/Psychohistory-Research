#!/bin/bash
PF27_HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$PF27_HERE/../pf26/env.sh"
export PYTHONPATH="$PF27_HERE:$PYTHONPATH"
