#!/usr/bin/env python3
"""ECDLP Lab: GPU solver for aix1pro's RTX 3060 via OpenCL.

There is no CUDA toolkit (no nvcc) on aix1pro, so this uses the NVIDIA
OpenCL runtime that ships with the driver: the kernel below is compiled
by the driver at run time and executed on the RTX 3060. The OpenCL C
kernel is loaded through ctypes against libOpenCL.so.1; no extra
packages are installed.

Same search algorithm as the CPU solver: incremental search. Each GPU
thread owns a stride of candidates, starts at (chunk_base + thread)*G,
then repeatedly adds the step point S = nthreads*G (mixed Jacobian +
affine addition, no inversion per step) and compares against Q in
Jacobian coordinates. Across all threads a chunk examines
nthreads*iters consecutive candidates, exactly like the CPU walking
upward, only in parallel. Rate definitions differ in one honest way:
the CPU stops the instant it finds d, so its rate is d / time. A GPU
kernel launch always runs every thread for all its iterations, so the
GPU rate is (full chunks executed x chunk size) / time, the number of
candidates actually processed. Both are labelled in the output.

Curve: y^2 = x^3 + 1 over Fp, p = 2^45 - 1581, q = 2932031007271.
Modular multiplication folds a 128-bit product using 2^45 = 1581 (mod p),
the same reduction the CPU solver uses. Self-tests cross-check the GPU
modmul and scalar multiplication against Python big integers before any
timed run.
"""
import argparse
import ctypes
import json
import sys
import time

from verify_curve import P_FIELD as p, Q_ORDER as q, GX, GY, mul

