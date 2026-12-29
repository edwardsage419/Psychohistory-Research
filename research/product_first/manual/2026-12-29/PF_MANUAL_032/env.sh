#!/bin/bash
HERE32="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "${PF31_ROOT:-$HERE32/../pf31}/env.sh"
export PYTHONPATH="$HERE32:$PYTHONPATH"
