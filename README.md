# ECDLP Lab

An interactive teaching lab that solves and reverses the elliptic curve discrete logarithm problem (ECDLP) on tiny, intentionally weak curves, live, so you can watch exactly what is being computed and feel why a slightly bigger key takes much longer.

## 📚 Table of Contents

- [What This Is](#-what-this-is)
- [The Problem: Forward Is Easy, Reverse Is Hard](#-the-problem-forward-is-easy-reverse-is-hard)
- [The Toy Levels](#-the-toy-levels)
- [The Solvers](#-the-solvers)
- [Watch Me Mode](#-watch-me-mode)
- [The Growth Ladder](#-the-growth-ladder)
- [GPU Piece: CPU vs GPU Race](#-gpu-piece-cpu-vs-gpu-race)
- [Quantum Module](#-quantum-module)
- [ML-KEM: The Post-Quantum Answer](#-ml-kem-the-post-quantum-answer)
- [Running The Web App](#-running-the-web-app)
- [Teaching With The Slide Deck](#-teaching-with-the-slide-deck)
- [Repo Layout](#-repo-layout)
- [Safety And Education Note](#-safety-and-education-note)

## 🎯 What This Is

ECDLP Lab is a visual, step by step teacher for elliptic curve cryptography (ECC). It generates a private key on a small curve, shows only the public key, then recovers the private key from the public key alone while you watch the points, the phases, the computation log, and the attempts per second. Every recovered key is verified by recomputing the public key and checking that it matches.

## 🔐 The Problem: Forward Is Easy, Reverse Is Hard

| Direction | Operation | Cost |
| --- | --- | --- |
| Forward | Compute `Q = d * G` from the private key `d` and the generator `G` | Fast at any size: roughly one point doubling per bit of `d`, plus additions |
| Reverse | Recover `d` from `Q` and `G` alone (the ECDLP) | A search: the best known classical attacks still grow like the square root of the group size |

That asymmetry is the whole foundation of ECC. Making a key is cheap. Reversing one is a search through the key space, and the search explodes as the key grows.

## 📈 The Toy Levels

The lab ships seven verified toy curves, from beginner size to the top of what a browser can search while you watch.

| Level | Approximate key size | Key space |
| --- | --- | --- |
| Level 1 | ~8 bit | 257 keys |
| Level 7 | ~19 bit | 524,063 keys |
| Real ECC (for contrast, not in the lab) | 256 bit | About 10^77 keys |

Levels 2 through 6 step up between Level 1 and Level 7. Each level uses a real curve over a finite field Fp with a verified generator and group order.

## 🧮 The Solvers

| Solver | Idea | Cost for a group of size `n` |
| --- | --- | --- |
| Brute force | Try `1*G`, `2*G`, `3*G`, and so on until the result matches `Q` | `n` steps worst case |
| Baby-Step Giant-Step | Precompute baby steps, then take giant steps until two points collide | About `sqrt(n)` steps, at the cost of memory |

Both solvers run on genuine point arithmetic over Fp in the browser. The lab also explains Pollard's rho and kangaroo methods, which keep the square root cost of Baby-Step Giant-Step without the large memory footprint.

## 👀 Watch Me Mode

Watch me mode slows the solver down on purpose so individual steps stay visible: the current phase, the live curve plot (all points are drawn on the small curves), the computation log, the operations per second, and the progress toward the collision or match. A fast mode is available when you only want the timing.

## 🪜 The Growth Ladder

The growth section turns your own measured solving rate into log scale time estimates for larger keys, and keeps a run history table so climbing the levels shows the explosion directly.

- Brute force multiplies its work by about 4 for every 2 bits added (the key space quadruples).
- Square root methods such as Baby-Step Giant-Step multiply their work by about 2 for every 2 bits added.
- That still leaves 256 bit keys completely out of reach: square root of 2^256 is 2^128 steps.

## 🖥️ GPU Piece: CPU vs GPU Race

A browser cannot reach the RTX 3060 12 GB eGPU attached to the lab host (aix1pro), so the GPU piece runs natively on that host. Status: complete, measured on aix1pro on 2026-12-09, with every recovered key verified by recomputing `d * G` and matching it against `Q`. The design, source, and full write-up live in the [gpu folder](gpu/README.md), and the complete measured table is in [gpu/RESULTS.md](gpu/RESULTS.md).

- Both solvers use the same algorithm (incremental search) for an honest comparison.
- The CPU solver is a single threaded C program: about 18.9 million candidates per second.
- The GPU solver runs on the RTX 3060 via OpenCL, not CUDA: aix1pro has no CUDA toolkit (`nvcc`) installed, and nothing was installed for this project, so the GPU kernel uses the OpenCL runtime that ships inside the NVIDIA driver. It sustains about 4.71 billion candidates per second, roughly 250x the single CPU thread's throughput.
- Headline result at 32 bit: CPU 209.08 s vs GPU 0.91 s, about 229x faster on time.
- The GPU went on to recover a 40 bit key in 175.04 s. The CPU times for 36 and 40 bit were not run; the roughly 33 minute and roughly 12 hour figures in the results table are labelled extrapolations from the measured CPU rate, not measurements.
- The 256 bit figures are also labelled extrapolations only: even at 4.71 billion candidates per second, brute force would take roughly 3.9 x 10^59 years, and a Pollard rho attack roughly 2.3 x 10^21 years. The GPU's advantage buys back only about 8 bits.

## ⚛️ Quantum Module

Status: included. The quantum module is section 5 of the web app, and the slide deck carries three quantum slides (slides 11 to 13).

Content:

- A one qubit playground: Bloch sphere visualization, Hadamard, X, and Z gates, live superposition probabilities, single shot measurement with visible collapse, and a 100 shot histogram.
- A two qubit Bell state demo: measurement only ever yields 00 or 11, because 01 and 10 have exactly zero probability.
- A tiny Shor demo, end to end on a classical statevector simulator: superposition, modular exponentiation, inverse quantum Fourier transform, measurement, period recovery, and a gcd step that factors 15 into 3 and 5. Shor's algorithm does not search; it converts the ECDLP into a period finding problem and solves that in polynomial time.
- The simulator wall: a simulator is a classical program storing 2^n amplitudes, so it dies exponentially itself and gives zero speedup. Demonstrating the mechanics is not the same as having a quantum computer.
- The honest reality check: breaking real 256 bit ECC needs a few thousand error corrected (logical) qubits, likely millions of physical qubits, which does not exist yet. The present day risk is harvest now, decrypt later, answered by the NIST post quantum standards ML-KEM and ML-DSA. Grover's algorithm only halves symmetric security, so AES-256 stays safe.

## 🔑 ML-KEM: The Post-Quantum Answer

Status: included. The ML-KEM module is section 6 of the web app, and the slide deck carries three ML-KEM slides (slides 14 to 16).

The lab closes with ML-KEM, the NIST FIPS 203 key encapsulation mechanism that replaces elliptic curve key establishment. The honest term is post-quantum **resistant**, not proven quantum-proof: no proof says a quantum computer can never break it, but its security rests on the Module-LWE problem, reductions to hard lattice problems, and sustained cryptanalysis. Shor's algorithm needs a hidden period, which ECDLP has and Module-LWE has no known version of, so the best known attacks remain exponential lattice reduction rather than a polynomial quantum collapse.

The app simulation shows the whole trick at toy scale: with noise off, `t = A * s` falls to Gaussian elimination; with a small error added, `t = A * s + e (mod q)` hides the small secret, while the legitimate receiver cancels the large terms and rounds away a small residual. The full guide, including a Python-verified worked example, the FIPS 203 parameter table, and everything the toy omits, is in [docs/ML-KEM.md](docs/ML-KEM.md). The toy is not secure; production ML-KEM belongs in a vetted library, commonly deployed in hybrid with elliptic curves.

## 🌐 Running The Web App

1. Open [web/index.html](web/index.html) in any modern browser. It is a single self contained file; there is no build step and nothing to install.
2. Pick a level, generate or set a private key, and run a solver.
3. Start with Level 1 in Watch me mode, then climb levels in fast mode and compare times in the growth section.

Note: the file in this repo is the current build of the app, including the quantum module in section 5 and the ML-KEM module in section 6. See [ARTIFACTS.md](ARTIFACTS.md) for the file manifest and checksums used to verify replacements.

## 🎓 Teaching With The Slide Deck

The deck at [slides/ecdlp-teaching-deck.pptx](slides/ecdlp-teaching-deck.pptx) (16 slides, including 3 quantum slides and 3 ML-KEM slides at the end) pairs with the app:

| Segment | Slides cover | Live demo in the app |
| --- | --- | --- |
| The problem | What ECDLP is, forward vs reverse | Generate a key, show only the public key |
| The math | Point addition and doubling | Watch me mode on Level 1 |
| The attacks | Brute force, Baby-Step Giant-Step, Pollard's rho | Run both solvers on the same key |
| The wall | Growth ladder, GPU reality | Climb to Level 5 or 6 in fast mode |
| The quantum turn | Qubits, Shor period finding, simulator demos, post quantum migration | Section 5: qubit playground, Bell state, tiny Shor, simulator wall |
| The post quantum answer | ML-KEM replacement, noise simulation, why Shor has nothing to grab | Section 6: toy Module-LWE simulation, noise on and off |

## 🗂️ Repo Layout

| Path | Contents |
| --- | --- |
| [web/index.html](web/index.html) | The ECDLP Lab web app, single file build |
| [slides/ecdlp-teaching-deck.pptx](slides/ecdlp-teaching-deck.pptx) | The teaching slide deck |
| [gpu/](gpu/README.md) | CPU vs GPU race: design note, solver source, measured results in [gpu/RESULTS.md](gpu/RESULTS.md), and raw run output |
| [docs/ML-KEM.md](docs/ML-KEM.md) | ML-KEM guide: worked toy example, why Shor does not apply, FIPS 203 parameters, teaching order |
| [ARTIFACTS.md](ARTIFACTS.md) | Artifact manifest with sizes and SHA-256 checksums |

## 🛡️ Safety And Education Note

This project uses toy curves only, with key sizes chosen to be breakable in a classroom. It does not threaten real ECC: production curves such as P-256 and secp256k1 use 256 bit keys, and no technique demonstrated here scales to them. The point of the lab is the opposite lesson: watch how fast the search cost grows, and you understand why real key sizes are safe against classical search. Use the lab on keys you generate for learning, and nowhere else.

---

A NeuralSec Advisory teaching project. Built with the ECDLP Lab web app and slide deck.
