//! The child module with native types for musl and Darwin.
use crate::native::{check, pipe};
use libc::*;
#[cfg(target_os = "linux")]
pub const INPUT: &str = "/proc/self/fd/0";
#[cfg(target_os = "macos")]
pub const INPUT: &str = "/dev/fd/0";

// On Darwin /dev/fd duplicates the descriptor, including the offset.
// A seek can start a second decoder while the first is still running.
// Reopen for a private offset, and refuse if the file changed identity.
#[cfg(target_os = "macos")]
fn independent(file: &File) -> io::Result<File> {
    use std::ffi::{CStr, OsStr};
    use std::os::unix::fs::{MetadataExt, OpenOptionsExt};
    let mut path = [0; MAXPATHLEN as usize];
    check(unsafe { fcntl(file.as_raw_fd(), F_GETPATH, path.as_mut_ptr()) })?;
    let path = unsafe { CStr::from_ptr(path.as_ptr()) };
    let other = File::options()
        .read(true)
        .custom_flags(O_NOFOLLOW | O_NONBLOCK | O_NOCTTY)
        .open(OsStr::from_bytes(path.to_bytes()))?;
    let (a, b) = (file.metadata()?, other.metadata()?);
    if !b.is_file() || (a.dev(), a.ino()) != (b.dev(), b.ino()) {
        return Err(io::Error::other("film changed"));
    }
    Ok(other)
}

use std::env;
use std::ffi::{CString, c_char, c_int};
use std::fs::File;
use std::io::{self, Read};
use std::os::fd::AsRawFd;

use std::os::unix::ffi::OsStrExt;
use std::ptr;

/// It is ended when this goes, with all that it has started.
pub struct Child {
    /// `None` once it was waited for. The number may belong to another program from then on.
    id: Option<c_int>,
    has_failed: bool,
    errors: File,
}

impl Child {
    /// Starts a program from `PATH`. The words are its arguments as they are, and no shell reads them. It gets `input` as its
    /// standard input, no other open file, and no way to the terminal. The file is what it writes to standard output.
    pub fn start(program: &str, words: &[&[u8]], input: &File) -> io::Result<(Child, File)> {
        let program = CString::new(program)?;
        let mut arguments = vec![program.clone()];
        for word in words {
            arguments.push(CString::new(*word)?);
        }
        let mut environment = Vec::new();
        for (name, value) in env::vars_os() {
            environment.push(CString::new(
                [name.as_bytes(), b"=", value.as_bytes()].concat(),
            )?);
        }

        let (output, its_output) = pipe()?;
        let (errors, its_errors) = pipe()?;
        // Only this end: the other program waits when the pipe is full, so that its last words are not lost.
        if unsafe { fcntl(errors.as_raw_fd(), F_SETFL, O_NONBLOCK) } < 0 {
            return Err(io::Error::new(
                io::ErrorKind::Other,
                "a pipe cannot be read without waiting",
            ));
        }
        // Whoever started this program may have left files open, even a terminal.
        #[cfg(target_os = "linux")]
        check(unsafe { syscall(SYS_close_range, 3u32, u32::MAX, CLOSE_RANGE_CLOEXEC) as i32 })?;
        #[cfg(target_os = "macos")]
        let input = &independent(input)?;

        let files = [(input, 0), (&its_output, 1), (&its_errors, 2)];
        let id = unsafe {
            // Where it is ignored, a child that ends is gone at once, and its number with it.
            signal(SIGCHLD, SIG_DFL);
            let mut actions = std::mem::zeroed();
            checked(posix_spawn_file_actions_init(&mut actions))?;
            let mut attributes = std::mem::zeroed();
            let id = checked(posix_spawnattr_init(&mut attributes)).and_then(|()| {
                let id = spawned(
                    &program,
                    &arguments,
                    &environment,
                    files,
                    &mut actions,
                    &mut attributes,
                );
                posix_spawnattr_destroy(&mut attributes);
                id
            });
            posix_spawn_file_actions_destroy(&mut actions);
            id?
        };
        Ok((
            Child {
                id: Some(id),
                has_failed: false,
                errors,
            },
            output,
        ))
    }

