#!/bin/bash
set -eu
export ALSOFT_DRIVERS=null
python3 motion-library/fetch.py
blender -b --factory-startup -Y -t 3 Zero-Point-CMU-Library-017.blend --python-exit-code 1 -P motion-library/check.py
blender -b --factory-startup -Y -t 3 --python-exit-code 1 -P tests/motion_reference.py -- motion-library/raw --output motion-library/benchmark.json --extra walk Zero-Point-CMU-Library-017.blend 'CMU 02_01 | walk' --extra run Zero-Point-CMU-Library-017.blend 'CMU 02_03 | run/jog'
