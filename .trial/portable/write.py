"""Force a real failed write in each of the three original programs."""
import json
import os
from pathlib import Path
import platform
import subprocess
import sys

operation, app, engine, folder = sys.argv[1:]
command = [Path(engine).resolve()]
data = b""
if app == "claimloss":
    command.extend(["--inventory", "examples/monitoring.json", "", "namespace/monitoring"])
elif app == "keepmounts":
    command.append("metadata")
    data = b"{}"
elif app == "runewarn":
    command.append("--version")
else:
    raise ValueError(app)
for mode in ["pipe", "full"] if sys.platform == "linux" else ["pipe"]:
    if mode == "pipe":
        r, sink = os.pipe()
        os.close(r)
    else:
        sink = os.open("/dev/full", os.O_WRONLY)
    try:
        p = subprocess.run(command, input=data, stdout=sink, stderr=subprocess.PIPE, timeout=10)
    finally:
        os.close(sink)
    observed = [p.returncode, p.stderr.hex()]
    path = Path(folder) / (app + "." + mode)
    print(app, mode, p.returncode, p.stderr, flush=True)
    if operation == "record":
        if (sys.platform, platform.machine()) != ("linux", "x86_64"):
            raise ValueError("record only on x86-64 Linux")
        if p.returncode != {"runewarn": 2, "claimloss": 3, "keepmounts": -4}[app]:
            raise ValueError("did not reach expected write failure")
        path.write_text(json.dumps(observed) + "\n")
    elif operation != "compare" or observed != json.loads(path.read_bytes()):
        raise ValueError("different write failure")