KERNEL = r"""
#define P 35184372087251UL
#define CS 1581UL
#define MASK45 ((1UL<<45)-1UL)
#define C64 (1581UL<<19)
#define GX 6321681267021UL
#define GY 12926791956642UL

static ulong fold64(ulong x){
    ulong r = (x & MASK45) + (x >> 45) * CS;
    r = (r & MASK45) + (r >> 45) * CS;
    while (r >= P) r -= P;
    return r;
}
static ulong modmul(ulong a, ulong b){
    ulong hi = mul_hi(a, b);
    ulong lo = a * b;
    ulong r = fold64(lo) + fold64(hi * C64);
    if (r >= P) r -= P;
    return r;
}
static ulong modadd(ulong a, ulong b){ ulong r = a + b; if (r >= P) r -= P; return r; }
static ulong modsub(ulong a, ulong b){ return (a >= b) ? (a - b) : (a + P - b); }

typedef struct { ulong X, Y, Z; } Jac;

static Jac jac_double(Jac a){
    if (a.Z == 0 || a.Y == 0){ Jac r = {0, 1, 0}; return r; }
    ulong A = modmul(a.X, a.X);
    ulong B = modmul(a.Y, a.Y);
    ulong C = modmul(B, B);
    ulong t = modadd(a.X, B);
    ulong D = modadd(modsub(modsub(modmul(t, t), A), C),
                     modsub(modsub(modmul(t, t), A), C));
    ulong E = modadd(modadd(A, A), A);
    ulong F = modmul(E, E);
    Jac r;
    r.X = modsub(F, modadd(D, D));
    r.Y = modsub(modmul(E, modsub(D, r.X)), modmul(8UL, C));
    r.Z = modmul(modadd(a.Y, a.Y), a.Z);
    return r;
}

static Jac jac_mixed_add(Jac a, ulong x2, ulong y2){
    if (a.Z == 0){ Jac r = {x2, y2, 1}; return r; }
    ulong Z1Z1 = modmul(a.Z, a.Z);
    ulong U2 = modmul(x2, Z1Z1);
    ulong S2 = modmul(modmul(y2, a.Z), Z1Z1);
    ulong H = modsub(U2, a.X);
    if (H == 0){
        if (S2 == a.Y) return jac_double(a);
        Jac inf = {0, 1, 0}; return inf;
    }
    ulong HH = modmul(H, H);
    ulong I = modmul(4UL, HH);
    ulong J = modmul(H, I);
    ulong rr = modadd(modsub(S2, a.Y), modsub(S2, a.Y));
    ulong V = modmul(a.X, I);
    Jac r;
    r.X = modsub(modsub(modmul(rr, rr), J), modadd(V, V));
    r.Y = modsub(modmul(rr, modsub(V, r.X)), modadd(modmul(a.Y, J), modmul(a.Y, J)));
    r.Z = modmul(modadd(a.Z, a.Z), H);
    return r;
}

static Jac jac_add(Jac a, Jac b){
    if (a.Z == 0) return b;
    if (b.Z == 0) return a;
    ulong Z1Z1 = modmul(a.Z, a.Z);
    ulong Z2Z2 = modmul(b.Z, b.Z);
    ulong U1 = modmul(a.X, Z2Z2);
    ulong U2 = modmul(b.X, Z1Z1);
    ulong S1 = modmul(modmul(a.Y, b.Z), Z2Z2);
    ulong S2 = modmul(modmul(b.Y, a.Z), Z1Z1);
    if (U1 == U2){
        if (S1 != S2){ Jac inf = {0, 1, 0}; return inf; }
        return jac_double(a);
    }
    ulong H = modsub(U2, U1);
    ulong HH = modmul(H, H);
    ulong I = modmul(4UL, HH);
    ulong J = modmul(H, I);
    ulong rr = modadd(modsub(S2, S1), modsub(S2, S1));
    ulong V = modmul(U1, I);
    Jac r;
    r.X = modsub(modsub(modmul(rr, rr), J), modadd(V, V));
    r.Y = modsub(modmul(rr, modsub(V, r.X)), modadd(modmul(S1, J), modmul(S1, J)));
    ulong zs = modadd(a.Z, b.Z);
    r.Z = modmul(modsub(modsub(modmul(zs, zs), Z1Z1), Z2Z2), H);
    return r;
}

static Jac scalar_mul_G(ulong k){
    Jac R = {0, 1, 0};
    Jac A = {GX, GY, 1};
    while (k){
        if (k & 1UL) R = jac_add(R, A);
        A = jac_double(A);
        k >>= 1;
    }
    return R;
}

static int jac_eq_affine(Jac a, ulong qx, ulong qy){
    if (a.Z == 0) return 0;
    ulong z2 = modmul(a.Z, a.Z);
    if (a.X != modmul(qx, z2)) return 0;
    return a.Y == modmul(qy, modmul(z2, a.Z));
}

__kernel void test_modmul(__global const ulong *a, __global const ulong *b,
                          __global ulong *out){
    uint i = get_global_id(0);
    out[i] = modmul(a[i], b[i]);
}

__kernel void test_scalmul(__global const ulong *es, __global ulong *out){
    uint i = get_global_id(0);
    Jac R = scalar_mul_G(es[i]);
    out[3*i] = R.X; out[3*i+1] = R.Y; out[3*i+2] = R.Z;
}

__kernel void test_walk(uint n, __global ulong *out){
    Jac R = {GX, GY, 1};
    for (uint i = 1; i < n; i++) R = jac_mixed_add(R, GX, GY);
    out[0] = R.X; out[1] = R.Y; out[2] = R.Z;
}

__kernel void search(ulong Qx, ulong Qy, ulong Sx, ulong Sy,
                     ulong chunk_base, uint iters,
                     __global uint *flag, __global ulong *out_d){
    ulong idx = get_global_id(0);
    ulong n = get_global_size(0);
    ulong e0 = chunk_base + idx;
    Jac R = scalar_mul_G(e0);
    for (uint i = 0; i < iters; i++){
        if (jac_eq_affine(R, Qx, Qy)){
            *out_d = e0 + (ulong)i * n;
            *flag = 1;
            return;
        }
        R = jac_mixed_add(R, Sx, Sy);
    }
}
"""

# ---------------------------------------------------------------- OpenCL --
cl = ctypes.CDLL("libOpenCL.so.1")
for _f in ("clCreateContext", "clCreateCommandQueue",
           "clCreateProgramWithSource", "clCreateKernel", "clCreateBuffer"):
    getattr(cl, _f).restype = ctypes.c_void_p
cl_int, cl_uint = ctypes.c_int32, ctypes.c_uint32
cl_ulong = ctypes.c_uint64
size_t = ctypes.c_size_t


def _err(code, what):
    if code != 0:
        raise RuntimeError(f"OpenCL error {code} in {what}")


