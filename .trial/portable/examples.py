"""Recheck the two examples that need upstream public test files."""
import hashlib
from pathlib import Path
import subprocess
import tarfile

FOX = "https://raw.githubusercontent.com/fox-it/danderspritz-evtx/5e0adbee6d06bf640133815e8a21b37a371281d2/examples/"
SIGMA = "https://codeload.github.com/SigmaHQ/sigma/tar.gz/7e5653f"
EVTX = "https://github.com/BackendCat/evtx/releases/download/v0.1.0/evtx-0.1.0-linux-x86_64.tar.gz"


def fetch(url, digest, name):
    subprocess.run(["curl", "-qfsSL", "--retry", "3", url, "-o", name], check=True, timeout=150)
    if hashlib.sha256(Path(name).read_bytes()).hexdigest() != digest:
        raise ValueError(f"public sample changed: {name}")


def fox():
    for name, digest in [
        ("pre-Security.evtx", "e5271fb79a6ab748e958481f8f553eba81f2fb27faddc6dd9e099c416ea97456"),
        ("post-Security.evtx", "5d3114ed5407d73c09205c3e5603ff941fbc1153b8e4ae475de6c2f5a53970fc"),
    ]:
        fetch(FOX + name, digest, name)


def sigma(answers, record):
    # Only the x86 reference job runs the README's pinned evtx. Pass its
    # exact stdout to all four jobs. The rules stay in the temporary folder.
    fetch(SIGMA, "a1d853d6f269f0fdc5d5e3da054794c3cbd012f293e4d59b01b1b46febab9cf7", "sigma.tar.gz")
    with tarfile.open("sigma.tar.gz") as archive:
        for member in archive:
            if not member.isfile():
                continue
            name = Path(member.name).relative_to("sigma-7e5653f")
            if ".." in name.parts:
                raise ValueError(name)
            if name.parts[:2] == ("rules", "windows"):
                dest = Path("sigma") / name
            elif name.parent.name == "proc_creation_win_certutil_download" and name.suffix == ".evtx":
                dest = Path("Logs/Sysmon.evtx")
            else:
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            with dest.open("xb") as out:
                out.write(archive.extractfile(member).read())
    flat = answers / "sigma-hits.flat"
    if record:
        fetch(EVTX, "541631e6cfcaf3ea54085a32335e9dc4ceabe61c728f0dbaf69932efb1b79deb", "evtx.tar.gz")
        exe = Path("evtx").resolve()
        with tarfile.open("evtx.tar.gz") as archive:
            exe.write_bytes(archive.extractfile("evtx-0.1.0-linux-x86_64/evtx").read())
        exe.chmod(0o700)
        flat.write_bytes(subprocess.check_output([exe, "--flat", "Logs"], timeout=30))
    data = flat.read_bytes()
    if hashlib.sha256(data).hexdigest() != "0af91d91bab57c0074fcb1dcd03b63468f5ca8c45c6d35a0c9736ee1d7e8e00b":
        raise ValueError("the Sysmon example changed")
    return data
