# Copied code

## ratshade

`ratshade/` holds the readers of image and model files from [ratshade](https://github.com/ay27/ratshade), a renderer for the
terminal by ay27, at commit `457524a3e6b6b1166ed4160fe4dcb8365a612b32`. MIT, see [`LICENSE`](ratshade/LICENSE).

What is different here:

- Only the formats that this program was tried with on real files: PNG and JPEG in `img_dec`, GLB, OBJ and STL in `mesh_io`.
  ratshade itself reads more: BMP, TGA, HDR, PLY, FBX, BLEND and glTF as text.
- `glb.rt` lost its half for glTF as text, and with it every access to files. The two `lib.rt` name what is left.
- `decode_image` and the parsers use a shared `Room` to estimate memory use. "Too large" is an error of its own.
  Accessors are checked to lie in the file before room is made for them.
- The limit in the image reader and its contract is 65,535 pixels on each side, up from 16,384. This includes images
  in GLB files. PNG checks the dimensions in the header before reserving space for pixels. JPEG stores each side in
  two bytes. The memory estimate can still rule out an image with shorter sides.
- A material says whether the file names it, so that white is not taken for no colour.
- `glb.rt` also reads strips and fans, and refuses numbers that are stored as `sparse` where a face needs them. It skipped both.
- `jpeg.rt` shows a file that stores red, green and blue as that. It looks at JFIF's and Adobe's marks and at the names of the components,
  as libjpeg does.
- `nan` as an image coordinate in an OBJ is read as 0, since Blender writes it. In a position it stays an error.
- The [reader proofs](../docs/ratshade.md) are adapted from the same source. The tests are ours.
- The `BUILD.bazel` files are ours.

Every line was read once before it came in. No file, network, clock, environment or unsafe code is in it.

SHA-256 of each file, which `tools/check_files.py` compares:

```text
3919ac48b9a2f3b349316ade9e6235185d72a1ecf72cda49fb83332947cbdf02  ratshade/LICENSE
bb1c99ec89474babe2c47de57f848430c45ba8b122c140f59d42a74e85e74c8d  ratshade/img_dec/proofs/Invariants.antt  (changed)
c5bd89ae6ea5fea0294af84ba116169600c3b8cbc519391076ebd169d6121460  ratshade/img_dec/proofs/Lib.antt  (changed)
cb95bf0d08ba735aa9c24648b56a5a9356ae2e8e5ea56c7de912839f277309f1  ratshade/img_dec/specs/Lib.antt  (changed)
cd3893ad7925b747adff26a12784eef2acde3f81de3ae7c95ab17105cb85f867  ratshade/img_dec/src/inflate.rt  (changed)
bc996c8fca5c9c0ab07d5eb906a090d05cb84f534a8ebc3d94e8b68887fc4b46  ratshade/img_dec/src/jpeg.rt  (changed)
59af8318db81c5da946de05f27bee05c448e70bf31f9c2d6936d1d12a83686ca  ratshade/img_dec/src/lib.rt  (changed)
b2dee93ec83e6663ec007d3c2072d625016775781580089b71d889ee5451e459  ratshade/img_dec/src/png.rt  (changed)
489cd2ad0b4cc89972e6a5c935d8bcd2b134e91708ad4cc02d9de9ee5f59b1bc  ratshade/img_dec/src/types.rt  (changed)
d5ffe3ac39654e5fabd545cd3b6914a7cf7300fb36cbd057229ece83f69771bd  ratshade/mesh_io/proofs/Invariants.antt  (changed)
2bde0f80925eeddd76ad0f088b79ddac6267f4dbb3c2be418142c4994d6d9c22  ratshade/mesh_io/proofs/Lib.antt  (changed)
d344d869cb8fa629d18a3bb85134939dbbc41681ad0f2bf26299b0b2c92298e3  ratshade/mesh_io/specs/Lib.antt
10ffc528e3ce661cd767d942c676b2df677dff27e33f45913e3e87f18afc1355  ratshade/mesh_io/src/glb.rt  (changed)
9d07df22db2a2c96eebfe5eb95251d25868daa0cd890df9f5d618f7ad036e2da  ratshade/mesh_io/src/json.rt
9a518ce3b77f26f9d68645780ae414caa3af4f67ec4c4aa9dce364d81d941e77  ratshade/mesh_io/src/lib.rt  (changed)
2c06d64be7b781ac5c169092a38e4bac2db894996ebea850dd70a5e000541009  ratshade/mesh_io/src/obj.rt  (changed)
b0ed40c57d92fc9045e98cf9ccf8e90665c4a2ae83bc685cb7a15bfa757e201b  ratshade/mesh_io/src/stl.rt  (changed)
185624a3508def975da413c875278a7b2ca5365f47342e12856d2f59ca7c4327  ratshade/mesh_io/src/types.rt  (changed)
```

## musl

Not copied, but linked into the program: [musl](https://musl.libc.org) 1.2.5, which `MODULE.bazel` fetches by its check sum. MIT, see
[`COPYRIGHT`](musl/COPYRIGHT). Rattle's own library cannot start `ffmpeg`, so `child` asks C's.

## Ideas

Turning off a terminal's line editing follows [ratterm](https://github.com/KakiGit/ratterm), MIT.
