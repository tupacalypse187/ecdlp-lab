// ECDLP Lab: single-threaded CPU solver (gcc -O3).
//
// Same search algorithm as the GPU solver: incremental search.
// Start at R = 1*G and repeatedly add G (mixed Jacobian + affine addition,
// no modular inversion per step). After each addition compare R with the
// target Q in Jacobian coordinates. The candidate count examined when the
// key d is found is exactly d, the same definition the GPU driver reports.
//
// Curve: y^2 = x^3 + 1 over Fp, p = 2^45 - 1581, subgroup order
// q = 2932031007271 (prime), cofactor 12. See verify_curve.py.
//
// Modular multiplication uses the special form of p: 2^45 = 1581 (mod p),
// so a 128-bit product is reduced by folding, with no division in the
// timed loop. A self-test cross-checks the folding against __int128 % p.

#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <stdbool.h>
#include <string.h>
#include <time.h>

static const uint64_t P  = 35184372087251ULL;   // 2^45 - 1581
static const uint64_t CS = 1581ULL;             // p = 2^45 - CS
static const uint64_t MASK45 = (1ULL << 45) - 1;
static const uint64_t C64 = (1581ULL << 19);    // 2^64 mod p = CS * 2^19
static const uint64_t QORD = 2932031007271ULL;
static const uint64_t GX = 6321681267021ULL;
static const uint64_t GY = 12926791956642ULL;

static inline uint64_t fold64(uint64_t x) {
    // x < 2^64 -> x mod p, fully reduced. 2^45 = CS (mod p).
    uint64_t r = (x & MASK45) + (x >> 45) * CS;   // < 2^45 + 2^30
    r = (r & MASK45) + (r >> 45) * CS;            // < 2^45 + 1581
    while (r >= P) r -= P;
    return r;
}

static inline uint64_t modmul(uint64_t a, uint64_t b) {
    unsigned __int128 prod = (unsigned __int128)a * b;  // < 2^90
    uint64_t hi = (uint64_t)(prod >> 64);                // < 2^26
    uint64_t lo = (uint64_t)prod;
    uint64_t r = fold64(lo) + fold64(hi * C64);          // hi*C64 < 2^56
    if (r >= P) r -= P;
    return r;
}

static inline uint64_t modadd(uint64_t a, uint64_t b) {
    uint64_t r = a + b;
    if (r >= P) r -= P;
    return r;
}
static inline uint64_t modsub(uint64_t a, uint64_t b) {
    return (a >= b) ? (a - b) : (a + P - b);
}
static inline uint64_t moddbl(uint64_t a) { return modadd(a, a); }

// ---- Jacobian point, affine target / step -------------------------------
typedef struct { uint64_t X, Y, Z; } Jac;   // Z == 0 means infinity

static Jac jac_double(Jac a) {
    if (a.Z == 0 || a.Y == 0) return (Jac){0, 1, 0};
    uint64_t A = modmul(a.X, a.X);
    uint64_t B = modmul(a.Y, a.Y);
    uint64_t C = modmul(B, B);
    uint64_t t = modadd(a.X, B);
    uint64_t D = moddbl(modsub(modsub(modmul(t, t), A), C));
    uint64_t E = modadd(modadd(A, A), A);              // 3*A (curve a = 0)
    uint64_t F = modmul(E, E);
    Jac r;
    r.X = modsub(F, moddbl(D));
    r.Y = modsub(modmul(E, modsub(D, r.X)), modmul(8, C));
    r.Z = modmul(moddbl(a.Y), a.Z);
    return r;
}

// Mixed addition: Jacobian a + affine (x2, y2), for curve a = 0.
static Jac jac_mixed_add(Jac a, uint64_t x2, uint64_t y2) {
    if (a.Z == 0) return (Jac){x2, y2, 1};
    uint64_t Z1Z1 = modmul(a.Z, a.Z);
    uint64_t U2 = modmul(x2, Z1Z1);
    uint64_t S2 = modmul(modmul(y2, a.Z), Z1Z1);
    uint64_t H = modsub(U2, a.X);
    if (H == 0) {
        if (S2 == a.Y) return jac_double(a);
        return (Jac){0, 1, 0};                          // a + (-a)
    }
    uint64_t HH = modmul(H, H);
    uint64_t I = modmul(4, HH);
    uint64_t J = modmul(H, I);
    uint64_t r_ = moddbl(modsub(S2, a.Y));
    uint64_t V = modmul(a.X, I);
    Jac r;
    r.X = modsub(modsub(modmul(r_, r_), J), moddbl(V));
    r.Y = modsub(modmul(r_, modsub(V, r.X)), moddbl(modmul(a.Y, J)));
    r.Z = modmul(moddbl(a.Z), H);   // ((Z+1)^2 - Z^2 - 1) * H = 2*Z*H
    return r;
}

