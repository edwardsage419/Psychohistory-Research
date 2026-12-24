#!/bin/bash
# Source this from the research workspace; set PF_PRIOR_ROOT to a checkout
# containing prior pf4...pf13 research directories and verified CG11 source.
BASE="${PF_PRIOR_ROOT:-/workspace/scratch/c12cdbd812fa}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export PYTHONPATH="$HERE:$BASE/pf4/repo/platform/future_model/src:$BASE/pf4/prior:$BASE/pf4/work:$BASE/pf5/work"
for n in {6..13}; do export PYTHONPATH="$PYTHONPATH:$BASE/pf$n/work"; done
