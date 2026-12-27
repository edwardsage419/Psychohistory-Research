#!/bin/bash
PF20_HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$PF20_HERE/../pf19/env.sh"
export PYTHONPATH="$PF20_HERE:$PYTHONPATH"
