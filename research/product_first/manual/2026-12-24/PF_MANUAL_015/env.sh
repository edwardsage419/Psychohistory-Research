#!/bin/bash
PF15_HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BASE="${PF_PRIOR_ROOT:-/workspace/scratch/c12cdbd812fa}"
source "$PF15_HERE/../pf14/env.sh"
export PYTHONPATH="$PF15_HERE:$PYTHONPATH"
