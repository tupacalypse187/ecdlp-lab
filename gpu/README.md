# 🔐 ECDLP Lab: CPU vs GPU Race on aix1pro

## 📚 Contents

- [What this is](#-what-this-is)
- [The honest GPU path: OpenCL, not CUDA](#-the-honest-gpu-path-opencl-not-cuda)
- [The curve](#-the-curve)
- [The algorithm, identical on both sides](#-the-algorithm-identical-on-both-sides)
- [How to run it](#-how-to-run-it)
- [Results](#-results)
- [Why 256 bit still wins](#-why-256-bit-still-wins)
- [Caveats](#-caveats)
- [Files](#-files)
- [Bugs found on the way](#-bugs-found-on-the-way)

## 🎯 What this is

The second piece of the ECDLP Lab project: a teaching solver that recovers real private keys from public keys on a real elliptic curve, raced head to head between one CPU thread and the RTX 3060 12 GB eGPU on aix1pro. Keys climb a ladder from 24 bit to 40 bit, and every recovered key is verified by recomputing d·G and matching it against Q.

This is a toy curve chosen to be solvable. It teaches the shape of the problem, not a way to attack real keys: see [Why 256 bit still wins](#-why-256-bit-still-wins).

## 🖥️ The honest GPU path: OpenCL, not CUDA

aix1pro has the NVIDIA driver (595.112.07) and a healthy RTX 3060, but **no CUDA toolkit**: there is no `nvcc` anywhere on the box, and installing one was out of scope. Rather than fake a GPU number, the GPU solver uses the **OpenCL runtime that ships inside the NVIDIA driver**:

- 🔹 `gpu_solver.py` loads `libOpenCL.so.1` through ctypes, no extra packages installed.
- 🔹 The kernel is OpenCL C source embedded in the script, compiled by the NVIDIA driver at run time, and executed on the RTX 3060 (the solver prints and self-reports the device name: NVIDIA GeForce RTX 3060).
- 🔹 The CUDA version of this project is therefore exactly one step away: the same kernel logic in a `.cu` file, ready to compile the day a toolkit is installed. Nothing about the algorithm would change.

## 📐 The curve

| Parameter | Value |
| --- | --- |
| Equation | y² = x³ + 1 over Fp |
| Prime p | 35184372087251, which is 2⁴⁵ − 1581 |
| Group order | p + 1 = 12 × q (the j = 0 family: p mod 3 = 2, so the order is exactly p + 1) |
| Subgroup order q | 2932031007271, prime, 42 bit |
| Cofactor | 12 |
| Generator G | (6321681267021, 12926791956642), which is 12 × (4, 4262788758254) |

Why this shape:

- 🔹 p = 2⁴⁵ − 1581 gives a fast modular multiplication: 2⁴⁵ ≡ 1581 (mod p), so a 128 bit product is reduced by folding, with no division anywhere in the timed loops, on either side.
- 🔹 q is prime and larger than every target key, so keys up to 40 bit live inside one prime order subgroup, exactly like a real deployment.
- 🔹 `verify_curve.py` proves every claim from scratch: p prime, p mod 3 = 2, p + 1 = 12q, q prime, G on the curve, q·G = infinity, and (q − 1)·G ≠ infinity, which together pin the order of G at exactly q.

## ⚙️ The algorithm, identical on both sides

Both solvers run the **same** search, so the race is honest:

1. Start at R = 1·G.
2. Repeatedly add G (CPU) or the stride point S = nthreads·G (GPU, one stride per thread) using mixed Jacobian plus affine addition, which needs **no modular inversion per step**.
3. After each step, compare R against Q in Jacobian coordinates (check X first, then Y).
4. On a match, report the candidate d, then verify it on an independent affine path by recomputing d·G.

One deliberate difference, stated plainly: the CPU stops the instant it finds d, while a GPU kernel launch always finishes its chunk. The rate definitions follow from that and are labelled in the output and in [RESULTS.md](RESULTS.md): CPU rate is d / time, GPU rate is candidates actually processed / time.

Self-tests run before any timed run, on both sides:

- ✅ CPU: folding modmul against `__int128` arithmetic on 1,000,000 random pairs, q·G = infinity, and a 100,000 step mixed addition walk against independent affine scalar multiplication.
- ✅ GPU: modmul on 4,096 random pairs against Python big integers, scalar multiplication on 7 scalars including q − 1, and the same 100,000 step mixed addition walk against Python.

## ▶️ How to run it

On aix1pro, in `~/ecdlp-gpu/`:

```bash
python3 verify_curve.py          # prove the curve parameters
./cpu_solver --selftest          # prove the CPU arithmetic
python3 gpu_solver.py 0 0 --selftest-only   # prove the GPU arithmetic
python3 gen_targets.py 24 28 32 36 40       # deterministic targets, seed 20261209
./run_race.sh                    # the full race, logged to results_raw.txt
```

Single runs:

```bash
./cpu_solver <Qx> <Qy>
python3 gpu_solver.py <Qx> <Qy>
```

## 🏁 Results

Measured on aix1pro on 2026-12-09, all keys verified. Full table, environment, and labelled extrapolations: [RESULTS.md](RESULTS.md).

| Key size | CPU time (1 thread) | GPU time (RTX 3060) |
| --- | ---: | ---: |
| 24 bit | 0.88 s | 0.12 s |
| 28 bit | 12.46 s | 0.11 s |
| 32 bit | 209.08 s | 0.91 s |
| 36 bit | not run, about 33 min extrapolated | 8.10 s |
| 40 bit | not run, about 12 h extrapolated | 175.04 s |

Steady state throughput: about 18.9 million candidates/sec for one CPU thread, about 4.71 billion candidates/sec for the GPU, a throughput ratio of roughly 250×.

## 🌌 Why 256 bit still wins

Each extra bit quadruples the brute force search space. The GPU's 250× throughput advantage buys back only about 8 bits (2⁸ = 256). Extrapolating the measured GPU rate, labelled as extrapolation in [RESULTS.md](RESULTS.md):

- 🔹 Brute force on a 256 bit key: roughly 3.9 × 10⁵⁹ years.
- 🔹 Pollard rho, which needs about 2¹²⁸ steps at this size: roughly 2.3 × 10²¹ years.

That gap, between a GPU that feels all powerful at 40 bits and the same GPU being a rounding error at 256 bits, is the entire point of the exercise.

## ⚠️ Caveats

- 🔹 The CPU baseline is **one thread** of a 24 core Ryzen AI 9 HX 370, because the teaching point is one sequential walker versus thousands of parallel ones. A fully threaded CPU solver would close much of the gap, roughly by the core count, and would still lose to the same exponential wall.
- 🔹 GPU times exclude one time startup (OpenCL kernel compilation and the self-tests), just as CPU times exclude compiling the C solver. Search timing starts when the search starts, on both sides.
- 🔹 Small GPU runs have a floor of about 0.11 s, the time to execute one full chunk of 536,870,912 candidates, even when the key sits near the start of the chunk.
- 🔹 This curve's field arithmetic is unusually cheap because p has a special form. A general 256 bit curve costs more per step on both sides, which only widens the gap in [Why 256 bit still wins](#-why-256-bit-still-wins).

## 📁 Files

| File | What it is |
| --- | --- |
| `verify_curve.py` | Independent proof of every curve parameter |
| `gen_targets.py` | Deterministic target keys (seed 20261209) into `targets.json` |
| `cpu_solver.c` | Single thread C solver, gcc −O3, folding modular arithmetic |
| `gpu_solver.py` | OpenCL GPU solver, kernel embedded, ctypes driver |
| `run_race.sh` | Runs the whole ladder and logs `results_raw.txt` |
| `targets.json` | The five target keys and public points used for the results |
| `results_raw.txt` | Unedited solver output from the measured run set |
| `RESULTS.md` | The measured results table, speedups, and labelled extrapolations |

Locations: `~/ecdlp-gpu/` on aix1pro, mirrored at `~/workspace/ecdlp-gpu/` in the sandbox.

## 🐛 Bugs found on the way

Two real bugs were caught by the self-tests and the walk checks, not by eyeballing code, which is exactly why the self-tests exist:

- 🔹 The first version of the mixed addition formula used the wrong Z coordinate update (HH where the formula needs the affine point's Z² = 1). Points 1·G and 2·G came out right and every point after that was wrong, so the solver walked forever. The 100,000 step walk check now pins this down on both sides. The stray runaway process from that first attempt was found and killed on aix1pro.
- 🔹 The OpenCL host code first passed ctypes array element counts where byte counts belonged, silently transferring only the first 512 values. The modmul self-test caught it immediately.
