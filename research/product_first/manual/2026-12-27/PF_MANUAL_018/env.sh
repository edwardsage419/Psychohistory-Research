#!/bin/bash
PF18_HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$PF18_HERE/../pf17/env.sh"
export PYTHONPATH="$PF18_HERE:$PYTHONPATH"