    /// What it has written to standard error since the last call, as much as a pipe holds.
    pub fn log(&mut self) -> String {
        let mut bytes = vec![0; 1 << 16];
        let count = self.errors.read(&mut bytes).unwrap_or(0);
        String::from_utf8_lossy(&bytes[..count]).into_owned()
    }

    /// Whether it has ended. If so, nothing is left of it after this.
    pub fn has_ended(&mut self) -> bool {
        let Some(id) = self.id else {
            return true;
        };
        let mut about: siginfo_t = unsafe { std::mem::zeroed() };
        if unsafe { waitid(P_PID, id as _, &mut about, WEXITED | WNOHANG | WNOWAIT) } != 0 {
            if io::Error::last_os_error().raw_os_error() == Some(ECHILD) {
                self.id = None;
                self.has_failed = true;
            }
        } else if about.si_signo != 0 {
            self.end();
        }
        self.id.is_none()
    }

    /// Whether it ended by itself and said that something went wrong, or a signal ended it before `drop` did.
    pub fn has_failed(&self) -> bool {
        self.has_failed
    }

    /// One that has ended keeps its number, and that of its group, until it is waited for. So the signal can't reach others.
    fn end(&mut self) {
        let Some(id) = self.id.take() else {
            return;
        };
        let mut status = 0;
        let waited = unsafe {
            kill(-id, SIGKILL);
            loop {
                let result = waitpid(id, &mut status, 0);
                if result >= 0 || io::Error::last_os_error().kind() != io::ErrorKind::Interrupted {
                    break result;
                }
            }
        };
        self.has_failed = waited != id || status != 0;
    }
}

impl Drop for Child {
    fn drop(&mut self) {
        if !self.has_ended() {
            self.end();
        }
    }
}

/// Starts it with these files as those of these numbers. The caller has set up `actions` and `attributes`, and takes them down.
unsafe fn spawned(
    program: &CString,
    words: &[CString],
    environment: &[CString],
    files: [(&File, c_int); 3],
    actions: &mut posix_spawn_file_actions_t,
    attributes: &mut posix_spawnattr_t,
) -> io::Result<c_int> {
    // This program ignores SIGPIPE, and blocks the signals that it waits for. Another one would inherit both.
    let (mut broken_pipe, mut empty): (sigset_t, sigset_t) = unsafe { std::mem::zeroed() };
    unsafe {
        sigemptyset(&mut empty);
        sigemptyset(&mut broken_pipe);
        sigaddset(&mut broken_pipe, SIGPIPE);
    }
    #[cfg(target_os = "linux")]
    let session = POSIX_SPAWN_SETSID;
    #[cfg(target_os = "macos")]
    let session = POSIX_SPAWN_CLOEXEC_DEFAULT | 0x0400; // POSIX_SPAWN_SETSID in spawn.h
    let mut id = 0;
    unsafe {
        for (file, number) in files {
            checked(posix_spawn_file_actions_adddup2(
                actions,
                file.as_raw_fd(),
                number,
            ))?;
        }
        checked(posix_spawnattr_setsigdefault(attributes, &broken_pipe))?;
        checked(posix_spawnattr_setsigmask(attributes, &empty))?;
        checked(posix_spawnattr_setflags(
            attributes,
            (POSIX_SPAWN_SETSIGDEF | POSIX_SPAWN_SETSIGMASK | session) as _,
        ))?;
        let (words, environment) = (pointers(words), pointers(environment));
        checked(posix_spawnp(
            &mut id,
            program.as_ptr(),
            actions,
            attributes,
            words.as_ptr(),
            environment.as_ptr(),
        ))?;
    }
    Ok(id)
}

/// These functions of C give the number of an error, and 0 for none.
fn checked(answer: c_int) -> io::Result<()> {
    if answer == 0 {
        Ok(())
    } else {
        Err(io::Error::from_raw_os_error(answer))
    }
}

/// The list as C reads it: a null after the last.
fn pointers(words: &[CString]) -> Vec<*mut c_char> {
    words
        .iter()
        .map(|word| word.as_ptr().cast_mut())
        .chain([ptr::null_mut()])
        .collect()
}
