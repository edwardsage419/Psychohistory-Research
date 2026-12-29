#!/bin/bash
HERE31="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "${PF30_ROOT:-$HERE31/../pf30}/env.sh"
export PYTHONPATH="$HERE31:$PYTHONPATH"
