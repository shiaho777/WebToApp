import os
from pathlib import Path
import subprocess


def build():
    engine = Path(__file__).resolve().parents[1] / "engine"
    output = engine / "_cloud_clients"
    output.mkdir(exist_ok=True)
    for platform, arch in (
        ("windows", "amd64"),
        ("linux", "amd64"),
        ("linux", "arm64"),
    ):
        filename = platform + "-" + arch + (".exe" if platform == "windows" else "")
        flags = "-s -w" + (" -H=windowsgui" if platform == "windows" else "")
        subprocess.run(
            [
                "go",
                "build",
                "-trimpath",
                "-ldflags",
                flags,
                "-o",
                str(output / filename),
                ".",
            ],
            cwd=engine / "managed_desktop",
            check=True,
            env={
                **os.environ,
                "GO111MODULE": "off",
                "GOOS": platform,
                "GOARCH": arch,
                "CGO_ENABLED": "0",
            },
        )


if __name__ == "__main__":
    build()
