// Unix boundary for the optional builds. The application is single threaded.
use libc::{self as c, c_int};
use std::fs::File;
use std::io;
use std::os::fd::{AsFd, AsRawFd, FromRawFd, IntoRawFd};
use std::sync::atomic::{AtomicI32, Ordering::SeqCst};

pub type Settings = c::termios;
pub const EAGAIN: isize = -(c::EAGAIN as isize);
pub const EINTR: isize = -(c::EINTR as isize);

pub fn check(n: c_int) -> io::Result<()> {
    if n < 0 {
        Err(io::Error::last_os_error())
    } else {
        Ok(())
    }
}

fn result(n: isize) -> isize {
    if n < 0 {
        -(io::Error::last_os_error().raw_os_error().unwrap() as isize)
    } else {
        n
    }
}

pub fn stdin_file() -> File {
    io::stdin()
        .as_fd()
        .try_clone_to_owned()
        .expect("duplicate stdin")
        .into()
}

pub fn read(fd: u32, out: &mut [u8]) -> isize {
    unsafe { result(c::read(fd as _, out.as_mut_ptr().cast(), out.len())) }
}

pub fn write(fd: u32, data: &[u8]) -> isize {
    unsafe { result(c::write(fd as _, data.as_ptr().cast(), data.len())) }
}

pub fn size(fd: u32, bytes: &mut [u8; 8]) -> i32 {
    unsafe {
        let mut w: c::winsize = std::mem::zeroed();
        let n = c::ioctl(fd as _, c::TIOCGWINSZ, &mut w);
        for (pair, value) in
            bytes
                .chunks_exact_mut(2)
                .zip([w.ws_row, w.ws_col, w.ws_xpixel, w.ws_ypixel])
        {
            pair.copy_from_slice(&value.to_le_bytes());
        }
        n
    }
}

pub fn poll(bytes: &mut [u8], count: u32, millis: u32) -> i32 {
    let mut fds: Vec<_> = bytes
        .chunks_exact(8)
        .map(|row| c::pollfd {
            fd: i32::from_le_bytes(row[..4].try_into().unwrap()),
            events: row[4] as _,
            revents: 0,
        })
        .collect();
    assert_eq!(fds.len(), count as usize);
    let n = unsafe {
        c::poll(
            fds.as_mut_ptr(),
            fds.len() as _,
            millis.min(i32::MAX as u32) as _,
        )
    };
    for (row, fd) in bytes.chunks_exact_mut(8).zip(fds) {
        row[6] = fd.revents as u8;
    }
    n
}

pub fn opened(fd: i32) -> io::Result<u32> {
    // Reopen the actual tty. O_NONBLOCK on a dup would affect the shell.
    let mut path = [0; 1024];
    let flags = c::O_RDWR | c::O_CLOEXEC | c::O_NOCTTY | c::O_NONBLOCK;
    unsafe {
        if c::ttyname_r(fd, path.as_mut_ptr(), path.len()) == 0 {
            let n = c::open(path.as_ptr(), flags);
            if n >= 0 {
                return Ok(n as u32);
            }
        }
        let n = c::open(c"/dev/tty".as_ptr(), flags);
        check(n)?;
        Ok(n as u32)
    }
}

pub fn settings(fd: u32, shared: bool) -> io::Result<(Settings, Settings)> {
    let mut before: Settings = unsafe { std::mem::zeroed() };
    check(unsafe { c::tcgetattr(fd as _, &mut before) })?;
    let keys = c::ECHO | c::ICANON | c::ISIG;
    let input = c::ICRNL | c::IXON;
    if shared
        && before.c_lflag & (c::ICANON | c::IEXTEN | c::ISIG) == c::ISIG
        && before.c_iflag & c::ICRNL == 0
    {
        before.c_iflag |= input;
        before.c_lflag |= keys | c::IEXTEN;
    }
    let mut raw = before;
    raw.c_iflag &= !input;
    raw.c_lflag &= !keys;
    raw.c_cc[c::VMIN] = 0;
    raw.c_cc[c::VTIME] = 0;
    Ok((before, raw))
}

