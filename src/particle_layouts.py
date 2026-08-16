"""Four memory layouts for the same particle system, plus the kernels that walk them.

The prototype models an N-body particle system, the workload family that
dominates the molecular-dynamics projects (LAMMPS, GROMACS, GOMC, Qbox) in the
Azad et al. (2023) dataset. Every layout below stores identical data and every
kernel computes an identical result; the only thing that changes is where the
bytes live relative to one another.

Layouts, in the order the report presents them:

    LinkedParticleList  pointer-chased nodes      (the std::list / forward_list
                                                   pattern that CGAL-8855eb5 and
                                                   TileDB-d51b082 removed)
    ParticleListAoS     Python list of objects    array-of-structures, one heap
                                                   object with a __dict__ each
    ParticleListSlots   same, but __slots__       array-of-structures without
                                                   the per-object dict
    ParticleStructAoS   NumPy structured array    true AoS: fields interleaved
                                                   inside one contiguous buffer
    ParticleSoA         NumPy columnar arrays     structure-of-arrays, one
                                                   contiguous buffer per field

ParticleStructAoS and ParticleSoA matter most. They run the same NumPy code on
the same element count, so comparing them isolates the cost of memory layout
from the cost of the Python interpreter. Everything above them in the list
conflates the two.

Run this file directly to execute the correctness tests.
"""

import numpy as np

# Six 8-byte fields per particle: position, velocity, mass, charge.
FIELDS = ("x", "y", "vx", "vy", "mass", "charge")
RECORD_DTYPE = np.dtype([(name, np.float64) for name in FIELDS])
BYTES_PER_FIELD = 8
RECORD_BYTES = BYTES_PER_FIELD * len(FIELDS)   # 48 bytes; cache line is 64


def reference_data(n, seed=532):
    """The same n particles, as plain NumPy columns, for every layout to load."""
    rng = np.random.default_rng(seed)
    return {
        "x": rng.random(n) * 100.0,
        "y": rng.random(n) * 100.0,
        "vx": rng.standard_normal(n),
        "vy": rng.standard_normal(n),
        "mass": rng.random(n) + 0.5,
        "charge": rng.standard_normal(n),
    }


# ------------------------------------------------------- pointer-chased list

class _Node:
    """One linked-list node. Each is a separate heap allocation, so consecutive
    particles land wherever the allocator puts them."""

    __slots__ = FIELDS + ("next",)

    def __init__(self, x, y, vx, vy, mass, charge):
        self.x = x
        self.y = y
        self.vx = vx
        self.vy = vy
        self.mass = mass
        self.charge = charge
        self.next = None


class LinkedParticleList:
    """Singly linked list. Traversal cost is dominated by dependent loads: the
    address of particle i+1 is not known until particle i has been fetched, so
    the hardware prefetcher cannot run ahead."""

    def __init__(self, data):
        self.head = None
        self.n = len(data["x"])
        tail = None
        for i in range(self.n):
            node = _Node(*(float(data[f][i]) for f in FIELDS))
            if tail is None:
                self.head = node
            else:
                tail.next = node
            tail = node

    def kinetic_energy(self):
        total = 0.0
        node = self.head
        while node is not None:
            total += 0.5 * node.mass * (node.vx * node.vx + node.vy * node.vy)
            node = node.next
        return total

    def advance(self, dt):
        node = self.head
        while node is not None:
            node.x += node.vx * dt
            node.y += node.vy * dt
            node = node.next


# ------------------------------------------------------ array of structures

class _Particle:
    """Attributes live in a per-instance __dict__, so one particle costs an
    object header, a dict, and six boxed floats scattered across the heap."""

    def __init__(self, x, y, vx, vy, mass, charge):
        self.x = x
        self.y = y
        self.vx = vx
        self.vy = vy
        self.mass = mass
        self.charge = charge


class _ParticleSlots:
    """Same fields, but __slots__ replaces the dict with a fixed-size inline
    array of pointers. Fewer bytes and one less indirection per attribute."""

    __slots__ = FIELDS

    def __init__(self, x, y, vx, vy, mass, charge):
        self.x = x
        self.y = y
        self.vx = vx
        self.vy = vy
        self.mass = mass
        self.charge = charge


class _ObjectListBase:
    """A Python list of particle objects. The list itself is contiguous, but it
    holds pointers; the particle payloads are scattered."""

    particle_type = None

    def __init__(self, data):
        n = len(data["x"])
        self.n = n
        cls = self.particle_type
        self.items = [cls(*(float(data[f][i]) for f in FIELDS))
                      for i in range(n)]

    def kinetic_energy(self):
        total = 0.0
        for p in self.items:
            total += 0.5 * p.mass * (p.vx * p.vx + p.vy * p.vy)
        return total

    def advance(self, dt):
        for p in self.items:
            p.x += p.vx * dt
            p.y += p.vy * dt


class ParticleListAoS(_ObjectListBase):
    particle_type = _Particle


class ParticleListSlots(_ObjectListBase):
    particle_type = _ParticleSlots


# ------------------------------- NumPy structured array: interleaved fields

