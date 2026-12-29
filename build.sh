#!/bin/sh
# Builds WriSet.oxt from the folder src
set -e
cd "$(dirname "$0")/src"
rm -f ../WriSet.oxt
zip -q -X -r ../WriSet.oxt . -x '*__pycache__*' '.*'
echo "WriSet.oxt"
