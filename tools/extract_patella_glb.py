#!/usr/bin/env python3
"""Split the left patella out of models/skeleton.glb.

The BodyParts3D 4.3 mesh is already in the full skeleton. This script copies
that one mesh, moves its bounding-box center to the origin, and writes
models/patella-left.glb for the lesson viewer. Positions are only translated.
Normals, indices, and the ivory material are copied. Nothing is smoothed,
decimated, or remodelled.

It also fills the lesson URL on the left and right patella nodes inside
models/skeleton.glb and models/skeleton-sources.json, so tapping either
patella on skeleton.html opens lessons/35-patella.html. Other bones are left
alone. Clavicle and scapula keep the lesson links already on main.
"""

from __future__ import annotations

import json
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKELETON = ROOT / "models" / "skeleton.glb"
SOURCES = ROOT / "models" / "skeleton-sources.json"
OUT = ROOT / "models" / "patella-left.glb"
LESSON = "lessons/35-patella.html"
SOURCE_NODE = "left-patella"
ALSO = ("right-patella",)

# These must stay exactly as they are on main.
UNCHANGED = {
    "left-clavicle": "lessons/01-clavicle.html",
    "right-clavicle": "lessons/01-clavicle.html",
    "left-scapula": "lessons/02-scapula.html",
    "right-scapula": "lessons/02-scapula.html",
    "left-femur": "",
    "right-femur": "",
    "left-hip-bone": "",
    "right-hip-bone": "",
    "left-tibia": "",
    "right-tibia": "",
    "sacrum": "",
}


def read_glb(path: Path) -> tuple[dict, bytes]:
    data = path.read_bytes()
    if data[:4] != b"glTF":
        raise SystemExit(f"{path} is not a GLB")
    json_len, json_type = struct.unpack_from("<I4s", data, 12)
    if json_type != b"JSON":
        raise SystemExit(f"{path} JSON chunk missing")
    doc = json.loads(data[20 : 20 + json_len])
    bin_off = 20 + json_len
    bin_len, bin_type = struct.unpack_from("<I4s", data, bin_off)
    if bin_type != b"BIN\x00":
        raise SystemExit(f"{path} BIN chunk missing")
    blob = data[bin_off + 8 : bin_off + 8 + bin_len]
    return doc, blob


def view_bytes(doc: dict, blob: bytes, accessor_index: int) -> tuple[bytes, dict]:
    acc = doc["accessors"][accessor_index]
    view = doc["bufferViews"][acc["bufferView"]]
    start = view.get("byteOffset", 0)
    return blob[start : start + view["byteLength"]], acc


def center_positions(raw: bytes) -> tuple[bytes, list[float], list[float]]:
    count = len(raw) // 12
    vals = list(struct.unpack("<" + "f" * (count * 3), raw))
    xs, ys, zs = vals[0::3], vals[1::3], vals[2::3]
    center = (
        (min(xs) + max(xs)) / 2.0,
        (min(ys) + max(ys)) / 2.0,
        (min(zs) + max(zs)) / 2.0,
    )
    moved = []
    for i in range(count):
        moved.extend((xs[i] - center[0], ys[i] - center[1], zs[i] - center[2]))
    out_min = [min(moved[0::3]), min(moved[1::3]), min(moved[2::3])]
    out_max = [max(moved[0::3]), max(moved[1::3]), max(moved[2::3])]
    return struct.pack("<" + "f" * len(moved), *moved), out_min, out_max


def pad(data: bytes, fill: bytes) -> bytes:
    extra = (-len(data)) % 4
    return data + fill * extra


def write_glb(path: Path, doc: dict, blob: bytes) -> None:
    json_bytes = pad(
        json.dumps(doc, ensure_ascii=False, separators=(",", ":")).encode("utf-8"),
        b" ",
    )
    bin_bytes = pad(blob, b"\x00")
    total = 12 + 8 + len(json_bytes) + 8 + len(bin_bytes)
    out = bytearray()
    out += b"glTF"
    out += struct.pack("<II", 2, total)
    out += struct.pack("<I4s", len(json_bytes), b"JSON")
    out += json_bytes
    out += struct.pack("<I4s", len(bin_bytes), b"BIN\x00")
    out += bin_bytes
    path.write_bytes(out)


