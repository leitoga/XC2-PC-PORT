#!/usr/bin/env python3
"""Lista o extrae un .nup (formato documentado en Longshot nx2/nup.py).

    nup-extraer.py <archivo.nup>                         lista títulos y estadísticas
    nup-extraer.py <archivo.nup> --out <dir> [--only exefs|romfs] [--title N]

Los archivos guardados comprimidos (códec 1, o un frame zstd cuyo tamaño declarado es el del archivo y que no es un
.zs propio del juego) se descomprimen con el comando `zstd`.
"""
import argparse
import os
import struct
import subprocess
import sys

ZSTD = b"\x28\xb5\x2f\xfd"


def frame_content_size(head):
    if head[:4] != ZSTD or len(head) < 18:
        return None
    fhd = head[4]
    single = (fhd >> 5) & 1
    at = 5 + (0 if single else 1) + (0, 1, 2, 4)[fhd & 3]
    n = (1 if single else 0, 2, 4, 8)[fhd >> 6]
    if not n:
        return None
    size = int.from_bytes(head[at:at + n], "little")
    return size + 256 if n == 2 else size


class Nup:
    def __init__(self, path):
        self.f = open(path, "rb")
        h = self.f.read(0x80)
        if h[:4] != b"NUP\x01":
            sys.exit("no es un NUP")
        t = self.f.read(0x30)
        if t[:4] != b"TOC\x01":
            sys.exit("sin TOC")
        nt, nd, nf, soff, ssz = struct.unpack_from("<IQQQQ", t, 4)
        self.nd = nd
        dirs_at = 0xb0 + 0x40 * nt
        files_at = dirs_at + 24 * nd
        kids_at = files_at + 80 * nf
        strings_at = 0x80 + soff
        self.f.seek(0)
        meta = self.f.read(strings_at + ssz)
        self.strings = meta[strings_at:strings_at + ssz]
        self.titles = [dict(zip(("id", "root", "exefs", "romfs", "version"), struct.unpack_from("<QIIII", meta, 0xb0 + 0x40 * i)))
                       for i in range(nt)]
        self.dirs = [struct.unpack_from("<4I", meta, dirs_at + 24 * i) for i in range(nd)]
        self.files = []
        for i in range(nf):
            at = files_at + 80 * i
            no, nl, size, off, stored = struct.unpack_from("<IIQQQ", meta, at)
            self.files.append((no, nl, size, off, stored, meta[at + 64]))
        self.kids = struct.unpack_from("<%dI" % ((strings_at - kids_at) // 4), meta, kids_at)

    def name(self, o, n):
        return self.strings[o:o + n].decode("utf-8")

    def walk(self, d, prefix=""):
        no, nl, first, count = self.dirs[d]
        for c in self.kids[first:first + count]:
            if c < self.nd:
                yield from self.walk(c, prefix + self.name(*self.dirs[c][:2]) + "/")
            else:
                r = self.files[c - self.nd]
                yield prefix + self.name(r[0], r[1]), r

    def packed(self, r, rel):
        if r[5] == 1:
            return True
        self.f.seek(r[3])
        head = self.f.read(18)
        size = frame_content_size(head)
        if size is None or size != r[2]:
            return False
        if rel.endswith(".zs"):
            # un .zs del juego que "entra justo": empaquetado solo si adentro hay zstd otra vez
            out = subprocess.run(["zstd", "-dc"], input=self.read_raw(r[3], min(r[4] or r[2], 1 << 16)),
                                 capture_output=True).stdout
            return out[:4] == ZSTD
        return True

    def read_raw(self, off, n):
        self.f.seek(off)
        return self.f.read(n)

    def copy(self, r, rel, dst):
        tmp = dst + ".part"
        if self.packed(r, rel):
            stored = r[4] if r[5] == 1 and r[4] else r[2] + (1 << 16)
            with open(tmp, "wb") as g:
                p = subprocess.Popen(["zstd", "-dc", "--no-check"], stdin=subprocess.PIPE, stdout=g, stderr=subprocess.DEVNULL)
                self.f.seek(r[3])
                left = stored
                try:
                    while left:
                        b = self.f.read(min(left, 8 << 20))
                        if not b:
                            break
                        p.stdin.write(b)
                        left -= len(b)
                except BrokenPipeError:
                    pass
                p.stdin.close()
                p.wait()
            # zstd puede haber seguido con bytes del archivo siguiente: recortar al tamaño declarado
            if os.path.getsize(tmp) < r[2]:
                sys.exit("%s: salió más chico de lo esperado" % rel)
            os.truncate(tmp, r[2])
        else:
            with open(tmp, "wb") as g:
                self.f.seek(r[3])
                left = r[2]
                while left:
                    b = self.f.read(min(left, 8 << 20))
                    if not b:
                        sys.exit("el .nup termina antes de tiempo")
                    g.write(b)
                    left -= len(b)
        os.replace(tmp, dst)


def _extract_part(n, t, part, out_base):
    if t[part] == 0xffffffff:
        return
    files = list(n.walk(t[part]))
    total = sum(r[2] for _, r in files)
    codec1 = sum(1 for _, r in files if r[5] == 1)
    print("%s: %d archivos, %.1f GB, %d con códec 1" % (part, len(files), total / 1e9, codec1), flush=True)
    if not out_base:
        if part == "exefs":
            for rel, r in files:
                print("   %-12s %10d bytes  códec %d" % (rel, r[2], r[5]))
        return
    done = 0
    for rel, r in files:
        dst = os.path.join(out_base, part, rel)
        if os.path.exists(dst) and os.path.getsize(dst) == r[2]:
            done += r[2]
            continue
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        n.copy(r, rel, dst)
        done += r[2]
        print("  %s %.1f/%.1f GB  %s" % (part, done / 1e9, total / 1e9, rel), flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("nup")
    ap.add_argument("--out")
    ap.add_argument("--only", choices=("exefs", "romfs"))
    ap.add_argument("--title", type=int)
    a = ap.parse_args()
    n = Nup(a.nup)
    for i, t in enumerate(n.titles):
        print("título %d: id %016X versión %d" % (i, t["id"], t["version"]), flush=True)

    if a.title is not None:
        t = n.titles[a.title]
        for part in ("exefs", "romfs"):
            if not a.only or a.only == part:
                _extract_part(n, t, part, a.out)
        return

    # Titles with exefs = Base + Update (Switch 1/2 main program); titles without exefs = DLC / Upgrade Pack
    prog_titles = [t for t in n.titles if t["exefs"] != 0xffffffff]
    dlc_titles = [t for t in n.titles if t["exefs"] == 0xffffffff and t["romfs"] != 0xffffffff]
    if not prog_titles:
        prog_titles = list(n.titles)
        dlc_titles = []

    # Extract exefs from the highest-version / richest exefs title (Switch 2 Edition has 8 modules incl. subsdk1..3)
    if not a.only or a.only == "exefs":
        best_exefs = max(
            prog_titles,
            key=lambda t: (t["version"], len(list(n.walk(t["exefs"]))), t["id"]),
        )
        print("Extrayendo exefs desde título %016X..." % best_exefs["id"], flush=True)
        _extract_part(n, best_exefs, "exefs", a.out)

    # Extract romfs in ascending (version, id) order: Base first, then Update overlaid on top
    if not a.only or a.only == "romfs":
        for t in sorted(prog_titles, key=lambda t: (t["version"], t["id"])):
            if t["romfs"] != 0xffffffff:
                _extract_part(n, t, "romfs", a.out)
        # Extract DLC / Switch 2 Upgrade Packs into <out>/dlc/<title_id_lower>/romfs
        for t in dlc_titles:
            dlc_id = "%016x" % t["id"]
            print("Extrayendo DLC/Upgrade %s..." % dlc_id, flush=True)
            dlc_out = os.path.join(a.out, "dlc", dlc_id) if a.out else None
            _extract_part(n, t, "romfs", dlc_out)


if __name__ == "__main__":
    main()
