#!/usr/bin/env python3
"""Mod Manager, Save Manager, and XC2 Save Editor (bf2savefile.sav) for XCX & XC2 Launchers."""
import datetime
import hashlib
import json
import re
import shutil
import struct
import threading
import zipfile
from pathlib import Path

# ---- XC2 bf2savefile.sav layout (exact match to XC2SaveNETThingy 3.0 / savedit.rs) ----
XC2_SAVE_FILE = "bf2savefile.sav"
XC2_SAVE_SIZE = 0x126D90
XC2_SAVE_MAGIC = b"\x5b\xa1\x03\x00"
XC2_MONEY_OFF = 0x10
XC2_ITEM_BOX = 0xE98E8
XC2_SERIAL_MASK = (1 << 26) - 1
XC2_MAX_ITEMS = 99
XC2_MAX_MONEY = 99_999_999

XC2_COMMON_ID = 11
XC2_RARE_ID = 12
XC2_LEGENDARY_ID = 13
XC2_OVERDRIVE_ID = 408


class _Pouch:
    def __init__(self, at, slots, kind, counter):
        self.at = at
        self.slots = slots
        self.kind = kind
        self.counter = counter

    def rec(self, i):
        return self.at + i * 12

    def serial_counter(self):
        return XC2_ITEM_BOX + 0x122A0 + self.counter * 4

    def count(self, data: bytes, want: int) -> int:
        total = 0
        for i in range(self.slots):
            w = struct.unpack_from("<I", data, self.rec(i))[0]
            if w != 0 and (w & 0x1FFF) == want:
                total += (w >> 19) & 0x3FF
        return total

    def set(self, data: bytearray, want: int, n: int):
        n = max(0, min(XC2_MAX_ITEMS, int(n)))
        first = None
        for i in range(self.slots):
            o = self.rec(i)
            w = struct.unpack_from("<I", data, o)[0]
            if w != 0 and (w & 0x1FFF) == want:
                if first is None:
                    first = o
                else:
                    data[o : o + 12] = b"\x00" * 12
        if first is not None and n == 0:
            data[first : first + 12] = b"\x00" * 12
        elif first is not None:
            w = struct.unpack_from("<I", data, first)[0]
            w = (w & ~(0x3FF << 19)) | (n << 19)
            struct.pack_into("<I", data, first, w)
        elif n > 0:
            recs = [self.rec(i) for i in range(self.slots)]
            free = next((o for o in recs if struct.unpack_from("<I", data, o)[0] == 0), None)
            if free is None:
                raise RuntimeError("Item pouch is full (no free slot).")
            time_val = next((struct.unpack_from("<I", data, o + 4)[0] for o in recs if struct.unpack_from("<I", data, o)[0] != 0), 0)
            used_serials = [
                struct.unpack_from("<I", data, o + 8)[0] & XC2_SERIAL_MASK
                for o in recs
                if struct.unpack_from("<I", data, o)[0] != 0
            ]
            cur_counter = struct.unpack_from("<I", data, self.serial_counter())[0]
            max_used = (max(used_serials) + 1) if used_serials else 1
            serial = max(cur_counter, max_used) & XC2_SERIAL_MASK
            struct.pack_into("<I", data, free, want | (self.kind << 13) | (n << 19))
            struct.pack_into("<I", data, free + 4, time_val)
            struct.pack_into("<I", data, free + 8, serial)
            struct.pack_into("<I", data, self.serial_counter(), serial + 1)


_CRYSTAL_POUCH = _Pouch(XC2_ITEM_BOX + 0xC990, 200, 11, 11)
_KEY_POUCH = _Pouch(XC2_ITEM_BOX + 0x5460, 500, 6, 4)


def _safe_name(name: str) -> str:
    n = (name or "").strip()
    if not n or n.startswith(".") or "/" in n or "\\" in n or ".." in n or "," in n:
        raise ValueError("Invalid name.")
    return n


