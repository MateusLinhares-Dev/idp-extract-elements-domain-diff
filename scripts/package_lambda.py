import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "build"
PACKAGE = BUILD / "lambda"
ZIP_PATH = BUILD / "lambda.zip"
DEV_ONLY = {"pytest", "taskipy", "iniconfig", "pluggy", "mslex", "psutil", "tomli", "pip", "setuptools", "wheel"}


def main() -> None:
    frozen = subprocess.run(
        [sys.executable, "-m", "pip", "freeze", "--exclude-editable"], check=True, capture_output=True, text=True
    ).stdout.splitlines()
    requirements = [line for line in frozen if line and line.split("==")[0].lower() not in DEV_ONLY]
    (BUILD).mkdir(exist_ok=True)
    (BUILD / "requirements.txt").write_text("\n".join(requirements) + "\n")

    shutil.rmtree(PACKAGE, ignore_errors=True)
    subprocess.run(
        [
            sys.executable, "-m", "pip", "install", "--quiet", "--no-deps",
            "--target", str(PACKAGE),
            "--platform", "manylinux2014_x86_64", "--platform", "manylinux_2_28_x86_64",
            "--implementation", "cp", "--python-version", "3.14", "--only-binary=:all:",
            "-r", str(BUILD / "requirements.txt"),
        ],
        check=True,
    )
    shutil.copytree(
        ROOT / "src",
        PACKAGE / "src",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )

    ZIP_PATH.unlink(missing_ok=True)
    with zipfile.ZipFile(ZIP_PATH, "w", zipfile.ZIP_DEFLATED) as archive:
        for file in sorted(PACKAGE.rglob("*")):
            if file.is_file() and "__pycache__" not in file.parts:
                archive.write(file, file.relative_to(PACKAGE))
    size_mb = ZIP_PATH.stat().st_size / 1024 / 1024
    print(f"{ZIP_PATH.relative_to(ROOT)} gerado ({size_mb:.1f} MB)")


if __name__ == "__main__":
    main()
