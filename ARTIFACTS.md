# Artifact Manifest

Checksums recorded so later syncs can verify that a replacement file is the intended one. Recompute with `sha256sum <file>` and compare.

## 📦 Files

| File | Version | Size (bytes) | SHA-256 |
| --- | --- | ---: | --- |
| web/index.html | v2, with quantum module (section 5) | 79681 | 250d86ee4dcda3d4cd1aa0c8b9e8aa3a63854d01df8c5cb4503ba4763358e371 |
| slides/ecdlp-teaching-deck.pptx | v2, 13 slides, with quantum slides | 5132115 | 05740b65b1448fd4ce55b45e8b6aac3f92db972164a0a70cf66f29f51b3d1002 |

## 🔄 Update History

- v2 (2026-12-09): web/index.html replaced with the quantum module build of the app (section 5: one qubit playground, Bell state demo, tiny Shor demo factoring 15, simulator wall). Verified before push: the file contains Shor, Bell, qubit, Bloch, and Hadamard content.
- v2 (2026-12-09): slides/ecdlp-teaching-deck.pptx replaced with the 13 slide deck (3 quantum slides added at the end). Verified before push: the pptx contains exactly 13 slide parts.
- v1 (2026-12-09): initial import, pre quantum app (47,790 bytes) and 10 slide deck (4,546,658 bytes).
- Update this manifest (size and SHA-256) in the same commit as any future replacement.
