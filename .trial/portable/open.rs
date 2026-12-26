// Exercise the actual open, bypassing the walker's earlier metadata check.
#[path = "../src/input.rs"]
mod input;

#[test]
fn final_link_is_refused_at_open() {
    let dir = std::env::temp_dir().join(format!("runewarn-open-{}", std::process::id()));
    std::fs::create_dir(&dir).unwrap();
    let regular = dir.join("text");
    let link = dir.join("link");
    std::fs::write(&regular, b"abc").unwrap();
    std::os::unix::fs::symlink(&regular, &link).unwrap();
    let value = input::read(&regular).unwrap();
    assert_eq!((value.bytes, value.declared, value.last), (b"abc".to_vec(), 3, 0));
    let refused = matches!(input::read(&link), Err("cannot open regular file"));
    std::fs::remove_file(link).unwrap();
    std::fs::remove_file(regular).unwrap();
    std::fs::remove_dir(dir).unwrap();
    assert!(refused);
}
