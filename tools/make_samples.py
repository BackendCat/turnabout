"""Makes the sample photo and models in samples/. All of it is computed here, so nothing has a foreign licence."""

import json
import struct
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).parent.parent / "samples"


def smooth(low, high, value):
    share = np.clip((value - low) / (high - low), 0, 1)
    return share * share * (3 - 2 * share)


def ridge(x, seed, roughness):
    """A mountain outline: waves of halving size."""
    random = np.random.default_rng(seed)
    height = np.zeros_like(x)
    for octave in range(1, 9):
        height += np.sin(x * 2 ** octave * 1.7 + random.uniform(0, 7)) * roughness ** octave
    return height


def lake(width=1200, height=800):
    """A sunset over a lake."""
    y, x = np.mgrid[0:height, 0:width].astype(float)
    x, y = x / width, y / height
    shore = 0.62
    mirrored = np.where(y > shore, 2 * shore - y + 0.004 * np.sin(900 * np.maximum(y - shore, 0) ** 0.7 + 9 * np.sin(14 * x)), y)

    top, low = np.array([38, 44, 104.0]), np.array([255, 170, 96.0])
    share = smooth(0.0, shore, mirrored)[..., None]
    picture = top * (1 - share) + low * share + np.array([120, 20, 70.0]) * (share * (1 - share))
    distance = np.hypot((x - 0.64) * width / height, mirrored - 0.47)
    picture += np.array([255, 190, 110.0]) * np.exp(-distance * 7)[..., None] * 0.8
    picture = np.where((distance < 0.055)[..., None], [255, 244, 214], picture)
    layers = [(0.50, 0.20, 3, [142, 96, 134]), (0.545, 0.25, 8, [88, 62, 108]), (0.595, 0.22, 21, [34, 30, 62])]
    for base, size, seed, colour in layers:
        outline = base + size * 0.35 * ridge(x * 2.2, seed, 0.52)
        picture = np.where((mirrored > outline)[..., None], np.array(colour, float), picture)
    picture = np.where((y > shore)[..., None], picture * 0.72 + np.array([8, 14, 34]), picture)
    return Image.fromarray(np.clip(picture, 0, 255).astype(np.uint8))


def lathe(outline, around=48):
    """Turns an outline of (radius, height) points around the upright axis."""
    points, faces = [], []
    for radius, height in outline:
        for i in range(around):
            angle = 2 * np.pi * i / around
            points.append((radius * np.cos(angle), height, radius * np.sin(angle)))
    for ring in range(len(outline) - 1):
        for i in range(around):
            a, b = ring * around + i, ring * around + (i + 1) % around
            faces += [(a, a + around, b + around), (a, b + around, b)]
    return np.array(points, np.float32), np.array(faces, np.uint32)


def normals_of(points, faces):
    normals = np.zeros_like(points)
    corners = points[faces]
    across = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
    for i in range(3):
        np.add.at(normals, faces[:, i], across)
    return normals / np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-9)


def fin(angle):
    """A thin swept plate at the foot of the rocket."""
    outline = [(0.30, -0.55), (0.78, -1.05), (0.78, -1.32), (0.34, -0.98)]
    points = [(radius, height, side) for side in (-0.035, 0.035) for radius, height in outline]
    faces = [(0, 1, 2), (0, 2, 3), (4, 6, 5), (4, 7, 6)]
    for i in range(4):
        j = (i + 1) % 4
        faces += [(i, i + 4, j + 4), (i, j + 4, j)]
    turn = np.array([[np.cos(angle), 0, -np.sin(angle)], [0, 1, 0], [np.sin(angle), 0, np.cos(angle)]])
    return np.array(points) @ turn.T, np.array(faces)


def window():
    angles = np.linspace(0, 2 * np.pi, 25)[:-1]
    rim = [(0.17 * np.cos(a), 0.42 + 0.17 * np.sin(a), 0.47) for a in angles]
    back = [(0.17 * np.cos(a), 0.42 + 0.17 * np.sin(a), 0.25) for a in angles]
    points = [(0, 0.42, 0.49), *rim, *back]
    faces = [(0, 1 + i, 1 + (i + 1) % 24) for i in range(24)]
    for i in range(24):
        j = (i + 1) % 24
        faces += [(1 + i, 25 + i, 25 + j), (1 + i, 25 + j, 1 + j)]
    return np.array(points), np.array(faces)


def joined(parts):
    points, faces, start = [], [], 0
    for some_points, some_faces in parts:
        points.append(some_points)
        faces.append(some_faces + start)
        start += len(some_points)
    return np.concatenate(points), np.concatenate(faces)


