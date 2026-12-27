#!/bin/bash
PF25_HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$PF25_HERE/../pf24/env.sh"
export PYTHONPATH="$PF25_HERE:$PYTHONPATH"
