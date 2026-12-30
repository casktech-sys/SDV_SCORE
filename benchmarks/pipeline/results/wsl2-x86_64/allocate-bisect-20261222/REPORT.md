# LoLa AllocateOnly slowdown: candidate commits (22 Dec 2026)

Question: why is LoLa `AllocateOnly` about 30 % slower on communication `main` (18 Dec, `77548b43`)
than on S-CORE 1.0 (`v0.7.0`, `e4fba937`)? See the interleaved control in
[`../control-20261222-1002`](../control-20261222-1002/main_vs_score1.0.md).

Only two commits between v0.7.0 and main touch the allocate path:

- **B** `6884ab52` "GetNewSamples() only returns samples from latest offer" (10 Dec): adds an offer
  timestamp to the event data control and its views.
- **A** `ece42e28` "Make SamplePtr rebind constructors explicit" (17 Dec): makes the converting
  constructors of `SampleAllocateePtr`/`SamplePtr` `explicit`. `SkeletonEvent::Allocate()` now
  returns `SampleAllocateePtr<SampleDataType>{std::move(allocate_result).value()}` instead of
  `return allocate_result;`, and `Send()` wraps the sample in `SampleAllocateePtr<void>{...}`.

## Method

- Laptop idle, on mains power (Windows "Balanced" plan), WSL2, pinned to core 2.
- Local worktree `~/score/communication-bisect`, `bazel build -c opt` (same flags as the control
  run) of `lola_allocate_send_benchmark` and `lola_get_num_new_samples_available_benchmark` at
  `6cf48db8` (B's parent), `6884ab52` (B), `bee347a0` (A's parent) and `ece42e28` (A); each
  binary runs with the mw::com config of its own commit. The benchmark sources do not change
  between v0.7.0 and main.
- 3 rounds, interleaved: B^, B, A^, A, main in every round (`r<round>-<commit>/`).
- Confirmation: local branch `bench/main-revert-ece42e28` = main (with our 3 benchmark patches)
  plus `git revert ece42e28` (reverts cleanly), built the same way, 3 rounds interleaved with main
  (`revert-r<round>-*`). Nothing was pushed anywhere except this repository.
- `6cf48db8` produces a byte-identical `lola_allocate_send_benchmark` to v0.7.0, so it stands for
  v0.7.0 here.
- Per pair, `compare_versions.py` applies the pipeline's regression rule (5 % or 2 × cv).

## Numbers per commit (median ns over the rounds, min..max)

| Build | AllocateOnly | AllocateSend | SendOnly | GetNumNewSamplesAvailable |
|---|---:|---:|---:|---:|
| `6cf48db8` (B^, = v0.7.0) | 88.0 (87.0..88.8) | 256.8 (251.2..259.5) | 69.9 | 118.9 (116.2..119.2) |
| `6884ab52` (B) | 88.5 (87.9..89.2) | 250.0 (248.4..255.6) | 69.6 | 110.6 (109.8..111.7) |
| `bee347a0` (A^) | 92.0 (91.0..92.5) | 262.1 (260.4..267.6) | 69.7 | 109.9 (108.9..110.8) |
| `ece42e28` (A) | **117.3** (115.5..117.4) | **288.2** (285.0..290.1) | 71.4 | 110.7 (108.5..111.4) |
| main (6 runs) | 113.6 (112.1..114.7) | 288.2 (285.2..291.5) | 72.0 | 109.3 (107.2..110.4) |
| main + revert of `ece42e28` | **92.6** (91.4..92.9) | **265.7** (264.9..268.9) | 70.9 | 109.4 (108.5..110.7) |

## Pair results

| Pair | AllocateOnly | AllocateSend | GetNumNewSamplesAvailable |
|---|---|---|---|
| B vs B^ | −0.1 % (same) | −3.3 % (same) | −6.3 %, range −7.6 .. −4.9 % (2 of 3 pairs outside the band) |
| A vs A^ | **+26.9 %, +25.5 .. +28.9 %, slower in all 3 pairs** | **+8.7 %, +7.7 .. +11.4 %, slower in all 3** | +0.7 % (same) |
| main+revert vs main | **−19.3 %, −20.2 .. −17.4 %, faster in all 3 pairs** | **−7.8 %, −9.1 .. −6.7 %, faster in all 3** | 0.0 % (same) |

Pair reports: [`compare_B_6884ab52_vs_6cf48db8.md`](compare_B_6884ab52_vs_6cf48db8.md),
[`compare_A_ece42e28_vs_bee347a0.md`](compare_A_ece42e28_vs_bee347a0.md),
[`compare_R_main-revert-ece42e28_vs_main.md`](compare_R_main-revert-ece42e28_vs_main.md).

## Conclusion

- **`ece42e28` causes the AllocateOnly step** (+25 ns, +27 %) and most of the AllocateSend increase.
  Reverting only that commit on main brings AllocateOnly back to 92.6 ns, the level of its parent.
  The changed lines in the allocate path are the explicit re-wrap in `SkeletonEvent::Allocate()`
  (`SampleAllocateePtr<SampleDataType>{std::move(allocate_result).value()}`) and in `Send()`;
  which of the two instructions costs the time was not isolated.
- `6884ab52` does not change Allocate; it makes **GetNumNewSamplesAvailable about 6 % faster**,
  which explains the improvement seen on main.
- The remaining gap v0.7.0 → `bee347a0` (AllocateOnly 88.0 → 92.0 ns, +4.5 %; AllocateSend
  +5 %) comes from commits between `6884ab52` and `bee347a0`. It is inside the 5 % band and was not
  bisected.

Not done, by instruction: no issue, pull request or post at eclipse-score. The baseline
(`baseline/wsl2-x86_64/baseline.json`) is unchanged.
