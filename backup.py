"""Snapshot published seafood-market versions in the adjacent archive checkout."""
from pathlib import Path
import re
import shutil
import subprocess
import sys

ARCHIVE = Path(__file__).resolve().parent
WORKSPACE = ARCHIVE.parent
EXTENSIONS = {".blend", ".glb", ".html", ".js", ".mjs", ".py", ".png", ".jpg", ".txt", ".css", ".wav"}


def git(*args):
    subprocess.run(["git", *args], cwd=ARCHIVE, check=True)


def copy_file(entry, destination):
    if entry.suffix == ".py":
        source = entry.read_text()
        source = re.sub(r"Path\('/tmp/codex-remote-attachments/[^']+'\)",
                        "ROOT / 'reference-photos'", source)
        source = source.replace("Path('/tmp/sea-check')", "ROOT")
        destination.write_text(source)
    else:
        shutil.copyfile(entry, destination)


def snapshot(version):
    if not re.fullmatch(r"v[0-9]{2,}", version):
        raise ValueError(version)
    source = WORKSPACE / ("seafood-market-" + version)
    target = ARCHIVE / source.name
    if not (source / "Seafood.glb").is_file() or not any(source.glob("*.html")):
        raise ValueError("Missing scene or browser entry point: " + version)
    target.mkdir(exist_ok=True)
    for entry in sorted(source.iterdir()):
        if entry.is_symlink() or not entry.is_file() or entry.suffix.lower() not in EXTENSIONS:
            continue
        output = target / entry.name
        if output.exists() and output.read_bytes() == entry.read_bytes():
            continue
        copy_file(entry, output)
    git("add", "--", target.name)
    if subprocess.run(["git", "diff", "--cached", "--quiet", "--", target.name], cwd=ARCHIVE).returncode:
        git("commit", "-m", "Archive Seafood Market " + version, "--", target.name)
        if subprocess.run(["git", "rev-parse", "--verify", "--quiet", "refs/tags/" + version],
                          cwd=ARCHIVE, stdout=subprocess.DEVNULL).returncode:
            git("tag", version)


if __name__ == "__main__":
    for version in sys.argv[1:]:
        snapshot(version)
