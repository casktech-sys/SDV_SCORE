# LoLa on QNX 8.0

**State: prepared, not run yet.** No QNX licence was available where this was written. The build uses the QNX
configuration of S-CORE itself (`--config=qnx_x86_64`), which their CI builds and tests with.

What works and what does not:

| | QNX 8.0 |
|---|---|
| LoLa: gate with reference, control and candidate | prepared here |
| iceoryx2 benchmarks | not possible yet: iceoryx2 has no Rust standard library on QNX 8.0 ([their guide](https://github.com/eclipse-iceoryx/iceoryx2/blob/main/doc/development-setup/qnx.md)). QNX 7.1 works but needs a paid licence |
| load scenario, profile | not ported (perf is Linux only) |

**Publishing:** check the terms of your QNX licence first. The free licence is for non-commercial use, and its text
of 2023 forbids publishing performance results without written approval. Results named `qnx-*` therefore stay out of git and
out of the public dashboard; they appear only in `report-private/`.

## 1. Account and licence

1. Get the [free non-commercial licence](https://qnx.com/getqnx) and accept it in your account.
2. Install the QNX Software Center on Linux or WSL2, add the licence, and install the QNX SDP 8.0. This creates `~/qnx800` and
   `~/.qnx/license/licenses`.

## 2. Let Bazel use it

```bash
sudo mkdir -p /opt/score_qnx/license && sudo cp -r ~/.qnx/license/licenses /opt/score_qnx/license/
nano ~/.netrc          # one line: machine qnx.com login <your account> password <your password>
chmod 600 ~/.netrc
bash qnx_run.sh check
```

If a download from qnx.com fails, open the same link once in a browser and accept the usage policy.

## 3. A QNX virtual machine

```bash
source ~/qnx800/qnxsdp-env.sh
mkdir -p ~/qnx-vm && cd ~/qnx-vm
mkqnximage --noprompt --hostname=qnx-vm --type=qemu --arch=x86_64 --ip=172.31.1.11 --sys-size=256 --sys-inodes=24000 \
    --data-size=1024 --data-inodes=24000
mkqnximage --run
```

`mkqnximage --help` lists the options for ssh. Continue when `ssh root@172.31.1.11 uname -a` answers `QNX`. In WSL2
the machine is only fast enough if `/dev/kvm` exists.

## 4. Build and measure

```bash
bash qnx_run.sh prep                                        # about 20 minutes for the first build
QNX_SSH=root@172.31.1.11 bash qnx_run.sh run
```

The numbers of a virtual machine show that LoLa and the pipeline work on QNX. They do not show how fast LoLa is on a
real ECU. For that use a board with QNX and `ARCH=aarch64`.