# ---- MOD MANAGER ---------------------------------------------------------------------------------------
def _read_disabled_mods(nxrt_ini: Path) -> list[str]:
    if not nxrt_ini.exists():
        return []
    in_mods = False
    for raw in nxrt_ini.read_text(encoding="utf-8", errors="ignore").splitlines():
        s = raw.strip()
        if s.startswith("[") and s.endswith("]"):
            in_mods = s[1:-1].strip().lower() == "mods"
        elif in_mods and "=" in s and not s.startswith("#") and not s.startswith(";"):
            k, v = s.split("=", 1)
            if k.strip().lower() == "disabled":
                return [x.strip() for x in v.split(",") if x.strip()]
    return []


def _has_mod_subdir(mod_dir: Path, sub: str) -> bool:
    if (mod_dir / sub).is_dir():
        return True
    for base in (mod_dir / "atmosphere" / "contents", mod_dir / "contents", mod_dir):
        if base.is_dir():
            try:
                for child in base.iterdir():
                    if child.is_dir() and (child / sub).is_dir():
                        return True
            except Exception:
                pass
    return False


# Model code -> character. Codes not listed show as the raw code; the user can rename them in the launcher.
_CHARS = {"bl0001": "Pyra", "bl0002": "Mythra", "pc0002": "Nia", "pc7006": "Mythra", "bl1401": "Pyra", "bl1402": "Mythra"}
_MODEL_RE = re.compile(r"(?:^|/)model/[a-z]+/([a-z]{2}\d{6})\.")
_IMG_TYPES = {"png": "image/png", "jpg": "image/jpeg", "webp": "image/webp"}
_IMG_MAX = 20 * 1024 * 1024
_LOCK = threading.RLock()


# Kept outside run/mods so the game never takes these for mods.
def _meta_dir(port_root: Path) -> Path:
    return port_root / "run" / "mods_meta"


