# Six-hour offline AutoPosing run

This is a manual launch. The six-hour limit starts when you run the command. No scheduler, downloads, installations or changes to your Blender preferences are involved.

## Tonight

1. Plug in the computer, leave the lid open, and prevent automatic sleep. Keep at least 1 GiB of disk space free.
2. Open Cascadeur, resolve startup prompts, then start **MCP → Start script server** if it is not running. Use the default port 8765. Keep an empty tab active and leave Cascadeur idle.
3. Disconnect Wi-Fi, Ethernet and any phone tethering. Live collection checks for an external default route and sends requests only to localhost. Blender can stay closed.
4. Run the following in a terminal and leave it open.

```bash
cd "/home/gopik/Projects/Animations Expert"
./train-overnight.sh six
```

Watch for the first accepted batch before leaving. The launcher requests a sleep inhibitor where supported. The screen can turn off. In another terminal in the same folder, use `tail -f overnight-runs/six.log` to see progress. To check files without starting collection or training, use `./train-overnight.sh six-check`.

## Timing and recovery

- Up to 5 hours 40 minutes are allocated for collection. The first half tries UE5 Quinn, then the runner switches to Manny. Manny takes the remaining budget if Quinn is unavailable. Both use temporary scenes, separate seeds from last night, seven controller groups, and wider offsets on half the trials.
- The remaining 20 minutes are reserved for training, evaluation and export. The full-body optimizer aims for 36 epochs and can finish on an earlier checkpoint when time is short. The launcher stops the job by six hours even if a native call stalls. It can finish early. The cutoff does not shut down the computer.
- Use Ctrl+C to interrupt. Repeat the same command to restore the last saved batch or epoch. Collection time is tracked in saved batches across restarts. A restart gets its own wall-clock safety limit. After collection is sealed, Cascadeur is no longer needed.
- If the local service fails during a session, the runner can finish with the available examples after 1,000 accepted trials. If it stops before then, resolve the error and resume. To deliberately end collection early after 1,000 accepted examples, interrupt and run `./train-overnight.sh six-finish`. This seals the collected set for this run.
- Confirm that the log ends with **COMPLETE** and that `overnight-runs/six/COMPLETE.json` exists. Rerunning after completion checks hashes and exits. Stop the local service in Cascadeur after collection. A timed-out script may leave a scratch tab open.

## What changed for tonight

Hand edits and multiple targets accounted for 490 of the previous 644 whole-pose misses. The new training requests allocate 30% to hand edits and 35% to paired targets. The collector emphasizes larger movements and hand combinations. Acceptance rates can vary. Validation and testing retain the broader distribution.

During each epoch after the first, the trainer scores up to 50,000 hand and multiple-target training examples. It replays the hardest quarter at most, selecting only examples that miss at least one free joint by more than 5% of arm length. Each replay rotates the entire example by 3–12 degrees around the vertical axis, preserving the pin mask, bone lengths and relative motion. The relative loss weights are 2 for elbows, 1.5 for shoulders, 1.25 for knees and 1 for the remaining joints.

Each block of 20 new batches reserves one for final testing and a different one for checkpoint selection. The other 18 go to training. The trainer saves both the latest optimizer state for recovery and the best model for export. It ranks epochs by raw whole-pose accuracy on validation poses, then by IK-corrected accuracy, then by lower raw mean error. A pose passes when every free joint is within 5% of left arm length. The original 5,000-pose Manny benchmark needs at least 4,500 passes to reach 90%. Check fresh trials too, as previous benchmark results informed the training design.

## Results

All new outputs go under `overnight-runs/six/`. The completed `overnight-runs/full/` is read as a reference. Keep it and the local CMU files in place.

The 17-point model trains from scratch with 100,000 existing live examples, 100,000 CMU examples and their left/right reflections, plus the new live training rows. Reflections are augmentation. The two previous 5,000-example test sets are excluded from fitting, replay and checkpoint selection.

- `collection.json` records accepted counts, duration and any service warnings.
- `data.json` gives the actual number of new training examples per group. `validation.json` gives replay counts, validation scores and the selected epoch.
- `comparison.json` compares the previous and candidate full-body models on the same CMU, Manny and fresh trials. Check whole-pose pass rates and failure counts for hands and multiple targets. The `previous_ik` and `candidate_ik` sections measure the same models with the two-bone correction applied. These scores do not measure final animation in Blender.
- `autopose17.onnx`, `autopose17.npz` and `schema.json` are the standalone full-body model and its input layout. The current Blender add-on still needs a full-body adapter.
- `limb_ik.py` exposes `predict(session, features)` for the ONNX Runtime session. This optional postprocessing step preserves locked positions, restores limb lengths where feasible and limits elbow flexion to 150 degrees and knee flexion to 140 degrees. Pins take priority for impossible requests. The ONNX file returns raw predictions.
- `hand/motion_tools-0.21.1.zip` is the separate hand-model candidate based on the project's 0.21.0 release. It keeps the multi-target and blending tools. The existing extension is left in place. Review `hand/metrics.json` before trying it in an isolated profile.

The preflight verifies local inputs and previous model hashes. The accelerated recovery test uses a simulated Cascadeur service. Live rig compatibility and new scores are determined during the run.