pub fn set(fd: u32, settings: &Settings) -> io::Result<()> {
    check(unsafe { c::tcsetattr(fd as _, c::TCSANOW, settings) })
}

pub fn flush(fd: u32, queue: i32) -> i32 {
    unsafe { c::tcflush(fd as _, queue) }
}

// Rust opens /dev/null for missing standard streams before main. Remember
// a missing stdout first so a lost frame cannot be reported as success.
static OUTPUT: AtomicI32 = AtomicI32::new(-1);
#[used]
#[cfg_attr(target_os = "linux", unsafe(link_section = ".init_array"))]
#[cfg_attr(target_os = "macos", unsafe(link_section = "__DATA,__mod_init_func"))]
static BEFORE_MAIN: extern "C" fn() = {
    extern "C" fn observe() {
        OUTPUT.store(unsafe { c::fcntl(1, c::F_GETFD) }, SeqCst);
    }
    observe
};

pub fn fill_streams() -> io::Result<()> {
    if OUTPUT.load(SeqCst) < 0 {
        return Err(io::Error::other("standard output is closed"));
    }
    Ok(())
}

pub fn pipe() -> io::Result<(File, File)> {
    let mut fds = [-1; 2];
    unsafe {
        check(c::pipe(fds.as_mut_ptr()))?;
        let pair = (File::from_raw_fd(fds[0]), File::from_raw_fd(fds[1]));
        for fd in fds {
            check(c::fcntl(fd, c::F_SETFD, c::FD_CLOEXEC))?;
        }
        Ok(pair)
    }
}

#[derive(Clone, Copy, PartialEq, Eq)]
#[repr(i32)]
pub enum Signal {
    Hangup = c::SIGHUP,
    Interrupt = c::SIGINT,
    Quit = c::SIGQUIT,
    Terminate = c::SIGTERM,
    WindowChange = c::SIGWINCH,
}

impl Signal {
    pub fn number(self) -> i32 {
        self as i32
    }
}

// Process lifetime pipe. Signals are installed before the first decoder
// and reused by Session. A full pipe must not hide a request to leave.
static READER: AtomicI32 = AtomicI32::new(-1);
static WRITER: AtomicI32 = AtomicI32::new(-1);
static LEAVE: AtomicI32 = AtomicI32::new(0);

extern "C" fn wake(sig: i32) {
    unsafe {
        #[cfg(target_os = "linux")]
        let err = c::__errno_location();
        #[cfg(target_os = "macos")]
        let err = c::__error();
        let saved = *err;
        if sig != c::SIGWINCH {
            LEAVE.store(sig, SeqCst);
        }
        c::write(WRITER.load(SeqCst), b"x".as_ptr().cast(), 1);
        *err = saved;
    }
}

pub struct Signals(i32);
impl AsRawFd for Signals {
    fn as_raw_fd(&self) -> i32 {
        self.0
    }
}
impl Signals {
    pub fn new(list: &[Signal]) -> io::Result<Self> {
        if READER.load(SeqCst) < 0 {
            let (r, w) = pipe()?;
            unsafe {
                check(c::fcntl(w.as_raw_fd(), c::F_SETFL, c::O_NONBLOCK))?;
                WRITER.store(w.into_raw_fd(), SeqCst);
                for sig in list {
                    if c::signal(sig.number(), wake as *const () as usize) == c::SIG_ERR {
                        return Err(io::Error::last_os_error());
                    }
                }
            }
            READER.store(r.into_raw_fd(), SeqCst);
        }
        Ok(Self(READER.load(SeqCst)))
    }
    pub fn wait(&self) -> io::Result<Signal> {
        if read(self.0 as u32, &mut [0; 128]) <= 0 {
            return Err(io::Error::last_os_error());
        }
        Ok(match LEAVE.swap(0, SeqCst) {
            c::SIGHUP => Signal::Hangup,
            c::SIGINT => Signal::Interrupt,
            c::SIGQUIT => Signal::Quit,
            c::SIGTERM => Signal::Terminate,
            _ => Signal::WindowChange,
        })
    }
}

