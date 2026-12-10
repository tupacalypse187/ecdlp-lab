# ML-KEM: A Post-Quantum Resistant Key Encapsulation Mechanism

ECDLP Lab shows why elliptic curve keys are safe from classical search, why a large fault-tolerant quantum computer running Shor's algorithm would change that answer, and what replaces elliptic curve key establishment. ML-KEM is that replacement: a lattice-based way for two parties to establish a shared secret, built around equations that are deliberately spoiled by a small amount of noise.

## 📚 Table of Contents

- [The Honest Term: Resistant, Not Proven Proof](#-the-honest-term-resistant-not-proven-proof)
- [What ML-KEM Is And Is Not](#-what-ml-kem-is-and-is-not)
- [The Math In One Page](#-the-math-in-one-page)
- [A Worked Toy Example](#-a-worked-toy-example)
- [Noise Is The Whole Trick](#-noise-is-the-whole-trick)
- [Why Shor Does Not Apply](#-why-shor-does-not-apply)
- [Real Parameters: FIPS 203](#-real-parameters-fips-203)
- [Toy Simulation Vs Production ML-KEM](#-toy-simulation-vs-production-ml-kem)
- [Teaching With The App And Slides](#-teaching-with-the-app-and-slides)
- [References](#-references)

## ⚖️ The Honest Term: Resistant, Not Proven Proof

ML-KEM is **post-quantum resistant**. It is not proven quantum-proof, and this project will not call it that.

| Claim | Status |
| --- | --- |
| A proof exists that no quantum computer can ever break ML-KEM | False. No such proof exists, for ML-KEM or for essentially any practical public key system |
| A known quantum algorithm breaks ML-KEM at its standardized sizes | No. None is known |
| Security rests on a studied hard problem | Yes. The Module Learning With Errors problem, usually shortened to Module-LWE |
| That problem has supporting theory | Yes. Reductions connect suitable LWE-style problems to hard lattice problems, so an efficient solver would have consequences well beyond one algorithm |
| The parameters survived public attack work | Yes. They were set through years of cryptanalysis and standardized by NIST in [FIPS 203](https://www.nist.gov/publications/module-lattice-based-key-encapsulation-mechanism-standard) |

That is the same kind of confidence cryptography normally offers: a hard problem, theory tying it to other hard problems, sustained public cryptanalysis, and conservative parameters. It is strong evidence. It is not a mathematical guarantee for all time.

## 🔑 What ML-KEM Is And Is Not

ML-KEM is a **key encapsulation mechanism**, or KEM. One party publishes an encapsulation key. The other party uses it to produce a ciphertext and a 32-byte shared secret. The holder of the matching decapsulation key processes the ciphertext and arrives at the same 32-byte shared secret. A protocol then feeds that secret into a key schedule and uses ordinary symmetric cryptography for the actual traffic.

| Job | Tool |
| --- | --- |
| Establish a fresh shared secret over an untrusted network | ML-KEM |
| Encrypt bulk application data | A symmetric algorithm such as AES-GCM or ChaCha20-Poly1305, keyed from the established secret |
| Prove who sent something | A signature algorithm. The NIST lattice signature standard is ML-DSA, not ML-KEM |

In practice, deployments commonly run ML-KEM **in hybrid** with elliptic curve key establishment, combining both shared secrets. The hybrid stays at least as strong as the stronger component if the combiner and protocol are designed correctly. That hedges two different risks: a future quantum computer against the elliptic curve half, and an unexpected cryptanalytic or implementation problem in the newer lattice half.

The reason to deploy before such a quantum computer exists is **harvest now, decrypt later**. An attacker can record encrypted traffic today and keep it until a machine capable of breaking the key establishment arrives. Data with a long secrecy life needs the post-quantum half added before it crosses the wire, not after.

## 🧮 The Math In One Page

The core is linear algebra modulo a number `q`, plus small secrets and small errors. The symbols below are the teaching version of the structure. Production ML-KEM replaces the plain vectors and matrix entries with polynomials, as described later.

| Symbol | Meaning |
| --- | --- |
| `A` | A public matrix of apparently random values modulo `q` |
| `s` | The secret, with small coefficients |
| `e` | A small error, also called noise |
| `t` | The public value computed from `A`, `s`, and `e` |
| `r`, `e1`, `e2` | Fresh small randomness and errors chosen during encapsulation |
| `m` | The message material being encoded in the toy |

### Key generation

```text
t = A * s + e   (mod q)
```

Publishing `A` and `t` is safe only because `e` is there. Without it, this is a system of exact linear equations. With it, recovering the small `s` is the Module-LWE problem.

### Encapsulation

```text
u = A^T * r + e1                    (mod q)
v = t^T * r + e2 + encode(m)        (mod q)
```

Here `A^T` is the transpose of `A`, and `encode(m)` places the message far enough from the other possible encodings that a little leftover noise can be rounded away.

### Decapsulation

The secret holder computes:

```text
v - s^T * u   (mod q)
```

The large terms containing `A` cancel. What remains is the encoded message plus a small residual noise term:

```text
encode(m) + e^T * r + e2 - s^T * e1
```

Rounding to the nearest valid encoding removes that residual and recovers `m`. The legitimate receiver can cancel the big structured part because they know `s`. An attacker sees noisy equations and has no corresponding shortcut.

## 🔢 A Worked Toy Example

This one-bit example was computed and checked in Python before the numbers were written here. It uses `q = 97`, a 3 by 3 public matrix, and encodes bit `0` as `0` and bit `1` as `48`, which is the floor of `q / 2`.

```text
q  = 97
A  = [[23, 41,  7],
      [18,  5, 62],
      [44, 29, 13]]
s  = [1, -1, 2]
e  = [1, 0, -1]
r  = [-1, 2, 1]
e1 = [0, 1, -1]
e2 = 1
m  = 1, so encode(m) = 48
```

### Step 1: Key generation

```text
A * s     = [93, 40, 41]   (mod 97)
t = A*s+e = [94, 40, 40]   (mod 97)
```

The public values are `A` and `t = [94, 40, 40]`. The secret `s = [1, -1, 2]` stays private.

### Step 2: Encapsulation

```text
A^T * r = [57, 95, 33]     (mod 97)
u       = [57, 96, 32]     (mod 97)
t^T * r = 26               (mod 97)
v       = 26 + 1 + 48 = 75 (mod 97)
```

The ciphertext in this toy is `u = [57, 96, 32]` and `v = 75`.

### Step 3: Decapsulation

```text
s^T * u       = 25         (mod 97)
v - s^T * u   = 75 - 25
              = 50         (mod 97)
```

The result is not exactly `48`. It is the encoding plus residual noise:

```text
e^T*r + e2 - s^T*e1 = -2 + 1 - (-3) = 2
encode(m) + residual = 48 + 2 = 50
```

`50` is distance `2` from the encoding of bit `1` and distance `47` from `0` around the modulo 97 circle, so rounding to the nearest encoding recovers `m = 1`. The check also asserted in code that the decapsulated value equals the encoding plus the residual.

### Step 4: Turn the noise off

If `e` had been zero, the public value would have been `t = [93, 40, 41]`. Gaussian elimination modulo 97 on `A * x = t` returns `[1, 96, 2]`, which is `[1, -1, 2]` with `-1` written modulo 97. That is the secret exactly.

With the noise present, solving the square toy system `A * x = [94, 40, 40]` as though it were exact returns `[8, 26, 15]`, not the small secret. In a real LWE instance there are many more noisy equations than this square teaching example, and they generally have no exact common solution at all. The attacker does not need just any solution to a simplified system. They need the hidden small secret behind the noise.

## 🎲 Noise Is The Whole Trick

| Setting | What an attacker faces |
| --- | --- |
| Noise off | Exact linear algebra. Gaussian elimination recovers the secret efficiently, classical or quantum |
| Noise on | Equations that are each slightly wrong. Exact elimination no longer reveals the small secret, and the best known attacks become expensive lattice computations |

Noise creates one engineering obligation: the residual left during decapsulation must almost never be large enough to round to the wrong encoding. For a one-bit encoding, failure begins when the residual crosses about `q / 4`, halfway between the two encodings. In the toy above, `q / 4` is about `24.25` and the residual was only `2`.

Real ML-KEM parameters, sampling distributions, and compression choices make an honest decryption failure astronomically rare. Production ML-KEM also applies the Fujisaki-Okamoto transform, usually shortened to the FO transform. Among other things, it re-derives and checks the encapsulation during decapsulation and uses **implicit rejection** for invalid ciphertexts: instead of announcing a useful error, the decapsulator returns a pseudorandom secret derived from private rejection material. That blocks attackers from using success and failure answers as an oracle.

## ⚛️ Why Shor Does Not Apply

Shor's algorithm is not a universal key breaker. It exploits a hidden period, or more generally an abelian hidden subgroup structure, and uses the quantum Fourier transform to extract that structure efficiently.

| System | Hidden structure | Effect of Shor |
| --- | --- | --- |
| ECDLP | Yes. Scalar multiplication by a generator has periodic, abelian group structure | Exponential classical search collapses to polynomial quantum time on a large fault-tolerant machine |
| Module-LWE | No known period for the quantum Fourier transform to exploit | Shor's period finding has nothing corresponding to grab |

The best known attacks on ML-KEM are lattice attacks, built around lattice reduction algorithms such as BKZ and primal or dual attack strategies. Their cost grows exponentially with the relevant lattice dimension and block size. Quantum computers can speed up pieces of those attacks, but the known gains are at most polynomial or Grover-like in the relevant search components. There is no known exponential-to-polynomial collapse of the kind Shor gives against ECDLP.

That sentence contains the honest limit: **no known**. Post-quantum resistant means the problem has resisted the best classical and quantum cryptanalysis brought against it and the standardized parameters include margin. It does not mean mathematics has issued a permanent certificate.

## 📏 Real Parameters: FIPS 203

Production ML-KEM uses `q = 3329` and polynomials of degree below `n = 256`. The module rank `k` changes across the three standardized parameter sets.

| Parameter set | `k` | NIST category | Encapsulation key | Ciphertext | Shared secret |
| --- | ---: | ---: | ---: | ---: | ---: |
| ML-KEM-512 | 2 | 1 | 800 bytes | 768 bytes | 32 bytes |
| ML-KEM-768 | 3 | 3 | 1,184 bytes | 1,088 bytes | 32 bytes |
| ML-KEM-1024 | 4 | 5 | 1,568 bytes | 1,568 bytes | 32 bytes |

The keys and ciphertexts are much larger than elliptic curve public keys. The computation is nevertheless fast, because it is mostly structured polynomial arithmetic modulo a small `q`, with no big integer exponentiation and no elliptic curve point search anywhere in normal operation.

## 🧪 Toy Simulation Vs Production ML-KEM

The app simulation and the worked example above teach the shape of the idea. They are not ML-KEM implementations. Honestly listed, the toy omits:

| Production piece | What it does |
| --- | --- |
| Polynomial modules over `Z_q[x] / (x^256 + 1)` | Each vector or matrix entry is a polynomial with 256 coefficients, not one number |
| Number theoretic transform (NTT) | Fast structured polynomial multiplication, the finite field cousin of an FFT |
| Centered binomial distribution (CBD) sampling | Precise generation of the small secrets and errors |
| Compression and decompression | Smaller keys and ciphertexts, with the added rounding error accounted for in the parameters |
| FO transform and implicit rejection | Chosen ciphertext security and no useful failure oracle |
| Constant-time implementation | No secret-dependent timing or memory access for side channel attackers to measure |
| Standardized encoding, hashing, randomness, and validation | Exact byte formats, domain separation, approved randomness, and input checks from FIPS 203 |

> ⚠️ **Warning:** the toy simulation is not secure. Its sizes are tiny, its randomness and encodings are for visibility, and it leaves out the protections above. Never protect real data with it, and never write production ML-KEM from a teaching simulation. Use a vetted, maintained cryptographic library that implements FIPS 203.

## 🎓 Teaching With The App And Slides

A demo order that keeps the story continuous with the rest of ECDLP Lab:

1. 🎯 **Recall the problem.** End the quantum section on Shor: ECDLP has a period, so a large fault-tolerant quantum computer breaks the key establishment, while harvest now, decrypt later makes the migration timely.
2. ⚖️ **Set the terminology first.** Use the ML-KEM slides to say resistant, not proven proof, before showing any mechanism. Students should hear the limit before the sales pitch.
3. 🎲 **Run the simulation with noise off.** Show exact equations falling to Gaussian elimination. This is the control experiment.
4. 🔐 **Turn the noise on.** Step through key generation, encapsulation, and decapsulation. Point at the cancellation of the large `A` terms and the small residual that rounding removes.
5. 📉 **Push the noise too far.** Show why a residual crossing about `q / 4` causes a decryption failure, then connect that to real parameter choices and the FO transform.
6. ⚛️ **Contrast the attacks.** Shor needs a period. Module-LWE offers no known period, so attackers are left with exponential lattice reduction rather than a polynomial quantum collapse.
7. 📏 **Finish at production scale.** Compare the toy with the FIPS 203 table, name what the toy omitted, and close on hybrid ECC plus ML-KEM and vetted libraries.

Good questions to ask the room:

- If the noise is what protects the secret, why can the legitimate receiver still decode?
- Why does making the noise larger not simply make the system better?
- What exactly would a future result have to discover for Shor-style period finding to threaten Module-LWE?
- Why deploy ML-KEM in hybrid with elliptic curves instead of switching in one jump?

## 📖 References

- [NIST FIPS 203, Module-Lattice-Based Key-Encapsulation Mechanism Standard](https://www.nist.gov/publications/module-lattice-based-key-encapsulation-mechanism-standard)
- [NIST FIPS 203 PDF](https://nvlpubs.nist.gov/nistpubs/FIPS/NIST.FIPS.203.pdf)
- [ECDLP Lab README](../README.md)
- [GPU race results](../gpu/RESULTS.md)

---

A NeuralSec Advisory teaching project. Toy parameters only in the simulation; production ML-KEM belongs in a vetted FIPS 203 library.
