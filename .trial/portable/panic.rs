// Match the Rattle panic format on the supported Unix targets.
fn install_panic_hook() {
    std::panic::set_hook(Box::new(|info| {
        use std::io::Write;
        let message = info.payload_as_str().unwrap_or("Box<dyn Any>");
        let text = if let Some(error) = message.strip_prefix("failed printing to stdout: ") {
            match error.split(" (os error ").next().unwrap_or("") {
                "No space left on device" => "failed printing to stdout: No space left on device",
                "Broken pipe" => "failed printing to stdout: Broken pipe",
                "Input/output error" => "failed printing to stdout: Input/output error",
                "Resource temporarily unavailable" => "failed printing to stdout: Resource temporarily unavailable",
                _ => "failed printing to stdout",
            }
        } else if message.starts_with("failed printing to stderr: ") {
            "failed printing to stderr"
        } else {
            message
        };
        let mut stderr = std::io::stderr().lock();
        // Rattle shows locations in unconfined Rust, but omits them in
        // confined code and for the standard library's own write failure.
        let source = info.location().and_then(|at| {
            original(at.file(), at.line()).map(|(path, line)| (path, line, at.column()))
        });
        if let Some((file, line, col)) = source.filter(|_| !message.starts_with("failed printing to std")) {
            let _ = writeln!(stderr, "panicked at {file}:{line}:{col}:\n{text}");
        } else {
            let _ = writeln!(stderr, "panicked: {text}");
        }
        drop(stderr);
        unsafe extern "C" { fn raise(sig: i32) -> i32; }
        // SAFETY: raise takes one integer. SIGILL is 4 on Linux and Darwin.
        unsafe { raise(4); }
        std::process::exit(132);
    }));
}
