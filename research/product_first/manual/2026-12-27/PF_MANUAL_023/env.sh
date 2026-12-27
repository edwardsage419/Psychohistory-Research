#!/bin/bash
PF23_HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$PF23_HERE/../pf22/env.sh"
export PYTHONPATH="$PF23_HERE:$PYTHONPATH"