// SIGKILL cannot run Drop. Fork before raw mode. EOF without a completion
// byte means the viewer died. Never call Rust allocation or exit handlers
// in the child. Keep only the private tty and the read end.
pub struct Rescue {
    id: i32,
    done: File,
}
// The shell may already have resumed line editing. Leave its input and
// settings alone unless the tty still has this viewer's raw mode.
fn viewer_mode(fd: c_int) -> bool {
    unsafe {
        let mut current: Settings = std::mem::zeroed();
        c::tcgetattr(fd, &mut current) == 0
            && current.c_lflag & (c::ECHO | c::ICANON | c::ISIG) == 0
            && current.c_iflag & (c::ICRNL | c::IXON) == 0
            && current.c_cc[c::VMIN] == 0
            && current.c_cc[c::VTIME] == 0
    }
}

impl Rescue {
    pub fn start(tty: u32, before: Settings) -> io::Result<Self> {
        let (r, done) = pipe()?;
        let fd = r.as_raw_fd();
        unsafe {
            c::signal(c::SIGCHLD, c::SIG_DFL);
            let limit = c::sysconf(c::_SC_OPEN_MAX).max(1024) as i32;
            let id = c::fork();
            check(id)?;
            if id == 0 {
                for sig in [
                    c::SIGHUP,
                    c::SIGINT,
                    c::SIGQUIT,
                    c::SIGTERM,
                    c::SIGTTOU,
                    c::SIGWINCH,
                ] {
                    c::signal(sig, c::SIG_IGN);
                }
                if c::dup2(fd, 0) < 0 || c::dup2(tty as _, 1) < 0 {
                    c::_exit(1);
                }
                #[cfg(target_os = "linux")]
                let closed = c::syscall(c::SYS_close_range, 2u32, u32::MAX, 0u32) == 0;
                #[cfg(target_os = "macos")]
                let closed = false;
                if !closed {
                    for n in 2..limit {
                        c::close(n);
                    }
                }
                let mut byte = 0u8;
                if c::read(0, (&mut byte as *mut u8).cast(), 1) == 0 {
                    let reset =
                        b"\x1b\\\x1b[?1006l\x1b[?1002l\x1b[?2026l\x1b[0m\x1b[?25h\x1b[?1049l";
                    if viewer_mode(1) {
                        c::tcflush(1, c::TCIOFLUSH);
                        if viewer_mode(1) {
                            c::tcsetattr(1, c::TCSANOW, &before);
                        }
                    }
                    // A simultaneous shell prompt can briefly hold the
                    // nonblocking tty. Bound the wait even if nobody reads.
                    let pause = c::timespec {
                        tv_sec: 0,
                        tv_nsec: 1_000_000,
                    };
                    let mut offset = 0;
                    for _ in 0..32 {
                        let n = write(1, &reset[offset..]);
                        if n > 0 {
                            offset += n as usize;
                            if offset == reset.len() {
                                break;
                            }
                        } else if n == EAGAIN || n == EINTR {
                            c::nanosleep(&pause, std::ptr::null_mut());
                        } else {
                            break;
                        }
                    }
                }
                c::_exit(0);
            }
            Ok(Self { id, done })
        }
    }
}

impl Drop for Rescue {
    fn drop(&mut self) {
        write(self.done.as_raw_fd() as u32, b"q");
        unsafe {
            while c::waitpid(self.id, std::ptr::null_mut(), 0) < 0
                && io::Error::last_os_error().kind() == io::ErrorKind::Interrupted
            {}
        }
    }
}
