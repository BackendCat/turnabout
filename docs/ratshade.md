# Checks on the file readers

The [copy of ratshade](../third_party/README.md) now includes proofs adapted from the same MIT source.
The GLB reader now computes the three indices in the loop where the triangle count bounds them.
The JPEG reader checks the sizes before asking for memory and gives back the same temporary amount.

For GLB, OBJ and STL, the mesh check says that on success each corner of a triangle has a position and a normal.
It assumes the contracts of the libraries the readers call. A reader that chose the wrong three positions could still pass.

The full check fails. The PNG and JPEG readers can return an image with a side longer than the 16,384 pixels
in their contract. For instance, the viewer shows a PNG of 16,385 by 1 and a JPEG of 1 by 16,385.
The viewer checks its own limit of 65,535 after decoding.

## Changes to the list of SHA-256 sums

For each file, the sum in `third_party/README.md` (a dash for a new file), the current sum and the path
from `third_party/`. The other sums still hold. `tools/check_files.py` checks both lists together.

```text
-  4ffbede8748861af3a34b05bbcff6a9743bfb8504c29b15873cba4d20bbff3a2  ratshade/img_dec/proofs/Invariants.antt
-  c5bd89ae6ea5fea0294af84ba116169600c3b8cbc519391076ebd169d6121460  ratshade/img_dec/proofs/Lib.antt
546065ebfd3b57f8668f8c3aaa8c2000232beae56ac6987af3605ebca7df28e6  bc996c8fca5c9c0ab07d5eb906a090d05cb84f534a8ebc3d94e8b68887fc4b46  ratshade/img_dec/src/jpeg.rt
-  d5ffe3ac39654e5fabd545cd3b6914a7cf7300fb36cbd057229ece83f69771bd  ratshade/mesh_io/proofs/Invariants.antt
-  2bde0f80925eeddd76ad0f088b79ddac6267f4dbb3c2be418142c4994d6d9c22  ratshade/mesh_io/proofs/Lib.antt
6af7aeb5ec65e59c5af7d2285fd281c370320852257921cb54498c9ec8eedab1  07abb0cc7d3ae33a50296c6a22dcd65c31445ff7dbf8042f55efbd9541cd0914  ratshade/mesh_io/src/glb.rt
```
