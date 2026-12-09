# GPU Piece: CPU vs GPU ECDLP Race

## 📚 Table of Contents

- [Status](#-status)
- [Why This Runs On The Host, Not In The Browser](#-why-this-runs-on-the-host-not-in-the-browser)
- [Design](#-design)
- [Files In This Folder](#-files-in-this-folder)
- [Results](#-results)

## 🚧 Status

In progress. The solver source is in this folder and the race runs on aix1pro against its RTX 3060 12 GB eGPU. Verified results will be added here when the run lands and every recovered key has been checked. No performance numbers are published in this repo until they are measured and verified.

## 🖥️ Why This Runs On The Host, Not In The Browser

The RTX 3060 lives on aix1pro (attached as an eGPU). A web page can only use WebGPU on the device the page is opened on, so the browser version of ECDLP Lab cannot reach that card. Racing the GPU honestly means running native code on the host itself.

## 🧮 Design

- Same algorithm on both sides for an honest race: incremental search. Start at `1*G`, repeatedly add `G`, and compare against the target `Q` after each step, in Jacobian coordinates so there is no modular inversion per step.
- Curve: `y^2 = x^3 + 1` over Fp with `p = 2^45 - 1581`, using a prime order subgroup (order `q = 2932031007271`, cofactor 12). Curve parameters and the generator are verified from scratch by [verify_curve.py](verify_curve.py).
- CPU solver: single threaded C (`gcc -O3`), modular multiplication reduced by folding using the special form of `p`.
- GPU solver: an OpenCL kernel compiled by the NVIDIA driver at run time and executed on the RTX 3060, loaded through ctypes against the system OpenCL runtime. There is no CUDA toolkit (no `nvcc`) on the host, so OpenCL is the path the driver provides. Each GPU thread owns a stride of candidates and adds a shared step point, so all threads together examine the same consecutive candidates the CPU walks, only in parallel.
- Targets: [gen_targets.py](gen_targets.py) picks deterministic keys at each bit size with a fixed seed and computes `Q = d*G`, so CPU and GPU race on identical keys.
- Verification: a recovered key only counts when recomputing `d*G` reproduces `Q`.

## 📂 Files In This Folder

| File | Purpose |
| --- | --- |
| [cpu_solver.c](cpu_solver.c) | Single threaded CPU incremental search solver |
| [gpu_solver.py](gpu_solver.py) | GPU solver: OpenCL kernel plus Python driver, with self tests against Python big integers |
| [verify_curve.py](verify_curve.py) | Verifies the curve, subgroup order, and generator from scratch |
| [gen_targets.py](gen_targets.py) | Generates the deterministic target keys both solvers race on |

## 📊 Results

To be added when the verified run lands: key sizes attempted, per solver time, operations per second, and the CPU vs GPU speedup, with every recovered key verified. Extrapolations, if any are shown later, will be labeled as extrapolations and kept separate from measured runs.