def extract_left(doc: dict, blob: bytes) -> None:
    node = next(item for item in doc["nodes"] if item["name"] == SOURCE_NODE)
    mesh = doc["meshes"][node["mesh"]]
    prim = mesh["primitives"][0]
    positions, pos_min, pos_max = center_positions(
        view_bytes(doc, blob, prim["attributes"]["POSITION"])[0]
    )
    normals, nrm_acc = view_bytes(doc, blob, prim["attributes"]["NORMAL"])
    indices, idx_acc = view_bytes(doc, blob, prim["indices"])
    if idx_acc["componentType"] != 5123:
        raise SystemExit(f"{SOURCE_NODE} indices are not uint16")
    pos_count = len(positions) // 12
    nrm_count = len(normals) // 12
    idx_count = len(indices) // 2
    if nrm_count != pos_count or nrm_acc["count"] != pos_count:
        raise SystemExit(f"{SOURCE_NODE} normal count does not match positions")
    if idx_acc["count"] != idx_count:
        raise SystemExit(f"{SOURCE_NODE} index count mismatch")
    if prim.get("material") != 0 or len(doc["materials"]) != 1:
        raise SystemExit("skeleton material layout is not the single ivory material")
    extras = dict(node.get("extras") or {})
    if extras.get("fma") != "FMA24487" or extras.get("fj") != "FJ6386":
        raise SystemExit(f"left patella identity changed: {extras}")
    blob_out = positions + normals + indices
    nrm_off = len(positions)
    idx_off = nrm_off + len(normals)
    extras["lesson"] = LESSON
    single = {
        "asset": {
            "version": "2.0",
            "generator": "anatomy-daily tools/extract_patella_glb.py",
            "copyright": doc["asset"].get("copyright", ""),
        },
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"name": SOURCE_NODE, "mesh": 0, "extras": extras}],
        "meshes": [
            {
                "name": SOURCE_NODE,
                "primitives": [
                    {
                        "attributes": {"POSITION": 0, "NORMAL": 1},
                        "indices": 2,
                        "material": 0,
                    }
                ],
            }
        ],
        "materials": doc["materials"],
        "accessors": [
            {
                "bufferView": 0,
                "componentType": 5126,
                "count": pos_count,
                "type": "VEC3",
                "min": pos_min,
                "max": pos_max,
            },
            {
                "bufferView": 1,
                "componentType": 5126,
                "count": nrm_count,
                "type": "VEC3",
            },
            {
                "bufferView": 2,
                "componentType": 5123,
                "count": idx_count,
                "type": "SCALAR",
            },
        ],
        "bufferViews": [
            {"buffer": 0, "byteOffset": 0, "byteLength": len(positions), "target": 34962},
            {"buffer": 0, "byteOffset": nrm_off, "byteLength": len(normals), "target": 34962},
            {"buffer": 0, "byteOffset": idx_off, "byteLength": len(indices), "target": 34963},
        ],
        "buffers": [{"byteLength": len(blob_out)}],
    }
    write_glb(OUT, single, blob_out)
    print(
        f"{SOURCE_NODE}: verts {pos_count} indices {idx_count} "
        f"fma {extras.get('fma')} fj {extras.get('fj')} "
        f"-> {OUT.relative_to(ROOT)} {OUT.stat().st_size} bytes"
    )


def set_lesson_in_json(raw: bytearray, name: str) -> None:
    key = f'"name":"{name}"'.encode()
    start = raw.find(key)
    if start < 0:
        raise SystemExit(f"skeleton node {name} not found")
    nxt = raw.find(b'"name":', start + len(key))
    window = raw[start:nxt if nxt > 0 else None]
    filled = f'"lesson":"{LESSON}"'.encode()
    empty = b'"lesson":""'
    if window.count(filled) == 1 and window.count(empty) == 0:
        return
    if window.count(empty) != 1:
        raise SystemExit(f"{name} lesson field is not empty and not already this lesson")
    raw[start : nxt if nxt > 0 else len(raw)] = window.replace(empty, filled, 1)


