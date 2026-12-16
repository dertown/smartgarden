#!/bin/bash
# Rebuilds every STL in stl/ after you edit smartgarden_cases.scad.
# Set OPENSCAD if the openscad program is not on your PATH.
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p stl
build() { "${OPENSCAD:-openscad}" -o "stl/$1.stl" --export-format binstl -D "part=\"$2\"" -D "pi=\"${3:-pi4}\"" smartgarden_cases.scad; }
for pi in pi3 pi4 pi5; do
    build "${pi}_case_base" pi_base "$pi"
    build "${pi}_case_lid" pi_lid "$pi"
    build "${pi}_case_lid_tall" pi_hat_lid "$pi"
done
for box in relay ads; do
    build "${box}_box_base" "${box}_base"
    build "${box}_box_lid" "${box}_lid"
done
