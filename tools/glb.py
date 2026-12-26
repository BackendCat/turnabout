"""Writes small GLB files for the checks."""

import json
import struct

KINDS = {"B": 5121, "H": 5123, "I": 5125}


def write_glb(name, places, indices, kind="B", mode=None, node=None, accessor=None, more=None, primitive=None, attributes=None, extra=b""):
    """One mesh. `indices` are numbers, or their bytes; `accessor` adds to that of the places, `more` to the whole,
    and `primitive` and `attributes` to those of the mesh."""
    corners = b"".join(struct.pack("<3f", *place) for place in places)
    order = indices if isinstance(indices, bytes) else struct.pack(f"<{len(indices)}{kind}", *indices)
    primitive = {"attributes": {"POSITION": 0, **(attributes or {})}, "indices": 1, **(primitive or {})}
    if mode is not None:
        primitive["mode"] = mode
    scene = {
        "asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0, **(node or {})}],
        "meshes": [{"primitives": [primitive]}],
        "buffers": [{"byteLength": len(corners) + len(order) + len(extra)}],
        "bufferViews": [{"buffer": 0, "byteLength": len(corners)},
                        {"buffer": 0, "byteOffset": len(corners), "byteLength": len(order)}],
        "accessors": [{"bufferView": 0, "componentType": 5126, "count": len(places), "type": "VEC3", **(accessor or {})},
                      {"bufferView": 1, "componentType": KINDS[kind], "count": len(order) // struct.calcsize(kind), "type": "SCALAR"}],
    }
    for key, value in (more or {}).items():
        scene[key] = scene.get(key, []) + value if isinstance(value, list) else value
    text = json.dumps(scene).encode()
    text += b" " * (-len(text) % 4)
    body = corners + order + extra
    body += b"\0" * (-len(body) % 4)
    with open(name, "wb") as file:
        file.write(struct.pack("<4sII", b"glTF", 2, 28 + len(text) + len(body)))
        file.write(struct.pack("<I4s", len(text), b"JSON") + text)
        file.write(struct.pack("<I4s", len(body), b"BIN\0") + body)
