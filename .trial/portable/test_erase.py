import importlib.util
from pathlib import Path
import unittest
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

spec = importlib.util.spec_from_file_location("erase", Path(__file__).with_name("erase.py"))
tool = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tool)


class Conversion(unittest.TestCase):
    def test_viewer(self):
        source = "struct Model { id: u32 }"
        name = "app/src/turntable.rt"
        for extra in ("unsafe fn f() {}", "impl Model for X {}", "struct SceneMesh {}"):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                tool.erase(source + extra, name, "turnabout")
        self.assertIn("struct SceneMesh", tool.erase(source, name, "turnabout"))

    def test_checker_switch(self):
        raw = 'fn main() { println!("git-verify-range {}", VERSION); }'
        def generate(code):
            return tool.adapt("program/src/main.rt", code, "git-verify-range")
        self.assertIn('Some(std::ffi::OsStr::new("--version"))', generate(raw))
        with self.assertRaises(ValueError):
            generate(raw.replace("VERSION", "OTHER"))

    def test_planted_constructs(self):
        for data in ["#[unproved]", "#![dialect(Other)]", "#[cfg(unix)]",
                     "panics_only_if { true }", "prove ! { x }", "ghost id: { X },",
                     "include!(\"extra.rs\");", "unsafe fn f() {}", "#[derive(Other)]",
                     "impl Model for Thing {}", "always io { x }", "asm!(\"nop\");"]:
            with self.subTest(data=data), self.assertRaises(ValueError):
                tool.erase(data)

    def test_trivia(self):
        data = '''/* /* } */
ghost { nested }
*/
const S: &str = r##"
ensures { "}" }
"##;
let c = b'}'; // ghost {
let s = "
#[total]
";
'''
        self.assertEqual(tool.erase(data), data)

    def test_contracts(self):
        data = '''#![targets("x86_64-linux")]
#![total]
ghost { from native.List use length };
#[derive(Clone, Drop, PartialEq)]
pub struct A;
fn f<'a>(x: &'a str)
    requires ok { true }
    ensures { record {
        x = "}" } /* } */ }
{
    prove! { ok };
    println!("{}", x);
}
'''
        got = tool.erase(data)
        self.assertIn("#[derive(Clone, PartialEq)]", got)
        self.assertEqual(got.count("\n"), data.count("\n"))
        self.assertIn('println!("{}", x);', got)
        self.assertNotRegex(got, 'requires|ensures|total|targets|ghost|prove!')

    def test_refusal(self):
        for data in ['ensures { x', 'ghost { x }; run();', 'unsafe { run() }',
                     'always io { x }', '#[unconfined]', '/* open', 'ghost x: { T }', '#![targets("i686-linux")]',
                     'let s = r#"unfinished";', 'let s = "unfinished;']:
            with self.subTest(data=data), self.assertRaises(ValueError):
                tool.erase(data)

    def test_guarded_edits(self):
        with self.assertRaises(ValueError):
            tool.adapt("cli/src/main.rt", "fn main() { env::try_args(); env::try_args(); }")
        with self.assertRaises(ValueError):
            tool.adapt("cli/src/input.rt", "use std::fs::logged::Reader;")

    def test_unrelated_code(self):
        data = "let x = a.wrapping_add(b);\nassert!(x < k);\n"
        self.assertEqual(tool.erase(data), data)


if __name__ == "__main__":
    unittest.main()
