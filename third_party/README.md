# Copied code

## ratshade

`ratshade/` holds the readers of image and model files from [ratshade](https://github.com/ay27/ratshade), a renderer for the
terminal by ay27, at commit `457524a3e6b6b1166ed4160fe4dcb8365a612b32`. MIT, see [`LICENSE`](ratshade/LICENSE).

What is different here:

- Only the formats that this program was tried with on real files: PNG and JPEG in `img_dec`, GLB, OBJ and STL in `mesh_io`.
  ratshade itself reads more: BMP, TGA, HDR, PLY, FBX, BLEND and glTF as text.
- `glb.rt` lost its half for glTF as text, and with it every access to files. The two `lib.rt` name what is left.
- Memory is counted before it is taken: `decode_image` and the parsers take a `Room`, and "too large" is an error of its own.
  Accessors are checked to lie in the file before room is made for them. The limit of 16,384 pixels on a side is gone.
- A material says whether the file names it, so that white is not taken for no colour.
- `glb.rt` also reads strips and fans, and refuses numbers that are stored as `sparse` where a face needs them. It skipped both.
- `jpeg.rt` shows a file that stores red, green and blue as that. It looks at JFIF's and Adobe's marks and at the names of the components,
  as libjpeg does.
- `nan` as an image coordinate in an OBJ is read as 0, since Blender writes it. In a position it stays an error.
- The proofs and tests are not copied. This program is built without proofs, so they would check nothing here; ratshade has them.
- The `BUILD.bazel` files are ours.

Every line was read once before it came in. No file, network, clock, environment or unsafe code is in it.

SHA-256 of each file, which `tools/check_files.py` compares:

```text
3919ac48b9a2f3b349316ade9e6235185d72a1ecf72cda49fb83332947cbdf02  ratshade/LICENSE
1149645b434ed42c48c13a23bf452e624d203e30384b6f27ff4ce8e527b8dac5  ratshade/img_dec/specs/Lib.antt
cd3893ad7925b747adff26a12784eef2acde3f81de3ae7c95ab17105cb85f867  ratshade/img_dec/src/inflate.rt  (changed)
546065ebfd3b57f8668f8c3aaa8c2000232beae56ac6987af3605ebca7df28e6  ratshade/img_dec/src/jpeg.rt  (changed)
59af8318db81c5da946de05f27bee05c448e70bf31f9c2d6936d1d12a83686ca  ratshade/img_dec/src/lib.rt  (changed)
b6f4fa1f954ff3ad38da7653c9ca194607446ce52ccd3a23bb8eb00a6d120842  ratshade/img_dec/src/png.rt  (changed)
07faaa9cc13f9024bc0d47c71bbb851433befb986e12d9801f7fa84de8ee6827  ratshade/img_dec/src/types.rt  (changed)
d344d869cb8fa629d18a3bb85134939dbbc41681ad0f2bf26299b0b2c92298e3  ratshade/mesh_io/specs/Lib.antt
6af7aeb5ec65e59c5af7d2285fd281c370320852257921cb54498c9ec8eedab1  ratshade/mesh_io/src/glb.rt  (changed)
9d07df22db2a2c96eebfe5eb95251d25868daa0cd890df9f5d618f7ad036e2da  ratshade/mesh_io/src/json.rt
9a518ce3b77f26f9d68645780ae414caa3af4f67ec4c4aa9dce364d81d941e77  ratshade/mesh_io/src/lib.rt  (changed)
2c06d64be7b781ac5c169092a38e4bac2db894996ebea850dd70a5e000541009  ratshade/mesh_io/src/obj.rt  (changed)
b0ed40c57d92fc9045e98cf9ccf8e90665c4a2ae83bc685cb7a15bfa757e201b  ratshade/mesh_io/src/stl.rt  (changed)
5d72a62b9c4e55c586debfce8c19f3e791a9d80ab5d7e0fdc8202e6b83954a8d  ratshade/mesh_io/src/types.rt  (changed)
```

## musl

Not copied, but linked into the program: [musl](https://musl.libc.org) 1.2.5, which `MODULE.bazel` fetches by its check sum. MIT, see
[`COPYRIGHT`](musl/COPYRIGHT). Rattle's own library cannot start `ffmpeg`, so `child` asks C's.

## Ideas

Turning off a terminal's line editing follows [ratterm](https://github.com/KakiGit/ratterm), MIT.
