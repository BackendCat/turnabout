# Checks on the file readers

The [copy of ratshade](../third_party/README.md) includes proofs adapted from the same MIT source.
Run `bazel build //third_party/...` with the [build dependencies](../README.md#build-it-yourself) to check both readers.

On success, the PNG and JPEG readers return an image with at most 65,535 pixels on each side and exactly
four bytes per pixel. The same readers handle images in GLB files. The PNG reader checks the dimensions
in the header before reserving memory for pixels. JPEG frame dimensions already fit in 16 bits.

On success, the GLB, OBJ and STL readers return as many normals as positions. Each of the three indices
of every triangle is in range for both lists.

These proofs use the contracts of the libraries the readers call. They do not say which files open,
how early a file is refused, how much memory is available or whether the colours and shapes are right.
A reader that always returned an error would meet these conditions. The viewer itself is built without proofs.
