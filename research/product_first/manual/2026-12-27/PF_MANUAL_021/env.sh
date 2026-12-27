#!/bin/bash
PF21_HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$PF21_HERE/../pf20/env.sh"
export PYTHONPATH="$PF21_HERE:$PYTHONPATH"
