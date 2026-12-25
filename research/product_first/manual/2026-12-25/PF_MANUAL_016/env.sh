#!/bin/bash
PF16_HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$PF16_HERE/../pf15/env.sh"
export PYTHONPATH="$PF16_HERE:$PYTHONPATH"
