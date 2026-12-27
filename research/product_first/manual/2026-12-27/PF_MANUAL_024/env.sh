#!/bin/bash
PF24_HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$PF24_HERE/../pf23/env.sh"
export PYTHONPATH="$PF24_HERE:$PYTHONPATH"
