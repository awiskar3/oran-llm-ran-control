# Level 2: why two machines give different simulation results

Date: 2026-10-02. Status: investigated on the laptop. Update: the user confirmed the collaborator's machine is a Mac, so the platform explanation below is now the most likely cause.

## Problem

The collaborator's run of `src/level2_generate.py` (branch `origin/awiskar-v1-knob-work`, based on 6f62715) has the same `env` and `knobs` as our `data/level2/tasks.jsonl`. But the per-UE no-op results differ in most of the 57 tasks the two datasets share. Examples: congestion-1 URLLC mean delay is 8.75 ms here and 8.27 ms there; coverage-11 eMBB delivery is 0.017 here and 0.175 there. Their simulations also ran 3 to 4x faster.

## Findings

1. **The laptop reproduces its own results exactly.** We re-ran four no-op configs with `use_cache=False`: congestion-1, coverage-11, interference-12 and coverage-3. All four are identical, field for field, to the stored reports. Only coverage-3 also matches the collaborator's data.
2. **Neither side is "wrong". The runs drift apart over time.**
   - Only 6 of 57 tasks have identical per-UE results: coverage-3, -4, -8, -10, -12 and interference-5. All of them are low-load. Every congestion and slice_imbalance task differs.
   - In every task with static UEs, these fields are identical: cell attachment, distance, RSRP, RSRQ, best-neighbor RSRP, offered load and packets sent. So topology, pathloss, attachment and traffic generation match.
   - Only the dynamic results differ: SINR, MCS, BLER, TB count, throughput, loss, delay and jitter. With moving UEs, RSRP also differs, by 1e-4 to 1e-2 dB. This is what small differences look like when they snowball through scheduling and HARQ.
   - For 37 of the 49 tasks with the same intent, the collaborator's no-op value falls inside our noise band (the app-start-shift probes). The others are close to it, and there is no consistent bias in either direction.
   - 8 tasks ended up with different intents because of this: coverage-11, interference-2/6/8/9/12/26 and slice_imbalance-1.
3. **Versions and builds.**
   - `setup.sh` checks out the `ns-3.48` tag and the nr branch `5g-lena-v5.1.y`. Upstream, that branch is still at `cedceadd` (tag `v5.1`). Our local nr is `v5.1-1-gec63b2aa`, which is that same commit plus `patches/5g-lena-custom-cttc-nr-demo.patch` committed on top. There are no uncommitted changes.
   - Our build uses the default profile (`-Os -g`, logging and asserts on), GCC 13.3, glibc 2.39, Eigen 3.4.0, on a Ryzen 5600H.
   - We built three variants in a scratch copy: optimized (`-O3 -march=native`), optimized with `-ffp-contract=fast` (1,205 FMA instructions in libnr), and optimized with Eigen turned off. **All three give byte-identical results to our default build** on 8 tasks. So the build profile, FMA rounding and Eigen are ruled out, at least for GCC on x86-64.
   - The optimized build runs almost exactly as fast as the collaborator's runs (coverage-3: 3.0 s here vs 2.93 s there). So they almost certainly used an optimized build. That explains the speed, but not the different numbers.

## Most likely cause (now fairly likely: the collaborator ran on a Mac)

The user has since confirmed that the collaborator's machine is a Mac. That fits the platform explanation below. A Mac build uses Apple clang with libc++ instead of GCC with libstdc++, and macOS's own math library. On Apple Silicon it is also ARM64, where clang fuses floating-point operations (FMA) by default. Any of these can change the scheduling and decoding outcomes in tiny ways that then snowball. libc++ also orders the elements of `std::sort` and `std::unordered_map` differently. Bit-identical results across Linux and macOS are therefore not achievable, so the fix is to generate and evaluate on the same platform.

### Original assessment (medium-low confidence, before we knew it was a Mac)

A different toolchain or platform on the collaborator's machine: the compiler (another GCC version, or clang), the C library's math functions (glibc version), or the CPU architecture or OS (for example ARM or macOS). The second possibility is that their ns-3 or nr checkout differs from what `setup.sh` produces, for example an existing directory that the script didn't re-clone.

To confirm, ask the collaborator for:
- `git -C ~/projects/ns-3-dev describe`
- `git -C ~/projects/ns-3-dev/contrib/nr rev-parse HEAD`
- `git -C ~/projects/ns-3-dev/contrib/nr diff --stat`
- `grep -E "CMAKE_BUILD_TYPE|NS3_EIGEN" ~/projects/ns-3-dev/cmake-cache/CMakeCache.txt`
- `c++ --version`, `ldd --version`, `uname -m` and their OS release
- the per-UE output of the coverage-11 no-op run

## Recommended fixes (not yet applied)

- **Pin nr by commit** in `setup.sh` (`cedceadda17392c90587fb9400eb9b1f8c236713`) instead of by branch, and fail if `git describe` doesn't match.
- **Make the patch step safe to re-run:** skip it when the patch is already applied (`git apply --reverse --check`).
- **Pin the build profile** to `./ns3 configure -d optimized`. It gives the same results here and is 3 to 4x faster, which would cut Level 2 generation from about 13 h to 3 or 4 h.
- **Record a toolchain fingerprint** with every simulation result and in the dataset metadata: nr and ns-3 commits, build profile, compiler, glibc and architecture. Also add it to the `sim.py` cache key.
- **Add an evaluator self-check.** At startup, re-run 2 or 3 stored no-op configs that are known to diverge (coverage-11, congestion-5, interference-9). Compare their per-UE results exactly with `noop.report.ues`, and refuse to run, or at least warn loudly, if they don't match.
- **Generate and evaluate on one machine**, or ship the simulation cache together with the dataset. Given the Mac finding, this matters most: the Linux GPU machine should use the dataset generated on Linux, and the collaborator's macOS dataset should not be mixed with it.

Side note: `sim.run(use_cache=False)` still writes its result into `data/sim_cache`.