class GPU:
    def __init__(self):
        err = cl_int(0)
        nplat = cl_uint(0)
        _err(cl.clGetPlatformIDs(0, None, ctypes.byref(nplat)), "platforms")
        plats = (ctypes.c_void_p * nplat.value)()
        _err(cl.clGetPlatformIDs(nplat.value, plats, None), "platforms2")
        self.dev = ctypes.c_void_p(0)
        found = False
        for i in range(nplat.value):
            ndev = cl_uint(0)
            if cl.clGetDeviceIDs(plats[i], 1 << 2, 0, None,
                                 ctypes.byref(ndev)) != 0:  # GPU type = 4
                # CL_DEVICE_TYPE_GPU == 4; retry with ALL == 0xFFFFFFFF
                _err(cl.clGetDeviceIDs(plats[i], 0xFFFFFFFF, 0, None,
                                       ctypes.byref(ndev)), "devices")
            devs = (ctypes.c_void_p * ndev.value)()
            _err(cl.clGetDeviceIDs(plats[i], 0xFFFFFFFF, ndev.value, devs,
                                   None), "devices2")
            for j in range(ndev.value):
                name = ctypes.create_string_buffer(256)
                cl.clGetDeviceInfo(devs[j], 0x102B, 256, name, None)
                if b"RTX" in name.value or b"GeForce" in name.value:
                    self.dev = ctypes.c_void_p(devs[j])
                    self.name = name.value.decode()
                    found = True
                    break
            if found:
                break
        if not found:
            raise RuntimeError("no NVIDIA GPU device found via OpenCL")
        self.ctx = cl.clCreateContext(None, 1, ctypes.byref(self.dev),
                                      None, None, ctypes.byref(err))
        _err(err.value, "context")
        self.queue = cl.clCreateCommandQueue(self.ctx, self.dev, 0,
                                             ctypes.byref(err))
        _err(err.value, "queue")
        src = KERNEL.encode()
        srclen = size_t(len(src))
        self.prog = cl.clCreateProgramWithSource(
            self.ctx, 1, ctypes.byref(ctypes.c_char_p(src)),
            ctypes.byref(srclen), ctypes.byref(err))
        _err(err.value, "program")
        rc = cl.clBuildProgram(self.prog, 1, ctypes.byref(self.dev),
                               None, None, None)
        if rc != 0:
            log = ctypes.create_string_buffer(8192)
            cl.clGetProgramBuildInfo(self.prog, self.dev, 0x1183, 8192,
                                     log, None)
            raise RuntimeError(f"build failed {rc}: {log.value.decode()}")

    def kernel(self, name):
        err = cl_int(0)
        k = cl.clCreateKernel(self.prog, name.encode(), ctypes.byref(err))
        _err(err.value, f"kernel {name}")
        return k

    def buffer(self, size, flags=1):  # CL_MEM_READ_WRITE == 1
        err = cl_int(0)
        buf = cl.clCreateBuffer(self.ctx, flags, size, None,
                                ctypes.byref(err))
        _err(err.value, "buffer")
        return buf

    def write(self, buf, data):
        _err(cl.clEnqueueWriteBuffer(self.queue, buf, 1, 0,
                                     ctypes.sizeof(data),
                                     data, 0, None, None), "write")

    def read(self, buf, data):
        _err(cl.clEnqueueReadBuffer(self.queue, buf, 1, 0,
                                    ctypes.sizeof(data),
                                    data, 0, None, None), "read")

    def run(self, kern, global_size):
        gs = size_t(global_size)
        _err(cl.clEnqueueNDRangeKernel(self.queue, kern, 1, None,
                                       ctypes.byref(gs), None, 0, None,
                                       None), "ndrange")
        _err(cl.clFinish(self.queue), "finish")


def set_args(kern, args):
    for i, (val, typ) in enumerate(args):
        if typ == "buf":
            v = val if isinstance(val, ctypes.c_void_p) else ctypes.c_void_p(val)
            _err(cl.clSetKernelArg(kern, i, ctypes.sizeof(ctypes.c_void_p),
                                   ctypes.byref(v)), f"arg{i}")
        elif typ == "ulong":
            v = cl_ulong(val)
            _err(cl.clSetKernelArg(kern, i, 8, ctypes.byref(v)), f"arg{i}")
        elif typ == "uint":
            v = cl_uint(val)
            _err(cl.clSetKernelArg(kern, i, 4, ctypes.byref(v)), f"arg{i}")