class ParticleStructAoS:
    """True array-of-structures inside one contiguous NumPy buffer.

    Memory looks like  x0 y0 vx0 vy0 m0 q0 | x1 y1 vx1 vy1 m1 q1 | ...
    Reading only `vx` therefore walks the buffer with a 48-byte stride, so each
    64-byte cache line delivers at most two useful values and the rest of the
    line is fetched and discarded.
    """

    def __init__(self, data):
        n = len(data["x"])
        self.n = n
        self.rec = np.zeros(n, dtype=RECORD_DTYPE)
        for f in FIELDS:
            self.rec[f] = data[f]

    def kinetic_energy(self):
        r = self.rec
        return float(np.sum(0.5 * r["mass"] * (r["vx"] ** 2 + r["vy"] ** 2)))

    def advance(self, dt):
        r = self.rec
        r["x"] += r["vx"] * dt
        r["y"] += r["vy"] * dt

    def nbytes(self):
        return self.rec.nbytes


# ------------------------------ NumPy structure of arrays: one array per field

class ParticleSoA:
    """Structure-of-arrays: each field is its own contiguous buffer.

    Memory looks like  x0 x1 x2 ... | y0 y1 y2 ... | vx0 vx1 vx2 ... | ...
    A kernel that reads only `vx` and `vy` touches only those two buffers, and
    every byte of every cache line it pulls is used.
    """

    def __init__(self, data):
        n = len(data["x"])
        self.n = n
        for f in FIELDS:
            # copy=True so the layout genuinely owns its buffers; otherwise it
            # would alias the caller's arrays and the footprint measurement
            # would credit it with zero bytes.
            setattr(self, f, np.array(data[f], dtype=np.float64, copy=True))

    def kinetic_energy(self):
        return float(np.sum(0.5 * self.mass * (self.vx ** 2 + self.vy ** 2)))

    def advance(self, dt):
        self.x += self.vx * dt
        self.y += self.vy * dt

    def nbytes(self):
        return sum(getattr(self, f).nbytes for f in FIELDS)


ALL_LAYOUTS = {
    "linked list": LinkedParticleList,
    "AoS (objects)": ParticleListAoS,
    "AoS (__slots__)": ParticleListSlots,
    "AoS (NumPy struct)": ParticleStructAoS,
    "SoA (NumPy columns)": ParticleSoA,
}

# The pair that differs only in layout, with the interpreter held constant.
CONTROLLED_PAIR = ("AoS (NumPy struct)", "SoA (NumPy columns)")


# ------------------------------------------------------------------- tests

def _test_equivalence():
    """Every layout must produce the same physics, or the timings compare
    nothing. Tolerances are floating-point ordering, not algorithmic."""
    data = reference_data(5000)
    expected_ke = float(np.sum(0.5 * data["mass"]
                               * (data["vx"] ** 2 + data["vy"] ** 2)))
    dt = 0.01
    expected_x = data["x"] + data["vx"] * dt

    for name, cls in ALL_LAYOUTS.items():
        system = cls(data)
        ke = system.kinetic_energy()
        assert abs(ke - expected_ke) < 1e-6 * abs(expected_ke), \
            f"{name}: kinetic energy {ke} != {expected_ke}"

        system.advance(dt)
        if isinstance(system, LinkedParticleList):
            got = np.array([], dtype=np.float64)
            node, xs = system.head, []
            while node is not None:
                xs.append(node.x)
                node = node.next
            got = np.array(xs)
        elif isinstance(system, _ObjectListBase):
            got = np.array([p.x for p in system.items])
        elif isinstance(system, ParticleStructAoS):
            got = system.rec["x"].copy()
        else:
            got = system.x.copy()
        assert np.allclose(got, expected_x, rtol=1e-12), f"{name}: advance()"
        print(f"  {name:22s} OK  (KE = {ke:.6f})")


def _test_layout_properties():
    """Confirm the structured array really is interleaved and the columnar one
    really is contiguous, since the whole experiment rests on it."""
    data = reference_data(1000)
    aos = ParticleStructAoS(data)
    soa = ParticleSoA(data)

    assert aos.rec["vx"].strides[0] == RECORD_BYTES, \
        f"structured field stride is {aos.rec['vx'].strides[0]}, expected {RECORD_BYTES}"
    assert soa.vx.strides[0] == BYTES_PER_FIELD, "SoA column is not contiguous"
    assert not aos.rec["vx"].flags["C_CONTIGUOUS"], "AoS field view should be strided"
    assert soa.vx.flags["C_CONTIGUOUS"], "SoA column should be contiguous"
    assert aos.nbytes() == soa.nbytes(), "layouts must store equal bytes"

    print(f"  AoS field stride       {aos.rec['vx'].strides[0]} bytes "
          f"(record = {RECORD_BYTES} B, cache line = 64 B)")
    print(f"  SoA field stride       {soa.vx.strides[0]} bytes (contiguous)")
    print(f"  identical payload      {aos.nbytes()} bytes each")


def main():
    print("Equivalence across layouts")
    _test_equivalence()
    print("\nLayout properties")
    _test_layout_properties()
    print("\nAll tests passed.")


if __name__ == "__main__":
    main()
