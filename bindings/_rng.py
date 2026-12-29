"""State and buffer adapters for the shared Blood simulation generator."""

import ctypes as c
from . import _lib

_lib.nq_mix.argtypes = [c.c_uint64, c.c_uint64]
_lib.nq_mix.restype = c.c_int64
_lib.nq_random.argtypes = [c.POINTER(c.c_uint64), c.c_size_t, c.c_uint64]
_lib.nq_random.restype = c.c_double


def splitmix64(base, index):
    return _lib.nq_mix(base, index)


class Xoshiro128:
    def __init__(self, seed):
        self._s = [
            w
            for i in range(2)
            for w in (
                splitmix64(seed, i) & 0xFFFFFFFF,
                (splitmix64(seed, i) >> 32) & 0xFFFFFFFF,
            )
        ]

    def _draw(self, bound):
        words = (c.c_uint64 * 4)(*self._s)
        result = _lib.nq_random(words, 4, bound)
        self._s = list(words)
        return result

    def next(self):
        return int(self._draw(2**32))

    def next_int(self, bound):
        if not 0 < bound < 2**32:
            raise ValueError("bound must be in [1, 2^32)")
        return int(self._draw(bound))

    def next_double(self):
        return self._draw(0)

    def shuffle(self, items):
        for i in range(len(items) - 1, 0, -1):
            j = self.next_int(i + 1)
            items[i], items[j] = items[j], items[i]


class Xoshiro128Array:
    def __init__(self, seeds):
        self._streams = [Xoshiro128(int(seed)) for seed in seeds]

    @property
    def size(self):
        return len(self._streams)

    def next(self, where=None):
        import numpy as np

        indices = range(self.size) if where is None else where
        return np.array([self._streams[i].next() for i in indices], dtype=np.int64)

    def next_int(self, bound, where=None):
        import numpy as np

        indices = range(self.size) if where is None else where
        limits = np.broadcast_to(bound, (len(indices),))
        return np.array(
            [self._streams[i].next_int(int(b)) for i, b in zip(indices, limits)],
            dtype=np.int64,
        )

    def next_double(self):
        import numpy as np

        return np.array([g.next_double() for g in self._streams])
