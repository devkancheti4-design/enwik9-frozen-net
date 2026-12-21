"""enwik9 cut at every page start, titles, and each page's links."""
import mmap
import re

import numpy as np

import os
E9 = os.environ.get("E9", "enwik9")
LINK = re.compile(rb"\[\[")
TARGET = re.compile(rb"[^\[\]|#\n{}<>]*")


def load():
    f = open(E9, "rb"); m = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
    starts = [0] + [x.start() for x in re.finditer(rb"  <page>\n", m)]
    ends = starts[1:] + [len(m)]
    titles = {}
    for i, s in enumerate(starts[1:], 1):
        j = m.find(b"<title>", s, s + 400); k = m.find(b"</title>", j)
        titles.setdefault(m[j + 7:k].decode("utf-8", "replace"), i)
    return m, np.array(starts), np.array(ends), titles
