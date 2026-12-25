#!/bin/bash
PF17_HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$PF17_HERE/../pf16/env.sh"
export PYTHONPATH="$PF17_HERE:$PYTHONPATH"