def patch_skeleton() -> None:
    data = bytearray(SKELETON.read_bytes())
    json_len, json_type = struct.unpack_from("<I4s", data, 12)
    if json_type != b"JSON":
        raise SystemExit("skeleton JSON chunk missing")
    bin_at = 20 + json_len
    bin_len, bin_type = struct.unpack_from("<I4s", data, bin_at)
    if bin_type != b"BIN\x00":
        raise SystemExit("skeleton BIN chunk missing")
    binary = bytes(data[bin_at : bin_at + 8 + bin_len])
    raw = bytearray(bytes(data[20 : 20 + json_len]).rstrip(b" "))
    for name in (SOURCE_NODE, *ALSO):
        set_lesson_in_json(raw, name)
    doc = json.loads(raw)
    lessons = {node["name"]: (node.get("extras") or {}).get("lesson", "") for node in doc["nodes"]}
    right = next(node for node in doc["nodes"] if node["name"] == "right-patella")
    right_extras = right.get("extras") or {}
    if right_extras.get("fma") != "FMA24486" or right_extras.get("fj") != "FJ6473":
        raise SystemExit(f"right patella identity changed: {right_extras}")
    for name, expected in UNCHANGED.items():
        if lessons.get(name) != expected:
            raise SystemExit(f"{name} lesson changed: {lessons.get(name)!r}")
    for name in (SOURCE_NODE, *ALSO):
        if lessons.get(name) != LESSON:
            raise SystemExit(f"{name} lesson was not set")
    others = [
        name
        for name, lesson in lessons.items()
        if lesson and name not in UNCHANGED and name not in {SOURCE_NODE, *ALSO}
    ]
    if others:
        raise SystemExit(f"unexpected lesson links: {others}")
    padded = pad(bytes(raw), b" ")
    total = 12 + 8 + len(padded) + len(binary)
    out = bytearray()
    out += b"glTF"
    out += struct.pack("<II", 2, total)
    out += struct.pack("<I4s", len(padded), b"JSON")
    out += padded
    out += binary
    if out[20 + len(padded) :] != binary:
        raise SystemExit("binary chunk was not copied intact")
    SKELETON.write_bytes(out)
    print(f"skeleton.glb lesson links updated, {len(out)} bytes")


def patch_sources() -> None:
    text = SOURCES.read_text(encoding="utf-8")
    for bone_id in (SOURCE_NODE, *ALSO):
        marker = f'"id": "{bone_id}"'
        start = text.find(marker)
        if start < 0:
            raise SystemExit(f"sources id {bone_id} not found")
        nxt = text.find('"id":', start + len(marker))
        window = text[start : nxt if nxt > 0 else None]
        filled = f'"lesson": "{LESSON}"'
        empty = '"lesson": ""'
        if filled in window and empty not in window:
            continue
        if window.count(empty) != 1:
            raise SystemExit(f"{bone_id} lesson count {window.count(empty)}")
        window = window.replace(empty, filled, 1)
        text = text[:start] + window + text[nxt if nxt > 0 else len(text) :]
    SOURCES.write_text(text, encoding="utf-8")
    data = json.loads(SOURCES.read_text(encoding="utf-8"))
    by_id = {item["id"]: item.get("lesson", "") for item in data}
    for bone_id in (SOURCE_NODE, *ALSO):
        if by_id.get(bone_id) != LESSON:
            raise SystemExit(f"sources {bone_id} lesson was not set")
    for bone_id, expected in UNCHANGED.items():
        if by_id.get(bone_id) != expected:
            raise SystemExit(f"sources {bone_id} lesson changed: {by_id.get(bone_id)!r}")
    print("skeleton-sources.json lesson links updated")


def main() -> None:
    doc, blob = read_glb(SKELETON)
    extract_left(doc, blob)
    patch_skeleton()
    patch_sources()


if __name__ == "__main__":
    main()