# -------------------------------------------------------------- self-tests --
def selftest(gpu):
    import random
    rng = random.Random(42)
    n = 4096
    a = [rng.randrange(p) for _ in range(n)]
    b = [rng.randrange(p) for _ in range(n)]
    A = (cl_ulong * n)(*a)
    B = (cl_ulong * n)(*b)
    O = (cl_ulong * n)()
    ba, bb, bo = gpu.buffer(8 * n), gpu.buffer(8 * n), gpu.buffer(8 * n)
    gpu.write(ba, A)
    gpu.write(bb, B)
    k = gpu.kernel("test_modmul")
    set_args(k, [(ba, "buf"), (bb, "buf"), (bo, "buf")])
    gpu.run(k, n)
    gpu.read(bo, O)
    for i in range(n):
        assert O[i] == (a[i] * b[i]) % p, f"modmul mismatch at {i}"
    es = [1, 2, 3, 12345, q - 2, q - 1, 987654321234 % q]
    E = (cl_ulong * len(es))(*es)
    O3 = (cl_ulong * (3 * len(es)))()
    be, bo3 = gpu.buffer(8 * len(es)), gpu.buffer(24 * len(es))
    gpu.write(be, E)
    k2 = gpu.kernel("test_scalmul")
    set_args(k2, [(be, "buf"), (bo3, "buf")])
    gpu.run(k2, len(es))
    gpu.read(bo3, O3)
    for i, e in enumerate(es):
        X, Y, Z = O3[3 * i], O3[3 * i + 1], O3[3 * i + 2]
        want = mul(e, (GX, GY))
        if want is None:
            assert Z == 0, f"scalarmul {e}: expected infinity"
        else:
            z2 = pow(Z, -2, p)
            assert (X * z2) % p == want[0] and (Y * pow(Z, -3, p)) % p == want[1], \
                f"scalarmul mismatch at e={e}"
    # Mixed-addition walk: 100000 incremental steps must match Python.
    OW = (cl_ulong * 3)()
    bw = gpu.buffer(24)
    kw = gpu.kernel("test_walk")
    set_args(kw, [(100000, "uint"), (bw, "buf")])
    gpu.run(kw, 1)
    gpu.read(bw, OW)
    want = mul(100000, (GX, GY))
    assert OW[2] != 0
    assert (OW[0] * pow(OW[2], -2, p)) % p == want[0]
    assert (OW[1] * pow(OW[2], -3, p)) % p == want[1]
    print(f"SELFTEST OK on {gpu.name}: modmul x{n}, scalarmul x{len(es)}, "
          f"mixed-add walk x100000, "
          f"(incl. (q-1)*G; q*G = infinity is checked in verify_curve.py "
          f"and the CPU self-test)")


# ----------------------------------------------------------------- search --
def search(gpu, qx, qy, threads, iters, max_seconds=3600):
    S = mul(threads, (GX, GY))
    kern = gpu.kernel("search")
    flagbuf = gpu.buffer(4)
    outbuf = gpu.buffer(8)
    chunk = threads * iters
    base = 1
    chunks = 0
    t0 = time.perf_counter()
    while True:
        zero = (cl_uint * 1)(0)
        gpu.write(flagbuf, zero)
        set_args(kern, [(qx, "ulong"), (qy, "ulong"),
                        (S[0], "ulong"), (S[1], "ulong"),
                        (base, "ulong"), (iters, "uint"),
                        (flagbuf, "buf"), (outbuf, "buf")])
        gpu.run(kern, threads)
        chunks += 1
        flag = (cl_uint * 1)()
        gpu.read(flagbuf, flag)
        if flag[0]:
            out = (cl_ulong * 1)()
            gpu.read(outbuf, out)
            # A kernel launch runs every thread for all its iterations,
            # so the candidates actually processed are the full chunks
            # executed, not just d. That is the honest throughput basis.
            return out[0], time.perf_counter() - t0, chunks * chunk
        base += chunk
        if time.perf_counter() - t0 > max_seconds:
            raise TimeoutError(f"not found below {base} in {max_seconds}s")
        if base >= q:
            raise RuntimeError("search space exhausted")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("qx", type=int)
    ap.add_argument("qy", type=int)
    ap.add_argument("--threads", type=int, default=262144)
    ap.add_argument("--iters", type=int, default=2048)
    ap.add_argument("--selftest-only", action="store_true")
    args = ap.parse_args()
    gpu = GPU()
    print(f"device: {gpu.name}", file=sys.stderr)
    selftest(gpu)
    if args.selftest_only:
        return
    d, dt, examined = search(gpu, args.qx, args.qy, args.threads,
                             args.iters)
    chk = mul(d, (GX, GY))
    verified = chk == (args.qx, args.qy)
    print(json.dumps({"solver": "gpu-opencl", "device": gpu.name,
                      "found": d, "seconds": round(dt, 4),
                      "candidates_examined": examined,
                      "per_sec": round(examined / dt),
                      "verified": verified}))
    sys.exit(0 if verified else 1)


if __name__ == "__main__":
    main()
