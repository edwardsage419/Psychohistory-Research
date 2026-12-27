#!/bin/bash
PF26_HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$PF26_HERE/../pf25/env.sh"
export PYTHONPATH="$PF26_HERE:$PYTHONPATH"
