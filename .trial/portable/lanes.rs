// Run against both Rattle's vector operations and the portable implementation.
fn main() {
    for offset in 0..32 {
        for same in 0..=32 {
            let mut data = [0u8; 128];
            for i in 0..32 {
                data[offset + i] = (i + 1) as u8;
                data[offset + i + 48] = if i == same { 255 } else { (i + 1) as u8 };
            }
            if offset >= 32 || data.len() < 128 { return; }
            let matched = bytes::match32(&data, offset, offset + 48);
            let first = bytes::load128(&data, offset + 48);
            bytes::copy32(&mut data, offset + 48, offset + 37);
            println!("{} {:?} {:?}", matched, first, &data[offset+37..offset+69]);
        }
    }
}
