"""Reader for the map file (titles, relations, page lengths). The map file is available on request.
  MAP env = path to enwik9.map76"""
import json, os, struct
import numpy as np
from compression import zstd
MAP = os.environ.get("MAP", "enwik9.map76")


class Map76:
    def __init__(s, path=MAP):
        f = open(path, "rb"); (n,) = struct.unpack("<I", f.read(4)); s.h = json.loads(f.read(n)); sec = {}
        for name, ln in s.h["sections"]:
            sec[name] = f.read(ln)
        s.titles = zstd.decompress(sec["titles"]).decode().split("\n")
        s.rel_raw = zstd.decompress(sec["relations"])
        s.plen = np.frombuffer(zstd.decompress(sec["page_lengths"]), "<u4").astype(np.int64)
        s.k = {}
        for i, t in enumerate(s.titles):
            s.k.setdefault(t, i)