def _read_meta(port_root: Path) -> dict:
    try:
        d = json.loads((_meta_dir(port_root) / "meta.json").read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _write_meta(port_root: Path, meta: dict):
    d = _meta_dir(port_root)
    d.mkdir(parents=True, exist_ok=True)
    tmp = d / "meta.json.tmp"
    tmp.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(d / "meta.json")


CARD_SIZES = (110, 146, 190, 240, 320)


def get_card_size(port_root: Path) -> int:
    try:
        n = int((_meta_dir(port_root) / "card_size.txt").read_text())
    except (OSError, ValueError):
        n = 146
    return n if n in CARD_SIZES else 146


def set_card_size(port_root: Path, size) -> dict:
    size = int(size)
    if size not in CARD_SIZES:
        raise ValueError("Invalid size.")
    d = _meta_dir(port_root)
    d.mkdir(parents=True, exist_ok=True)
    (d / "card_size.txt").write_text(str(size))
    return {"ok": True}


def mod_image(port_root: Path, name: str):
    stem = hashlib.sha1(name.encode("utf-8")).hexdigest()
    for ext, ctype in _IMG_TYPES.items():
        f = _meta_dir(port_root) / f"{stem}.{ext}"
        if f.is_file():
            return f, ctype
    return None, None


def _scan_mod(entry: Path) -> dict:
    paths, files, size = set(), 0, 0
    for f in entry.rglob("*"):
        rel = f.relative_to(entry)
        if ".ard" in rel.parts or not f.is_file():
            continue
        files += 1
        size += f.stat().st_size
        parts = [x.lower() for x in rel.parts]
        for root in ("romfs", "exefs"):
            if root in parts:
                sub = parts[parts.index(root):]
                # bf2.arh is in every mod: the game merges them, so it is not a clash.
                if sub[-1] not in ("bf2.arh", "bf2.ard", "romfs_metadata.bin"):
                    paths.add("/".join(sub))
                break
    models = sorted({m.group(1) for x in paths for m in [_MODEL_RE.search(x)] if m})
    torna = any(m.startswith("pc7") for m in models) or any("/dlc3_" in x or "/bf11" in x for x in paths)
    base = any(not m.startswith("pc7") for m in models)
    chars, skins = [], []
    for m in models:
        c = _CHARS.get(m[:6], m[:6])
        v = "New Style" if m.startswith("bl14") else ("base" if m.endswith("01") else m[-2:])
        if c not in chars:
            chars.append(c)
        if v not in skins:
            skins.append(v)
    return {
        "files": files, "size": size, "paths": paths, "models": models,
        "edition": ("both" if base and torna else "torna" if torna else "base" if base else "other"),
        "character": " + ".join(chars), "skin": " + ".join(skins),
    }


def _mod_entries(port_root: Path) -> list:
    mods_dir = port_root / "run" / "mods"
    mods_dir.mkdir(parents=True, exist_ok=True)
    meta = _read_meta(port_root)
    out = []
    for entry in sorted(mods_dir.iterdir(), key=lambda p: p.name.lower()):
        if not entry.is_dir() or entry.name.startswith("."):
            continue
        info = _scan_mod(entry)
        own = meta.get(entry.name) or {}
        for k in ("edition", "character", "skin"):
            if own.get(k):
                info[k] = own[k]
        info["name"], info["dir"] = entry.name, entry
        info["keys"] = set(info["paths"]) | {"model:" + m for m in info["models"]}
        # Labels typed by the user can only add clashes, never hide a real one.
        if own.get("character") and own.get("skin"):
            info["label"] = (info["edition"], info["character"].lower(), info["skin"].lower())
        elif len(info["models"]) == 1:
            info["label"] = (info["edition"], info["character"].lower(), info["skin"].lower())
        else:
            info["label"] = None
        out.append(info)
    return out


def _clash(a: dict, b: dict) -> bool:
    return bool(a["keys"] & b["keys"]) or (a["label"] is not None and a["label"] == b["label"])


def _save_disabled(port_root: Path, disabled, update_ini_fn):
    update_ini_fn(port_root / "run" / "nxrt.ini", {"fs": {"mods": "mods"}, "mods": {"disabled": ",".join(disabled)}})


def resolve_mods(port_root: Path, update_ini_fn, keep: str = "") -> list:
    """Turn off mods that clash with another active one. `keep` wins; otherwise the first by name."""
    with _LOCK:
        disabled = _read_disabled_mods(port_root / "run" / "nxrt.ini")
        active = [m for m in _mod_entries(port_root) if m["name"] not in disabled]
        active.sort(key=lambda m: m["name"] != keep)
        kept, off = [], []
        for m in active:
            if any(_clash(m, k) for k in kept):
                off.append(m["name"])
            else:
                kept.append(m)
        if off:
            _save_disabled(port_root, disabled + off, update_ini_fn)
        return off


def list_mods(port_root: Path, update_ini_fn=None) -> dict:
    with _LOCK:
        off = resolve_mods(port_root, update_ini_fn) if update_ini_fn else []
        disabled = set(_read_disabled_mods(port_root / "run" / "nxrt.ini"))
        items = []
        for m in _mod_entries(port_root):
            img, _ = mod_image(port_root, m["name"])
            items.append({
                "name": m["name"],
                "enabled": m["name"] not in disabled,
                "files": m["files"],
                "size_mb": round(m["size"] / (1024 * 1024), 2),
                "edition": m["edition"], "character": m["character"], "skin": m["skin"],
                "models": m["models"],
                "image": img.stat().st_mtime_ns if img else 0,
            })
        return {"ok": True, "mods_dir": str(port_root / "run" / "mods"), "mods": items, "turned_off": off,
                "card_size": get_card_size(port_root), "card_sizes": CARD_SIZES}


def _known_mod(port_root: Path, name: str) -> str:
    name = _safe_name(name)
    if not (port_root / "run" / "mods" / name).is_dir():
        raise ValueError("Mod not found.")
    return name


def toggle_mod(port_root: Path, name: str, enabled: bool, update_ini_fn) -> dict:
    with _LOCK:
        name = _known_mod(port_root, name)
        disabled = [x for x in _read_disabled_mods(port_root / "run" / "nxrt.ini") if x != name]
        off = []
        if enabled:
            mods = _mod_entries(port_root)
            me = next(m for m in mods if m["name"] == name)
            off = [m["name"] for m in mods if m["name"] != name and m["name"] not in disabled and _clash(me, m)]
            disabled += off
        else:
            disabled.append(name)
        _save_disabled(port_root, disabled, update_ini_fn)
        res = list_mods(port_root)
        res["turned_off"] = off
        return res


def set_mod_info(port_root: Path, name: str, info: dict, update_ini_fn) -> dict:
    with _LOCK:
        name = _known_mod(port_root, name)
        meta = _read_meta(port_root)
        own = {k: str(info.get(k) or "").strip()[:40] for k in ("edition", "character", "skin")}
        if own["edition"] not in ("base", "torna", "both", "other"):
            own["edition"] = ""
        # Only keep what differs from what the files say.
        auto = _scan_mod(port_root / "run" / "mods" / name)
        own = {k: v for k, v in own.items() if v and v != auto[k]}
        meta.pop(name, None)
        if own:
            meta[name] = own
        _write_meta(port_root, meta)
        off = resolve_mods(port_root, update_ini_fn, keep=name)
        res = list_mods(port_root)
        res["turned_off"] = off
        return res


def _drop_image(port_root: Path, name: str):
    while True:
        f, _ = mod_image(port_root, name)
        if not f:
            return
        f.unlink()


def set_mod_image(port_root: Path, name: str, src_path: str) -> dict:
    """Empty src_path removes the image."""
    with _LOCK:
        name = _known_mod(port_root, name)
        if not src_path:
            _drop_image(port_root, name)
            return list_mods(port_root)
        src = Path(src_path).expanduser()
        if not src.is_file() or src.stat().st_size > _IMG_MAX:
            return {"ok": False, "error": "Image not found or larger than 20 MB."}
        raw = src.read_bytes()
        if raw.startswith(b"\x89PNG\r\n\x1a\n"):
            ext = "png"
        elif raw.startswith(b"\xff\xd8\xff"):
            ext = "jpg"
        elif raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
            ext = "webp"
        else:
            return {"ok": False, "error": "Use a PNG, JPG or WEBP image."}
        _drop_image(port_root, name)
        d = _meta_dir(port_root)
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{hashlib.sha1(name.encode('utf-8')).hexdigest()}.{ext}").write_bytes(raw)
        return list_mods(port_root)


def import_mod(port_root: Path, src_path: str, update_ini_fn) -> dict:
    src = Path(src_path).expanduser().resolve()
    if not src.exists():
        return {"ok": False, "error": "Selected mod file or folder does not exist."}
    mods_dir = port_root / "run" / "mods"
    mods_dir.mkdir(parents=True, exist_ok=True)
    if src.is_file() and src.suffix.lower() == ".zip":
        mod_name = re.sub(r"[^A-Za-z0-9._ -]+", "_", src.stem).strip() or "mod"
        dst = mods_dir / mod_name
        if dst.exists():
            shutil.rmtree(dst)
        tmp = mods_dir / f".tmp_{mod_name}"
        if tmp.exists():
            shutil.rmtree(tmp)
        tmp.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(src, "r") as zf:
            zf.extractall(tmp)
        # Flatten if zip contains a single wrapper directory
        entries = [e for e in tmp.iterdir() if e.name != "__MACOSX"]
        if len(entries) == 1 and entries[0].is_dir():
            shutil.move(str(entries[0]), str(dst))
            shutil.rmtree(tmp, ignore_errors=True)
        else:
            shutil.move(str(tmp), str(dst))
    elif src.is_dir():
        mod_name = re.sub(r"[^A-Za-z0-9._ -]+", "_", src.name).strip() or "mod"
        dst = mods_dir / mod_name
        if dst.resolve() != src.resolve():
            if dst.exists():
                shutil.rmtree(dst)
            shutil.copytree(src, dst)
    else:
        return {"ok": False, "error": "Please select a .zip archive or a mod folder."}

    # New mods start off, so importing never overrides the active one.
    disabled = [x for x in _read_disabled_mods(port_root / "run" / "nxrt.ini") if x != mod_name]
    _save_disabled(port_root, disabled + [mod_name], update_ini_fn)
    res = list_mods(port_root)
    res["imported"] = mod_name
    return res


def delete_mod(port_root: Path, name: str, update_ini_fn) -> dict:
    with _LOCK:
        name = _known_mod(port_root, name)
        shutil.rmtree(port_root / "run" / "mods" / name)
        _drop_image(port_root, name)
        meta = _read_meta(port_root)
        if meta.pop(name, None) is not None:
            _write_meta(port_root, meta)
        disabled = [x for x in _read_disabled_mods(port_root / "run" / "nxrt.ini") if x != name]
        _save_disabled(port_root, disabled, update_ini_fn)
        return list_mods(port_root)


# ---- SAVE MANAGER --------------------------------------------------------------------------------------
def _find_account_save_dir(port_root: Path) -> Path | None:
    acc = port_root / "run" / "save" / "account"
    if not acc.is_dir():
        return None
    dirs = [d for d in sorted(acc.iterdir()) if d.is_dir() and ".work." not in d.name]
    return dirs[0] if dirs else None


def _find_xc2_save_file(port_root: Path) -> Path | None:
    acc_dir = _find_account_save_dir(port_root)
    if acc_dir and (acc_dir / XC2_SAVE_FILE).is_file():
        return acc_dir / XC2_SAVE_FILE
    save_root = port_root / "run" / "save"
    if save_root.is_dir():
        for f in save_root.rglob(XC2_SAVE_FILE):
            if ".work." not in str(f):
                return f
    return None


def xc2_read_save(port_root: Path) -> dict:
    sav = _find_xc2_save_file(port_root)
    if not sav:
        return {"ok": False, "found": False, "error": "bf2savefile.sav not found yet (save in-game first)."}
    raw = sav.read_bytes()
    if len(raw) != XC2_SAVE_SIZE or raw[:4] != XC2_SAVE_MAGIC:
        return {"ok": False, "found": True, "path": str(sav), "error": f"Unexpected save size/header ({len(raw)} bytes)."}
    return {
        "ok": True,
        "found": True,
        "path": str(sav),
        "values": {
            "money": struct.unpack_from("<I", raw, XC2_MONEY_OFF)[0],
            "common": _CRYSTAL_POUCH.count(raw, XC2_COMMON_ID),
            "rare": _CRYSTAL_POUCH.count(raw, XC2_RARE_ID),
            "legendary": _CRYSTAL_POUCH.count(raw, XC2_LEGENDARY_ID),
            "overdrive": _KEY_POUCH.count(raw, XC2_OVERDRIVE_ID),
        },
    }


def xc2_write_save(port_root: Path, values: dict) -> dict:
    sav = _find_xc2_save_file(port_root)
    if not sav:
        return {"ok": False, "error": "bf2savefile.sav not found."}
    raw = bytearray(sav.read_bytes())
    if len(raw) != XC2_SAVE_SIZE or raw[:4] != XC2_SAVE_MAGIC:
        return {"ok": False, "error": "Invalid bf2savefile.sav format."}
    # Auto-backup before modifying
    bak = sav.with_suffix(".sav.bak")
    shutil.copy2(sav, bak)
    money = max(0, min(XC2_MAX_MONEY, int(values.get("money", 0))))
    struct.pack_into("<I", raw, XC2_MONEY_OFF, money)
    _CRYSTAL_POUCH.set(raw, XC2_COMMON_ID, int(values.get("common", 0)))
    _CRYSTAL_POUCH.set(raw, XC2_RARE_ID, int(values.get("rare", 0)))
    _CRYSTAL_POUCH.set(raw, XC2_LEGENDARY_ID, int(values.get("legendary", 0)))
    _KEY_POUCH.set(raw, XC2_OVERDRIVE_ID, int(values.get("overdrive", 0)))
    sav.write_bytes(raw)
    res = xc2_read_save(port_root)
    res["backup"] = str(bak)
    return res


def list_saves(port_root: Path, is_xc2: bool = False) -> dict:
    save_dir = port_root / "run" / "save"
    backups_dir = port_root / "run" / "save_backups"
    save_dir.mkdir(parents=True, exist_ok=True)
    backups_dir.mkdir(parents=True, exist_ok=True)

    acc_dir = _find_account_save_dir(port_root)
    active_files = []
    total_bytes = 0
    latest_mtime = 0.0
    if acc_dir and acc_dir.is_dir():
        for f in sorted(acc_dir.rglob("*")):
            if f.is_file() and not f.name.endswith(".bak"):
                st = f.stat()
                total_bytes += st.st_size
                latest_mtime = max(latest_mtime, st.st_mtime)
                active_files.append({
                    "name": str(f.relative_to(acc_dir)),
                    "size_kb": round(st.st_size / 1024, 1),
                })

    backups = []
    for z in sorted(backups_dir.glob("*.zip"), key=lambda p: p.stat().st_mtime, reverse=True):
        st = z.stat()
        backups.append({
            "name": z.name,
            "size_kb": round(st.st_size / 1024, 1),
            "date": datetime.datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M"),
        })

    out = {
        "ok": True,
        "save_dir": str(save_dir),
        "account_dir": str(acc_dir) if acc_dir else "",
        "active_files": active_files,
        "active_size_kb": round(total_bytes / 1024, 1),
        "last_modified": datetime.datetime.fromtimestamp(latest_mtime).strftime("%Y-%m-%d %H:%M") if latest_mtime else "",
        "backups": backups,
        "xc2_editor_supported": is_xc2,
    }
    if is_xc2:
        out["xc2_save"] = xc2_read_save(port_root)
    return out


def create_save_backup(port_root: Path, label: str = "") -> dict:
    save_dir = port_root / "run" / "save"
    acc = save_dir / "account"
    if not acc.is_dir():
        return {"ok": False, "error": "No save data found yet in run/save/account/."}
    backups_dir = port_root / "run" / "save_backups"
    backups_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    clean_lbl = re.sub(r"[^A-Za-z0-9_-]+", "_", (label or "").strip())[:24]
    fname = f"save-{stamp}-{clean_lbl}.zip" if clean_lbl else f"save-{stamp}.zip"
    dst = backups_dir / fname
    with zipfile.ZipFile(dst, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for f in acc.rglob("*"):
            if f.is_file() and ".work." not in str(f):
                zf.write(f, f.relative_to(save_dir))
    return {"ok": True, "name": fname, "path": str(dst)}


def restore_save_backup(port_root: Path, backup_name: str) -> dict:
    backup_name = _safe_name(backup_name)
    src = port_root / "run" / "save_backups" / backup_name
    if not src.is_file():
        return {"ok": False, "error": "Backup file not found."}
    # Auto safety backup before restoring
    if (port_root / "run" / "save" / "account").is_dir():
        create_save_backup(port_root, "pre_restore")
    save_dir = port_root / "run" / "save"
    save_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(src, "r") as zf:
        zf.extractall(save_dir)
    return {"ok": True, "restored": backup_name}


def delete_save_backup(port_root: Path, backup_name: str) -> dict:
    backup_name = _safe_name(backup_name)
    target = port_root / "run" / "save_backups" / backup_name
    if target.is_file():
        target.unlink()
    return {"ok": True}


def import_save(port_root: Path, src_path: str) -> dict:
    src = Path(src_path).expanduser().resolve()
    if not src.exists():
        return {"ok": False, "error": "Selected save file or folder does not exist."}
    save_dir = port_root / "run" / "save"
    save_dir.mkdir(parents=True, exist_ok=True)
    if (save_dir / "account").is_dir():
        create_save_backup(port_root, "pre_import")
    if src.is_file() and src.suffix.lower() == ".zip":
        with zipfile.ZipFile(src, "r") as zf:
            names = zf.namelist()
            has_account = any(n.startswith("account/") for n in names)
            if has_account:
                zf.extractall(save_dir)
            else:
                acc_dir = _find_account_save_dir(port_root) or (save_dir / "account")
                acc_dir.mkdir(parents=True, exist_ok=True)
                zf.extractall(acc_dir)
        return {"ok": True, "imported": src.name}
    if src.is_file():
        acc_dir = _find_account_save_dir(port_root)
        if not acc_dir:
            return {"ok": False, "error": "Launch the game once first so the save account folder is created."}
        dst = acc_dir / src.name
        if dst.exists():
            shutil.copy2(dst, dst.with_name(dst.name + ".bak"))
        shutil.copy2(src, dst)
        return {"ok": True, "imported": src.name}
    if src.is_dir():
        acc_dir = _find_account_save_dir(port_root)
        if not acc_dir:
            return {"ok": False, "error": "Launch the game once first so the save account folder is created."}
        for f in src.rglob("*"):
            if f.is_file():
                rel = f.relative_to(src)
                dst = acc_dir / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(f, dst)
        return {"ok": True, "imported": src.name}
    return {"ok": False, "error": "Unsupported save source."}
