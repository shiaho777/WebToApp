import io
import json
import tarfile
import zipfile
from pathlib import Path


def package(directory, platform, recipe, icon):
    binaries = Path(__file__).parent / "_cloud_clients"
    data = json.dumps(
        {
            "app": recipe["id"],
            "name": recipe["name"],
            "origin": recipe["managed_origin"],
            "version": recipe["android_version_code"],
        },
        ensure_ascii=False,
    ).encode()
    base = "WebToApp-" + recipe["id"] + "/"
    if platform == "windows":
        with zipfile.ZipFile(
            directory / "windows.zip", "w", zipfile.ZIP_DEFLATED
        ) as out:
            out.write(binaries / "windows-amd64.exe", base + "Open.exe")
            out.writestr(base + "app.json", data)
            if icon:
                out.writestr(base + "icon.png", icon)
        return
    launcher = b'#!/bin/sh\ncd "$(dirname "$0")" || exit 1\ncase "$(uname -m)" in x86_64) bin=linux-amd64;; aarch64|arm64) bin=linux-arm64;; *) exit 1;; esac\nexec "./$bin" "$@"\n'
    with tarfile.open(directory / "linux.tar.gz", "w:gz") as out:
        for name in ("linux-amd64", "linux-arm64"):
            out.add(binaries / name, base + name)
        for name, raw, mode in (
            ("app.json", data, 0o600),
            ("Open", launcher, 0o755),
            ("icon.png", icon, 0o644),
        ):
            if raw:
                info = tarfile.TarInfo(base + name)
                info.mode = mode
                info.size = len(raw)
                out.addfile(info, io.BytesIO(raw))
