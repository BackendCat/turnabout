"""Checks what the program makes of a file: the colours of each kind of photo and the eight ways to hold a camera against Pillow, the
kinds of faces in a GLB, what it says of files that it can't show, and that no damaged file breaks it or makes it hang. Also that the
sums of the copied code are those of the files.

    check_files.py path/to/turnabout [how many damaged files]
"""

import hashlib
import io
import os
import re
import random
import resource
import struct
import subprocess
import sys
import tempfile
import zlib
from concurrent.futures import ThreadPoolExecutor

from PIL import Image, ImageOps

from capture import BLOCK_PIXELS, Terminal
from check_redraw import Run
from glb import write_glb

PROGRAM = os.path.abspath(sys.argv[1])
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SAMPLES = os.path.join(ROOT, "samples")
DAMAGED = int(sys.argv[2]) if len(sys.argv) > 2 else 2000
COLOURS = [(200, 30, 30), (30, 180, 40), (40, 60, 220), (230, 220, 60)]
SIZE = (40, 20)


def check(is_so, message):
    """Unlike `assert`, also with `python -O`."""
    if not is_so:
        raise SystemExit(f"check_files: {message}")


def printed(name, **options):
    # Without a PATH there is no ffmpeg, which would read what the program itself refuses.
    command = [PROGRAM, "--print", "--size", f"{SIZE[0]}x{SIZE[1]}", name]
    return subprocess.run(command, capture_output=True, stdin=subprocess.DEVNULL, timeout=20, env={"PATH": "/nowhere"}, **options)


def shown(name):
    """The pixels that the blocks show, two by four for each cell, and `None` for black."""
    answer = printed(name)
    check(answer.returncode == 0, f"{name} is refused: {answer.stderr}")
    text = answer.stdout.replace(b"\n", b"\r\n")
    terminal = Terminal(SIZE[0], SIZE[1] + 1)
    terminal.feed(text)
    rows = []
    for row in terminal.cells[:text.count(b"\n")]:
        for y in range(4):
            line = []
            for symbol, ink, paper in row:
                covered = BLOCK_PIXELS.get(symbol, ())
                line += [ink if (x, y) in covered else paper for x in range(2)]
            rows.append(line)
    width = max(i + 1 for line in rows for i, pixel in enumerate(line) if pixel)
    return [line[:width] for line in rows]


def quarters(at, width, height):
    return [at(int(x * width), int(y * height)) for y in (0.25, 0.75) for x in (0.25, 0.75)]


def check_copies():
    """The page about the copied code has a sum for each file of it, and the right one."""
    folder = os.path.join(ROOT, "third_party")
    with open(os.path.join(folder, "README.md")) as page:
        told = {name: digest for digest, name in re.findall(r"^([0-9a-f]{64})  (\S+)", page.read(), re.MULTILINE)}
    found = {}
    for place, _, names in os.walk(os.path.join(folder, "ratshade")):
        for name in names:
            if name != "BUILD.bazel":
                path = os.path.join(place, name)
                with open(path, "rb") as file:
                    found[os.path.relpath(path, folder)] = hashlib.sha256(file.read()).hexdigest()
    wrong = sorted(name for name in told.keys() | found.keys() if told.get(name) != found.get(name))
    check(found and not wrong, f"third_party/README.md has another sum for {wrong}")
    print(f"the sums of {len(found)} copied files are right")


def check_photo(name, kind):
    with Image.open(name) as file:
        wanted = ImageOps.exif_transpose(file)
        if wanted.mode.startswith("I;16"):
            wanted = wanted.point(lambda value: value / 256).convert("L")
        if "A" in wanted.getbands() or "transparency" in wanted.info:
            background = Image.new("RGBA", wanted.size, (24, 26, 32, 255))
            wanted = Image.alpha_composite(background, wanted.convert("RGBA"))
        wanted = wanted.convert("RGB")
    pixels = shown(name)
    width, height = len(pixels[0]), len(pixels)
    check(abs(width * wanted.height / (height * wanted.width) - 1) < 0.1, f"{kind} has another shape: {width} x {height}")
    ours = quarters(lambda x, y: pixels[y][x], width, height)
    theirs = quarters(lambda x, y: wanted.getpixel((x, y)), *wanted.size)
    for our, their in zip(ours, theirs):
        check(our and max(abs(a - b) for a, b in zip(our, their)) <= 3, f"{kind} is shown as {ours} and not as {theirs}")


