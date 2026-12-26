// Follow one component at a time. Darwin has no /proc/self/fd.
#[cfg(target_os = "macos")]
fn part_at(parent: &File, part: &str) -> io::Result<File> {
    use std::os::fd::FromRawFd;
    use std::ffi::CString;
    unsafe extern "C" { fn openat(dir: i32, name: *const std::ffi::c_char, flags: i32, ...) -> i32; }
    if part.is_empty() || part == "." || part == ".." || part.contains('/') {
        return Err(io::ErrorKind::InvalidInput.into());
    }
    let name = CString::new(part)?;
    // SAFETY: the directory and terminated name outlive openat. No O_CREAT.
    let fd = unsafe { openat(parent.as_raw_fd(), name.as_ptr(), NOFOLLOW | NONBLOCK | 0x1000000) };
    if fd < 0 { return Err(io::Error::last_os_error()); }
    // SAFETY: openat returned a new descriptor owned by this call.
    Ok(unsafe { File::from_raw_fd(fd) })
}

fn open_part(parent: &File, part: &str) -> Check<File> {
    #[cfg(target_os = "linux")]
    return open(&child(parent, part));
    #[cfg(target_os = "macos")]
    part_at(parent, part).map_err(|_| "cannot open the archive or a part of the layout")
}

fn probe_part(root: &File, name: &str) -> io::Result<()> {
    #[cfg(target_os = "linux")]
    return symlink_metadata(child(root, name)).map(|_| ());
    #[cfg(target_os = "macos")]
    {
        use std::ffi::{CString, c_char};
        unsafe extern "C" {
            fn readlinkat(dir: i32, name: *const c_char, buf: *mut c_char, size: usize) -> isize;
        }
        let mut file = root.try_clone()?;
        let mut parts = name.split('/').peekable();
        while let Some(part) = parts.next() {
            match part_at(&file, part) {
                Ok(next) => file = next,
                Err(err) => {
                    // has() asks about the entry itself, like symlink_metadata.
                    // Only the final component can be a link. open_part still
                    // refuses to read it, even if its target exists.
                    if parts.peek().is_none() && !part.is_empty() && part != ".." && part != "." {
                        let leaf = CString::new(part)?;
                        let mut byte = 0;
                        // SAFETY: valid parent fd, NUL-terminated name and one output byte.
                        if unsafe { readlinkat(file.as_raw_fd(), leaf.as_ptr(), &mut byte, 1) } >= 0 {
                            return Ok(());
                        }
                    }
                    return Err(err);
                }
            }
        }
        Ok(())
    }
}
