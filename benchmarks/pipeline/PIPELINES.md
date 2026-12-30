# Three pipelines: LoLa, iceoryx2, and the comparison

| Pipeline | Starts when | Compares | Can stop a merge |
|---|---|---|---|
| **LoLa** | a pull request to LoLa is opened or gets a new commit, and after the merge | LoLa without the change against LoLa with it | yes |
| **iceoryx2** | the same, in the iceoryx2 repository | iceoryx2 without the change against iceoryx2 with it | yes |
| **Comparison** | once a week, or by hand | the newest LoLa against the newest iceoryx2 | no, it only reports |

A change in one library is never judged by the speed of the other one.

## Try it: one command

On Linux (native, virtual machine or WSL2) with at least 4 CPUs:

```bash
sudo apt install -y git python3 build-essential libclang-dev curl
curl -sSf https://sh.rustup.rs | sh -s -- -y --profile minimal && . "$HOME/.cargo/env"
git clone https://github.com/casktech-sys/SDV_SCORE.git
cd SDV_SCORE/benchmarks/pipeline
bash demo.sh iceoryx2
```

`demo.sh` takes the newest commit of iceoryx2 and runs the whole pipeline twice: once with a change that
does nothing to the speed ([demo/iceoryx2-harmless.patch](demo/iceoryx2-harmless.patch)), once with a change
that makes every loan slower ([demo/iceoryx2-slow.patch](demo/iceoryx2-slow.patch)). The first one has to pass
and the second one has to be stopped. The end of the output says whether that happened and where the two
dashboards are. Nothing is pushed or sent anywhere.

`bash demo.sh lola` does the same for LoLa. It needs [bazelisk](GETTING_STARTED.md#1-install-the-tools) as well.
`QUICK=1 bash demo.sh iceoryx2` leaves out the library's own tests and the large messages.

To check a change of your own, committed in a local clone:

```bash
SOURCE=~/iceoryx2 bash library_gate.sh iceoryx2 main my-branch       # or: lola main my-branch
```

## The stages of the LoLa and the iceoryx2 pipeline

| Stage | What happens | Fails when |
|---|---|---|
| 1 Build | the library, the benchmarks and the load scenario, before and after the change, for x86-64 and Arm64 | something does not compile |
| 2 Functional tests | the library's own tests of the communication part, on the changed code as it is | a test fails |
| 3 Integration tests | eight processes exchange camera, radar, state and diagnosis data; one sender is killed and restarted | a process fails, a message is damaged, data does not come back, or more than 1 % of a topic is lost |
| 4 Benchmark | before, before again as a control, and after, measured in turn in three rounds, on x86-64 and Arm64 | a benchmark cannot run |
| 5 Gate | the decision over both machines | a benchmark is at least 10 % slower and outside its noise band in every round, or missing |
| 6 Report | one dashboard for this change; it is written when the gate says no as well | |

Stage 2 runs `//score/mw/com/impl:all` and `//score/mw/com/impl/bindings/lola:all` for LoLa, and the packages
`iceoryx2` and `iceoryx2-conformance-tests` for iceoryx2. `LOLA_TESTS` and `IOX_TESTS` choose others.

"Before" is the commit where the change left the target branch. So a pull request is not blamed for what other
people merged in the meantime.

## Put a pipeline into a library repository

1. Copy [callers/lola-pipeline.yml](callers/lola-pipeline.yml) or
   [callers/iceoryx2-pipeline.yml](callers/iceoryx2-pipeline.yml) to `.github/workflows/`.
2. Open one pull request, so that GitHub knows the check.
3. Settings, Rules, Rulesets, New branch ruleset: target the branch, tick "Require status checks to pass", and
   add `LoLa / 5 Gate` or `iceoryx2 / 5 Gate`. From then on the merge button is blocked until the gate passes.

The stages themselves live in [`library-gate.yml`](../../.github/workflows/library-gate.yml) in this repository. A
change there reaches both libraries. The gate also fails when an earlier stage failed, because GitHub counts a
skipped check as passed.

## What it does not see

- Slowdowns below 10 % do not stop a change (`min_change` in [config.toml](config.toml)). From 5 % on the report marks them "Watch".
  The reason: a new build alone can move a benchmark by several percent, because the compiler places the same code
  elsewhere in memory. LoLa 925a2c4 looked 7.5 % slower than v0.8.0 in one run, with no change in the measured code. The
  control cannot show this, because it is the same binary. LoLa is therefore also built with fixed alignment.
- QNX. GitHub has no QNX machines. Linux boards are measured with [`board_run.sh`](GETTING_STARTED.md#3-measure-on-a-board).
- A change that renames a function used by the benchmarks stops in stage 1. The benchmarks then need the new name first.

[pipeline-demo.yml](../../.github/workflows/pipeline-demo.yml) tests the pipelines themselves: the harmless and the slow
change for both libraries, each time this code changes.
