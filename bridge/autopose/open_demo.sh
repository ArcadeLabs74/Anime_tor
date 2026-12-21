#!/bin/bash
set -eu
cd "$(dirname "$0")/../.."
demo_dir="$(mktemp -d /tmp/AutoPose-XXXXXXXX)"
name=Preview
if [[ "${1:-}" == "--drag" ]]; then name=Drag; fi
if [[ "${1:-}" == "--bones" ]]; then name="Bones and Fingers"; fi
cp Zero-Point-Multi-Pose.blend "$demo_dir/Cascadeur ${name}.blend"
exec blender --factory-startup --disable-autoexec "$demo_dir/Cascadeur ${name}.blend" --python "$PWD/bridge/autopose/open_demo.py" -- "$@"