def without_adobe(jpeg):
    """Without the mark that says which colours these are. Then only the names of the components do."""
    at = jpeg.index(b"\xff\xee")
    return jpeg[:at] + jpeg[at + 2 + int.from_bytes(jpeg[at + 2:at + 4], "big"):]


def with_plain_names(jpeg):
    """With the names 1, 2 and 3 for the components, so that only Adobe's mark says that they are red, green and blue."""
    for old, new in zip(b"RGB", b"\1\2\3"):
        frame, scan = jpeg.index(b"\xff\xc0"), jpeg.index(b"\xff\xda")
        for start, step, count in [(frame + 10, 3, 3), (scan + 5, 2, 3)]:
            for at in range(start, start + step * count, step):
                if jpeg[at] == old:
                    jpeg = jpeg[:at] + bytes([new]) + jpeg[at + 1:]
    return jpeg


def png_bytes(width, height, depth, colour_type, rows):
    def part(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    head = struct.pack(">IIBBBBB", width, height, depth, colour_type, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + part(b"IHDR", head) + part(b"IDAT", zlib.compress(rows)) + part(b"IEND", b"")


def png_of_16_bits(image):
    """Three colours of two bytes each, which Pillow does not write."""
    width, height = image.size
    rows = b"".join(b"\0" + b"".join(bytes([value, 0]) for x in range(width) for value in image.getpixel((x, y)))
                    for y in range(height))
    return png_bytes(width, height, 16, 2, rows)


def check_photos():
    image = Image.new("RGB", (60, 40))
    for i, colour in enumerate(COLOURS):
        image.paste(colour, (i % 2 * 30, i // 2 * 20, i % 2 * 30 + 30, i // 2 * 20 + 20))

    def jpeg(source=image, **options):
        file = io.BytesIO()
        source.save(file, "JPEG", quality=95, **options)
        return file.getvalue()

    for name, mode in [("rgb", "RGB"), ("rgba", "RGBA"), ("grey", "L"), ("grey with alpha", "LA"), ("two colours", "1")]:
        sample = image.convert(mode, dither=Image.Dither.NONE)
        if "A" in sample.getbands():
            alpha = sample.getchannel("A")
            alpha.paste(0, (0, 0, 30, 20))
            alpha.paste(128, (30, 0, 60, 20))
            sample.putalpha(alpha)
        sample.save("photo.png")
        check_photo("photo.png", f"PNG, {name}")
    palette = image.quantize(8)
    palette.save("photo.png")
    check_photo("photo.png", "PNG, palette")
    palette.save("photo.png", transparency=palette.getpixel((0, 0)))
    check_photo("photo.png", "PNG, palette with a clear colour")
    grey = image.convert("L")
    Image.frombytes("I;16", grey.size, b"".join(bytes([0, value]) for value in grey.tobytes())).save("photo.png")
    check_photo("photo.png", "PNG, grey in 16 bits")
    with open("photo.png", "wb") as file:
        file.write(png_of_16_bits(image))
    pixels = shown("photo.png")
    ours = quarters(lambda x, y: pixels[y][x], len(pixels[0]), len(pixels))
    check(ours == COLOURS, f"PNG, colours in 16 bits, is shown as {ours}")

    red_green_blue = jpeg(keep_rgb=True)
    jpegs = {
        "plain": jpeg(), "progressive": jpeg(progressive=True), "4:4:4": jpeg(subsampling=0), "4:2:2": jpeg(subsampling=1),
        "4:2:0": jpeg(subsampling=2), "grey": jpeg(grey), "red, green and blue": red_green_blue,
        "red, green and blue by their names": without_adobe(red_green_blue),
        "red, green and blue by Adobe's mark": with_plain_names(red_green_blue),
    }
    for name, data in jpegs.items():
        with open("photo.jpg", "wb") as file:
            file.write(data)
        check_photo("photo.jpg", f"JPEG, {name}")
    for way in range(1, 9):
        exif = Image.Exif()
        exif[0x112] = way
        with open("photo.jpg", "wb") as file:
            file.write(jpeg(exif=exif))
        check_photo("photo.jpg", f"JPEG, held in way {way}")
    print("each kind of PNG and JPEG has the colours and the side up that Pillow gives it")


def textured_square(name, data, mime, count=1):
    """A square with one embedded image, shared by all its materials."""
    square = [(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0)]
    image = {"pbrMetallicRoughness": {"baseColorTexture": {"index": 0}}}
    places = struct.pack("<8f", 0, 0, 1, 0, 1, 1, 0, 1)
    # Four vertices and six u16 indices precede the texture coordinates.
    write_glb(name, square, [0, 1, 2, 0, 2, 3], kind="H", primitive={"material": 0},
              attributes={"TEXCOORD_0": 2}, extra=places + data,
              more={"materials": [image] * count, "textures": [{"source": 0}],
                    "images": [{"bufferView": 3, "mimeType": mime}],
                    "accessors": [{"bufferView": 2, "componentType": 5126, "count": 4, "type": "VEC2"}],
                    "bufferViews": [{"buffer": 0, "byteOffset": 60, "byteLength": len(places)},
                                    {"buffer": 0, "byteOffset": 92, "byteLength": len(data)}]})


def grey_jpeg(width, height):
    """A grey baseline JPEG, including sizes beyond the encoder limit of libjpeg."""
    # One-bit codes for zero DC difference and end of block. Fill the last byte with ones.
    bits = 2 * ((width + 7) // 8) * ((height + 7) // 8)
    scan = bytes(bits // 8) + (bytes([(1 << (-bits % 8)) - 1]) if bits % 8 else b"")
    quant = bytes.fromhex("ffd8 ffdb 0043 00") + bytes([1]) * 64
    frame = bytes.fromhex("ffc0 000b 08") + struct.pack(">HH", height, width) + bytes.fromhex("01 01 11 00")
    codes = bytes.fromhex("ffc4 0026 00 01") + bytes(16) + bytes.fromhex("10 01") + bytes(16)
    return quant + frame + codes + bytes.fromhex("ffda 0008 01 01 00 00 3f 00") + scan + bytes.fromhex("ffd9")


def check_image_limits():
    """The same side and memory limits apply to a photo and to an image in a GLB."""
    def check_both(kind, data, error=None):
        name = "strip." + kind
        with open(name, "wb") as file:
            file.write(data)
        textured_square("strip.glb", data, "image/" + kind)
        photo = printed(name)
        model = printed("strip.glb")
        for path, answer in [(name, photo), ("strip.glb", model)]:
            if error is None:
                check(answer.returncode == 0 and answer.stdout, f"{path} was refused: {answer.stderr}")
            else:
                check(answer.returncode == 1 and not answer.stdout and error in answer.stderr,
                      f"{path} should give {error}, got status {answer.returncode} and {answer.stderr}")
        return model.stdout

    def png(width, height):
        # One filter byte and one bit per pixel in each row.
        return png_bytes(width, height, 1, 0, bytes(height * (1 + (width + 7) // 8)))

    for side in (16385, 65535):
        for width, height in [(side, 1), (1, side)]:
            black = check_both("png", png(width, height))
            grey = check_both("jpeg", grey_jpeg(width, height))
            # A GLB can open even if the viewer drops its texture.
            check(black != grey, f"the {width} x {height} texture made no difference")

    for width, height in [(65536, 1), (1, 65536)]:
        error = f"too large: {width} x {height} pixels, and the limit is 65535 on each side".encode()
        data = png(width, height)
        check_both("png", data, error)
        # A complete IHDR suffices. Waiting for the compressed data would give a different error.
        check_both("png", data[:33], error)

    # The RGBA buffer fits by itself. With the temporary storage each reader needs over 1 GB.
    check_both("png", png(65535, 3700), b"too large: the memory estimate")
    check_both("jpeg", grey_jpeg(65535, 2200), b"too large: the memory estimate")
    print("photos and GLB images share the side limit and the memory budget")


def check_models():
    square = [(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0)]
    write_glb("square.glb", square, [0, 1, 2, 0, 2, 3])

    def drawing(name):
        answer = printed(name)
        check(answer.returncode == 0 and answer.stdout, f"{name} gave no drawing: {answer.stderr}")
        return answer.stdout

    wanted = drawing("square.glb")
    lit = sum(pixel is not None and max(pixel) > 90 for line in shown("square.glb") for pixel in line)
    check(lit > 500, f"a square lights {lit} pixels")

    def is_square(name, what):
        check(drawing(name) == wanted, f"{what} is not the square")

    write_glb("strip.glb", square, [0, 1, 3, 2], mode=5)
    is_square("strip.glb", "a strip")
    write_glb("fan.glb", square, [0, 1, 2, 3], mode=6)
    is_square("fan.glb", "a fan")
    for size in [2.0**-120, 2.0**-80, 2.0**60]:
        write_glb("scaled.glb", square, [0, 1, 2, 0, 2, 3], node={"scale": [size] * 3})
        is_square("scaled.glb", f"a square of size {size}")
    # Half a turn about the axis towards the viewer, and there and back.
    corner = [(-1, -1, 0), (1, -1, 0), (-1, 1, 0)]
    write_glb("corner.glb", corner, [0, 1, 2])
    write_glb("other.glb", [(-x, -y, z) for x, y, z in corner], [0, 1, 2], node={"rotation": [0, 0, 1, 0]})
    check(drawing("corner.glb") == drawing("other.glb") != wanted, "a node that is turned is shown as it was")

    elsewhere = {"count": 1, "indices": {"bufferView": 1, "componentType": 5121}, "values": {"bufferView": 0}}
    write_glb("sparse.glb", square, [0, 1, 2], accessor={"sparse": elsewhere})
    unused = {"componentType": 5126, "count": 4, "type": "VEC3", "sparse": elsewhere}
    write_glb("unused.glb", square, [0, 1, 2, 0, 2, 3], more={"accessors": [unused]})
    is_square("unused.glb", "one with sparse numbers that no face needs")
    for name, kind in [("TANGENT", "VEC4"), ("TEXCOORD_0", "VEC2")]:
        write_glb("unused.glb", square, [0, 1, 2, 0, 2, 3], attributes={name: 2}, more={"accessors": [{**unused, "type": kind}]})
        is_square("unused.glb", f"one with sparse numbers for {name} and no image")
    image = {"pbrMetallicRoughness": {"baseColorTexture": {"index": 0}}}
    write_glb("places.glb", square, [0, 1, 2], primitive={"material": 0}, attributes={"TEXCOORD_0": 2},
              more={"accessors": [{**unused, "type": "VEC2"}], "materials": [image]})
    # One embedded image can have many separate copies in the model.
    png = io.BytesIO()
    Image.new("RGB", (512, 512), "white").save(png, format="PNG")
    for count in (1, 1350):
        textured_square("shared.glb", png.getvalue(), "image/png", count)
        answer = printed("shared.glb")
        if count == 1:
            check(answer.returncode == 0 and answer.stdout, "one texture was refused")
        else:
            check(answer.returncode == 1 and b"too large: the memory estimate" in answer.stderr and not answer.stdout,
                  "the model exceeded the memory budget with copies of one texture")
    write_glb("points.glb", square, [0, 1, 2, 3], mode=0)
    write_glb("odd.glb", square, [0, 1, 2], mode=7)
    for name, words in [("sparse.glb", b"uses a part of GLB that I cannot read"),
                        ("places.glb", b"uses a part of GLB that I cannot read"), ("points.glb", b"no faces in it"),
                        ("odd.glb", b"broken GLB file")]:
        answer = printed(name)
        check(answer.returncode == 1 and words in answer.stderr, f"{name} gives {answer}")
    print("triangles, strips and fans are shown in any size, and what is not read is named")


def check_cells():
    """A square stays one, whatever shape the cells of the terminal have."""
    Image.new("RGB", (400, 400), (250, 250, 250)).save("square.png")
    write_glb("square.glb", [(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0)], [0, 1, 2, 0, 2, 3])
    with open("square.y4m", "wb") as film:
        film.write(b"YUV4MPEG2 W400 H400 F25:1 C420jpeg\nFRAME\n" + b"\xeb" * 160_000 + b"\x80" * 80_000)
    # The model is seen from the side, so its shape is the one in the first cells.
    shapes = {"square.png": 1, "square.y4m": 1}
    for cell in [(10, 20), (10, 12), (10, 30), (8, 18), (10, 80), (0, 0)]:
        for name, look in [("square.png", "blocks"), ("square.glb", "lines"), ("square.y4m", "blocks")]:
            run = Run(["/bin/sh", "-c", f'exec "$0" --as {look} {"- <" if name.endswith("y4m") else ""} {name}', PROGRAM], (80, 41), cell)
            try:
                run.watch(0.8)
                run.press(b" r")
                lit = [(y, x) for y, row in enumerate(run.terminal.cells[:-1]) for x, (symbol, ink, paper) in enumerate(row)
                       if max((paper or (0,)) + (ink if symbol != " " else (0,))) > 60]
                check(lit, f"{name} is not shown in cells of {cell}")
                width, height = (max(place[i] for place in lit) - min(place[i] for place in lit) + 1 for i in (1, 0))
                shape = width * (cell[0] or 10) / (height * (cell[1] or 20))
                wanted = shapes.setdefault(name, shape)
                check(abs(shape / wanted - 1) < 0.12, f"{name} is {width} by {height} cells of {cell}")
                run.leave()
            finally:
                run.stop()
    print("a square is one in cells of any shape")


def check_output():
    for name in ["lake.jpg", "donut.glb"]:
        with open("/dev/full", "wb") as full:
            answer = subprocess.run([PROGRAM, "--print", os.path.join(SAMPLES, name)], stdout=full, stderr=subprocess.PIPE)
        check(answer.returncode == 1 and answer.stderr, f"a full disk gives {answer}")
    print("a full disk is an error")


def seeds():
    """Files to damage, each with the end of its name."""
    photo = Image.linear_gradient("L").resize((90, 60)).convert("RGB")
    for kind, options in [("png", {}), ("jpg", {}), ("jpg", {"progressive": True})]:
        file = io.BytesIO()
        photo.save(file, "JPEG" if kind == "jpg" else "PNG", **options)
        yield kind, file.getvalue()
    yield "y4m", b"YUV4MPEG2 W64 H48 F25:1 C420jpeg\n" + (b"FRAME\n" + bytes(range(256)) * 18) * 2
    for name in ["donut.glb", "rocket.glb", "vase.obj", "gear.stl"]:
        with open(os.path.join(SAMPLES, name), "rb") as file:
            yield name[-3:], file.read()


def damaged(data, chance):
    data = bytearray(data)
    if chance.random() < 0.15:
        return data[:chance.randrange(len(data))]
    # Most of what a reader trusts is near the start.
    end = min(len(data), chance.choice([64, 600, 3000, len(data)]))
    for _ in range(chance.choice([1, 2, 5, 30])):
        at, way = chance.randrange(end), chance.random()
        if way < 0.5 and at < len(data):
            data[at] = chance.choice([0, 1, 127, 128, 255, chance.randrange(256)])
        elif way < 0.7:
            data[at:at + 4] = chance.choice([b"\xff" * 4, b"\0" * 4, b"\x7f\xff\xff\xff", b"\xff\xff\xff\x7f", b"9999", b"-1  "])
        elif way < 0.85:
            start = chance.randrange(max(len(data), 1))
            data[at:at] = data[start:start + chance.randrange(1, 40)]
        else:
            del data[at:at + chance.randrange(1, 40)]
    return data


def limit():
    resource.setrlimit(resource.RLIMIT_AS, (4 << 30, 4 << 30))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def check_damaged():
    whole = list(seeds())

    def outcome(number):
        chance = random.Random(number)
        kind, data = chance.choice(whole)
        name = f"damaged{number}.{kind}"
        with open(name, "wb") as file:
            file.write(damaged(data, chance))
        try:
            if kind == "y4m":
                with open(name, "rb") as film:
                    answer = subprocess.run([PROGRAM, "--print", "--size", "60x20", "-"], stdin=film, capture_output=True,
                                            timeout=20, preexec_fn=limit)
            else:
                answer = printed(name, preexec_fn=limit)
        except subprocess.TimeoutExpired:
            return f"file {number}, {kind}: no answer in 20 s"
        os.remove(name)
        is_well = answer.stdout if answer.returncode == 0 else answer.returncode == 1 and answer.stderr
        if not is_well or b"panick" in answer.stderr:
            return f"file {number}, {kind}: status {answer.returncode}, {answer.stderr[:200]}"
        return answer.returncode

    # Each worker opens pipes for a child. The host CPU count can exceed the fd budget.
    with ThreadPoolExecutor(min(4, os.cpu_count() or 1)) as pool:
        outcomes = list(pool.map(outcome, range(DAMAGED)))
    bad = [it for it in outcomes if isinstance(it, str)]
    check(not bad, "; ".join(bad[:5]))
    print(f"of {DAMAGED} damaged files {outcomes.count(0)} are shown and {outcomes.count(1)} refused")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        check_copies()
        os.chdir(folder)
        check_photos()
        check_image_limits()
        check_models()
        check_cells()
        check_output()
        check_damaged()
