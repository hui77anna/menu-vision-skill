#!/bin/bash
set -eu
cd "$(dirname "$0")"
python3 scripts/menu.py --configure --gui
