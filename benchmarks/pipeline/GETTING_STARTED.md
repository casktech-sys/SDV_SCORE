# Getting started on a clean machine

This takes an empty Ubuntu 24.04 (x86-64 or Arm64, native, virtual machine or WSL2) to a finished
dashboard. Plan about an hour, most of it for the first LoLa build and the measurement. An Arm64
machine cannot build LoLa itself, see below.

## 1. Install the tools

```bash
sudo apt update
sudo apt install -y git python3 build-essential libclang-dev binutils curl linux-tools-generic
curl -sSf https://sh.rustup.rs | sh -s -- -y --profile minimal && . "$HOME/.cargo/env"
mkdir -p ~/.local/bin
curl -L -o ~/.local/bin/bazel https://github.com/bazelbuild/bazelisk/releases/latest/download/bazelisk-linux-amd64
chmod +x ~/.local/bin/bazel && export PATH=~/.local/bin:$PATH
```

Python 3.11 or newer is enough, there is nothing to install with pip. The LoLa build downloads the
S-CORE GCC 12.2 toolchain by itself and needs access to github.com, bcr.bazel.build and
releases.bazel.build.

## 2. Run everything

```bash
git clone https://github.com/casktech-sys/SDV_SCORE.git
cd SDV_SCORE/benchmarks/pipeline
sudo sysctl kernel.perf_event_paranoid=1      # lets perf record, until the next reboot
bash full_run.sh
```

`full_run.sh` builds LoLa v0.7.0 (S-CORE 1.0), LoLa v0.8.0 and iceoryx2 v0.5.0 with the benchmarks of this
repository, runs the load scenario, records the profiles, measures the versions in turn, decides,
and writes the dashboard.

Open `report/dashboard.html` in a browser. It is one file, works offline and can be sent as it is.

| Exit status | Meaning |
|---|---|
| 0 | the candidate passes |
| 1 | it is slower in every round, or a benchmark is missing |
| 2 | a run failed, see the logs in `results/<target>/<run_id>/r<n>/` |
| 3 | the machine is too noisy to decide |

**Arm64:** S-CORE builds LoLa for Arm64 on an x86-64 machine. Run this there, copy the two folders
into `bin/` on the Arm64 machine, then start `full_run.sh`:

```bash
bash build_lola.sh v0.7.0 aarch64 bin/reference
SCENARIO=0 bash build_lola.sh v0.8.0 aarch64 bin/candidate
```

**WSL2:** if perf is not available, use `SKIP=profile bash full_run.sh`. On a laptop connect the
power supply and close other programs.

## 3. Check another version

Change `[candidate]` in [`config.toml`](config.toml), delete `bin/candidate`, and run again. A
version tag of [eclipse-score/communication](https://github.com/eclipse-score/communication/tags)
is all it needs. Pushing the change to GitHub does the same on an x86-64 and an Arm64 runner.

## 4. Look at the data

| Path | Content |
|---|---|
| `report/dashboard.html` | the dashboard |
| `report/report.md` | the same figures as text |
| `report/csv/` | every table as CSV |
| `results.db` | SQLite database with all runs |
| `results/<target>/<run_id>/` | raw output, `gate.json`, `scenario/`, `profile/*.svg` |

```bash
python3 store.py query "SELECT run_id, median_ns FROM results JOIN runs USING(run_key) WHERE id LIKE '%AllocateOnly'"
```

## If something goes wrong

| Message | What to do |
|---|---|
| `perf not found` | install `linux-tools-generic`, or set `PERF=/path/to/perf` |
| `No permission to enable cpu-clock` in a profile log | run the `sysctl` command of step 2 |
| `Unable to find libclang` | install `libclang-dev` |
| `load average on the target is ...` | wait until the machine is idle |
| the gate says `undecided` | the machine is too noisy: raise `rounds` in `config.toml` or use another machine |
