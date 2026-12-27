#!/bin/bash
PF28_HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$PF28_HERE/../pf27/env.sh"
export PYTHONPATH="$PF28_HERE:$PYTHONPATH"
