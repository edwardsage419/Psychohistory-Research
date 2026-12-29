#!/bin/bash
HERE30="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PREVIOUS_ROOT="${PF_PREVIOUS_ROOT:-/workspace/scratch/51f7552c2a90}"
source "$PREVIOUS_ROOT/pf29/env.sh"
export PYTHONPATH="$HERE30:$PYTHONPATH"
