#!/bin/bash
PF19_HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$PF19_HERE/../pf18/env.sh"
export PYTHONPATH="$PF19_HERE:$PYTHONPATH"
