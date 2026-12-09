# Artifact Manifest

Checksums recorded so later syncs can verify that a replacement file is the intended one. Recompute with `sha256sum <file>` and compare.

## 📦 Files

| File | Version | Size (bytes) | SHA-256 |
| --- | --- | ---: | --- |
| web/index.html | v2, with quantum module (section 5) | 79681 | 250d86ee4dcda3d4cd1aa0c8b9e8aa3a63854d01df8c5cb4503ba4763358e371 |
| slides/ecdlp-teaching-deck.pptx | v2, 13 slides, with quantum slides | 5132115 | 05740b65b1448fd4ce55b45e8b6aac3f92db972164a0a70cf66f29f51b3d1002 |

## 🖥️ GPU Race Files

Measured on aix1pro on 2026-12-09. See [gpu/RESULTS.md](gpu/RESULTS.md) for the full results table.

| File | Size (bytes) | SHA-256 |
| --- | ---: | --- |
| gpu/README.md | 8186 | 5a96ff73b85ebd8c33709afd5463941c72ccb38931d336f9e3f0cb5b96359fcb |
| gpu/RESULTS.md | 3708 | 9398b4eb13ddf34baf381fc44f95c3ba596e4532f99e139ce453294193c27868 |
| gpu/cpu_solver.c | 7376 | cea83027accd3917255bb47c38dfcdd0d5c14c0622eae6b6a9fdb4b307eca17d |
| gpu/gen_targets.py | 1059 | f2074080509cdebe0e0baaeef537613ba0c45ebcee8a8503702a236b65c7a906 |
| gpu/gpu_solver.py | 15119 | 7c98a6b6c076416e9c353a6fb63ad5e9880f70b5f86d6d1a61b03eae9f66d9e4 |
| gpu/results_raw.txt | 1567 | 66222273fec28e5392e53861161cecbbd60ca7ca192202d1fd7e161f0d0e038d |
| gpu/run_race.sh | 879 | 8f5b2fec1130dddf571ec553eee9e87fee4f494caf63ce095f7fd699d3e347c6 |
| gpu/targets.json | 484 | a2d3494ebfc399e75f2a6bc0c234256a645d7ce6e1ce29d8099408797f479622 |
| gpu/verify_curve.py | 2524 | b6b5df1909b3d99a1fdd14d493f495a0fc2d479da3a9c7c15db67d70461db93f |

## 🔄 Update History

- GPU results (2026-12-09): gpu/ updated with the final race source, the full race README, RESULTS.md with the measured table, plus run_race.sh, targets.json, and results_raw.txt as run evidence. CPU about 18.9 million candidates/sec, GPU about 4.71 billion candidates/sec on the RTX 3060 via OpenCL; 32 bit key in 209.08 s on CPU vs 0.91 s on GPU; GPU recovered a 40 bit key in 175.04 s.
- v2 (2026-12-09): web/index.html replaced with the quantum module build of the app (section 5: one qubit playground, Bell state demo, tiny Shor demo factoring 15, simulator wall). Verified before push: the file contains Shor, Bell, qubit, Bloch, and Hadamard content.
- v2 (2026-12-09): slides/ecdlp-teaching-deck.pptx replaced with the 13 slide deck (3 quantum slides added at the end). Verified before push: the pptx contains exactly 13 slide parts.
- v1 (2026-12-09): initial import, pre quantum app (47,790 bytes) and 10 slide deck (4,546,658 bytes).
- Update this manifest (size and SHA-256) in the same commit as any future replacement.