def rocket():
    body = [(0.30, -0.95), (0.40, -0.70), (0.47, -0.30), (0.48, 0.10), (0.44, 0.50), (0.36, 0.80)]
    nose = [(0.36, 0.80), (0.27, 1.02), (0.15, 1.22), (0.0, 1.38)]
    nozzle = [(0.0, -0.95), (0.20, -0.95), (0.29, -1.16), (0.24, -1.16), (0.0, -1.0)]
    fins = joined([fin(np.pi / 2 + i * 2 * np.pi / 3) for i in range(3)])
    # Colours are strengths of light, as the format wants.
    return [
        (*lathe(body), (0.85, 0.85, 0.82)),
        (*lathe(nose), (0.80, 0.07, 0.05)),
        (*lathe(nozzle), (0.10, 0.11, 0.14)),
        (*fins, (0.80, 0.07, 0.05)),
        (*window(), (0.05, 0.35, 0.75)),
    ]


def write_glb(path, parts):
    blob, views, accessors, primitives, materials = b"", [], [], [], []

    def add(array, kind, component, target):
        nonlocal blob
        data = array.tobytes()
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(data), "target": target})
        accessor = {"bufferView": len(views) - 1, "componentType": component, "type": kind, "count": array.size // (3 if kind == "VEC3" else 1)}
        if kind == "VEC3":
            accessor |= {"min": array.min(0).tolist(), "max": array.max(0).tolist()}
        accessors.append(accessor)
        blob += data + b"\0" * (-len(data) % 4)
        return len(accessors) - 1

    for points, faces, colour in parts:
        points, faces = points.astype(np.float32), faces.astype(np.uint32)
        primitives.append({
            "attributes": {"POSITION": add(points, "VEC3", 5126, 34962), "NORMAL": add(normals_of(points, faces).astype(np.float32), "VEC3", 5126, 34962)},
            "indices": add(faces.ravel(), "SCALAR", 5125, 34963),
            "material": len(materials),
        })
        materials.append({"pbrMetallicRoughness": {"baseColorFactor": [*colour, 1.0], "metallicFactor": 0.0}})
    document = {
        "asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0}],
        "meshes": [{"primitives": primitives}], "materials": materials,
        "buffers": [{"byteLength": len(blob)}], "bufferViews": views, "accessors": accessors,
    }
    text = json.dumps(document, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    path.write_bytes(
        struct.pack("<4sII", b"glTF", 2, 28 + len(text) + len(blob))
        + struct.pack("<I4s", len(text), b"JSON") + text
        + struct.pack("<I4s", len(blob), b"BIN\0") + blob
    )


def write_obj(path, points, faces):
    lines = ["# A vase, made by tools/make_samples.py"]
    lines += [f"v {x:.4f} {y:.4f} {z:.4f}" for x, y, z in points]
    lines += [f"f {a + 1} {b + 1} {c + 1}" for a, b, c in faces]
    path.write_text("\n".join(lines) + "\n")


def vase():
    height = np.linspace(0, 1, 40)
    radius = 0.30 + 0.22 * np.sin(height * 5.2 + 0.4) + 0.05 * height
    outside = list(zip(radius, height * 1.9))
    inside = [(r - 0.04, h) for r, h in reversed(outside)][:-2]
    points, faces = lathe([(0.0, 0.0), *outside, *inside, (0.0, 0.08)], 72)
    # Flutes that wind around it.
    angle = np.arctan2(points[:, 2], points[:, 0])
    flute = 1 + 0.045 * np.cos(9 * angle + 3.0 * points[:, 1])
    points[:, 0] *= flute
    points[:, 2] *= flute
    return points, faces


def write_stl(path, points, faces):
    corners = points[faces].astype("<f4")
    with open(path, "wb") as file:
        file.write(b"A gear, made by tools/make_samples.py".ljust(80) + struct.pack("<I", len(faces)))
        for triangle in corners:
            file.write(struct.pack("<3f", 0, 0, 0) + triangle.tobytes() + b"\0\0")


def gear(teeth=16):
    """Flat, with z up, the way that tools for 3D printing store parts."""
    rim, hole = [], []
    for i in range(teeth):
        for share, radius in ((0.0, 0.80), (0.22, 0.80), (0.32, 1.0), (0.68, 1.0), (0.78, 0.80)):
            angle = 2 * np.pi * (i + share) / teeth
            rim.append((radius * np.cos(angle), radius * np.sin(angle)))
            hole.append((0.32 * np.cos(angle), 0.32 * np.sin(angle)))
    count = len(rim)
    points = [(*point, z) for z in (-0.16, 0.16) for ring in (rim, hole) for point in ring]
    faces = []
    for i in range(count):
        j = (i + 1) % count
        low_rim, low_hole, high_rim, high_hole = ((k * count + i, k * count + j) for k in range(4))
        for (a, b), (c, d) in ((low_hole, low_rim), (high_rim, high_hole), (low_rim, high_rim), (high_hole, low_hole)):
            faces += [(a, b, d), (a, d, c)]
    return np.array(points), np.array(faces)


HERE.mkdir(exist_ok=True)
photo = lake()
photo.save(HERE / "lake.jpg", quality=90)
photo.resize((600, 400)).save(HERE / "lake.png")
write_glb(HERE / "rocket.glb", rocket())
write_obj(HERE / "vase.obj", *vase())
write_stl(HERE / "gear.stl", *gear())
