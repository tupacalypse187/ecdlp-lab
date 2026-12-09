#!/usr/bin/env python3
"""Verify the ECDLP Lab GPU curve parameters from scratch.

Curve:  y^2 = x^3 + 1  over Fp,  p = 2^45 - 1581 (prime)
Claim:  p % 3 == 2, so #E(Fp) = p + 1 (j = 0 family).
        p + 1 = 12 * q with q = 2932031007271 prime.
        G = 12 * P0 for a found point P0 has order exactly q.
Every claim is checked here with plain big-integer arithmetic.
"""
P_FIELD = 35184372087251          # 2^45 - 1581
C_SMALL = 1581
Q_ORDER = 2932031007271           # prime subgroup order
COFACTOR = 12
GX = 6321681267021
GY = 12926791956642


def is_prime(n):
    if n < 2:
        return False
    for s in [2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37]:
        if n % s == 0:
            return n == s
    d, r = n - 1, 0
    while d % 2 == 0:
        d //= 2
        r += 1
    for a in [2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47]:
        x = pow(a, d, n)
        if x in (1, n - 1):
            continue
        for _ in range(r - 1):
            x = x * x % n
            if x == n - 1:
                break
        else:
            return False
    return True


def add(P, Q, p=P_FIELD):
    if P is None:
        return Q
    if Q is None:
        return P
    x1, y1 = P
    x2, y2 = Q
    if x1 == x2 and (y1 + y2) % p == 0:
        return None
    if P == Q:
        lam = (3 * x1 * x1) * pow(2 * y1, -1, p) % p
    else:
        lam = (y2 - y1) * pow(x2 - x1, -1, p) % p
    x3 = (lam * lam - x1 - x2) % p
    return (x3, (lam * (x1 - x3) - y1) % p)


def mul(k, P, p=P_FIELD):
    R, A = None, P
    while k:
        if k & 1:
            R = add(R, A, p)
        A = add(A, A, p)
        k >>= 1
    return R


def main():
    p = P_FIELD
    assert p == 2**45 - C_SMALL, "p is not 2^45 - 1581"
    assert is_prime(p), "p is not prime"
    assert p % 3 == 2, "p % 3 != 2, the #E = p+1 claim would not hold"
    assert (p + 1) == COFACTOR * Q_ORDER, "p+1 != 12*q"
    assert is_prime(Q_ORDER), "q is not prime"
    G = (GX, GY)
    assert (GY * GY - (GX * GX * GX + 1)) % p == 0, "G is not on the curve"
    assert mul(Q_ORDER, G) is None, "q*G != infinity: order claim fails"
    assert mul(Q_ORDER - 1, G) is not None, "(q-1)*G == infinity: order < q"
    # q is prime and q*G = inf and G != inf, so the order of G is exactly q.
    assert mul(1, G) == G and mul(2, G) == add(G, G)
    print("curve OK: p =", p, " q =", Q_ORDER, " bits(q) =", Q_ORDER.bit_length())
    print("G =", G, " order exactly q (q prime, q*G = infinity, G != infinity)")


if __name__ == "__main__":
    main()