static bool jac_eq_affine(Jac a, uint64_t qx, uint64_t qy) {
    if (a.Z == 0) return false;
    uint64_t z2 = modmul(a.Z, a.Z);
    if (a.X != modmul(qx, z2)) return false;
    return a.Y == modmul(qy, modmul(z2, a.Z));
}

// ---- Untimed verification path (affine, with inversion) ------------------
static uint64_t modinv(uint64_t a) {
    int64_t t = 0, nt = 1;
    uint64_t r = P, nr = a;
    while (nr) {
        uint64_t qq = r / nr;
        int64_t tmp = t - (int64_t)qq * nt; t = nt; nt = tmp;
        uint64_t tr = r - qq * nr; r = nr; nr = tr;
    }
    if (t < 0) t += (int64_t)P;
    return (uint64_t)t;
}

typedef struct { uint64_t x, y; bool inf; } Aff;

static Aff aff_add(Aff a, Aff b) {
    if (a.inf) return b;
    if (b.inf) return a;
    uint64_t lam;
    if (a.x == b.x && modadd(a.y, b.y) == 0) return (Aff){0, 0, true};
    if (a.x == b.x && a.y == b.y)
        lam = modmul(modmul(3, modmul(a.x, a.x)), modinv(moddbl(a.y)));
    else
        lam = modmul(modsub(b.y, a.y), modinv(modsub(b.x, a.x)));
    Aff r; r.inf = false;
    r.x = modsub(modsub(modmul(lam, lam), a.x), b.x);
    r.y = modsub(modmul(lam, modsub(a.x, r.x)), a.y);
    return r;
}

static Aff aff_mul(uint64_t k, Aff a) {
    Aff r = {0, 0, true}, add = a;
    while (k) {
        if (k & 1) r = aff_add(r, add);
        add = aff_add(add, add);
        k >>= 1;
    }
    return r;
}

static double now_sec(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return ts.tv_sec + ts.tv_nsec * 1e-9;
}

int main(int argc, char **argv) {
    if (argc >= 2 && strcmp(argv[1], "--selftest") == 0) {
        uint64_t s = 88172645463325252ULL;
        for (int i = 0; i < 1000000; i++) {
            s ^= s << 13; s ^= s >> 7; s ^= s << 17;
            uint64_t a = s % P;
            s ^= s << 13; s ^= s >> 7; s ^= s << 17;
            uint64_t b = s % P;
            uint64_t want = (uint64_t)((unsigned __int128)a * b % P);
            if (modmul(a, b) != want) { printf("SELFTEST FAIL\n"); return 1; }
        }
        // Generator order check on the untimed path: q*G must be infinity.
        Aff G = {GX, GY, false};
        if (!aff_mul(QORD, G).inf) { printf("SELFTEST FAIL order\n"); return 1; }
        // Incremental walk check: 100000 mixed additions must land on
        // the same point as the independent affine scalar multiplication.
        Jac W = {GX, GY, 1};
        for (int i = 1; i < 100000; i++) W = jac_mixed_add(W, GX, GY);
        Aff want = aff_mul(100000, G);
        if (!jac_eq_affine(W, want.x, want.y)) {
            printf("SELFTEST FAIL walk\n"); return 1;
        }
        printf("SELFTEST OK (modmul x1000000, q*G = infinity, "
               "mixed-add walk x100000)\n");
        return 0;
    }
    if (argc != 3) {
        fprintf(stderr, "usage: %s Qx Qy\n", argv[0]);
        return 2;
    }
    uint64_t qx = strtoull(argv[1], NULL, 10);
    uint64_t qy = strtoull(argv[2], NULL, 10);

    double t0 = now_sec();
    Jac R = {GX, GY, 1};                    // candidate d = 1
    uint64_t d = 1;
    while (!jac_eq_affine(R, qx, qy)) {
        R = jac_mixed_add(R, GX, GY);
        d++;
        if (d >= QORD) { printf("NOT FOUND\n"); return 1; }
    }
    double dt = now_sec() - t0;

    Aff chk = aff_mul(d, (Aff){GX, GY, false});
    bool verified = !chk.inf && chk.x == qx && chk.y == qy;
    printf("{\"solver\":\"cpu\",\"found\":%llu,\"seconds\":%.4f,"
           "\"candidates\":%llu,\"per_sec\":%.0f,\"verified\":%s}\n",
           (unsigned long long)d, dt, (unsigned long long)d,
           d / dt, verified ? "true" : "false");
    return verified ? 0 : 1;
}
