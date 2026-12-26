fn main() {
    let n = std::env::args().count() as u8;
    if n == 1 { println!("{}", 255u8 + n); }
    else if n == 2 { println!("{}", 1u8 - n); }
    else if n == 3 { println!("{}", 100u8 * n); }
    else if n == 4 { println!("{}", n / (n - 4)); }
    else { panic!("portable test"); }
}
