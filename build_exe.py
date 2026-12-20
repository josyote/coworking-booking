"""Сборка автономного исполняемого файла CoworkingApp.exe (Flet + PyInstaller).

Запуск:
    python build_exe.py

Результат: dist/CoworkingApp.exe (Windows) или dist/CoworkingApp (Linux/macOS).
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def main() -> int:
    """Запускает flet pack для сборки одного исполняемого файла."""
    flet_bin = shutil.which("flet")
    if flet_bin is None:
        candidate = Path(sys.executable).parent / ("flet.exe" if os.name == "nt" else "flet")
        flet_bin = str(candidate) if candidate.exists() else None

    if flet_bin is None:
        print("Не найден CLI Flet. Установите зависимости: pip install -r requirements.txt")
        return 1

    command = [
        flet_bin,
        "pack",
        str(ROOT / "main.py"),
        "--name",
        "CoworkingApp",
        "--distpath",
        str(ROOT / "dist"),
        "--add-data",
        f"{ROOT / 'assets'}:assets",
        "-y",
    ]
    print("Команда сборки:", " ".join(command))
    result = subprocess.run(command, cwd=ROOT)
    if result.returncode != 0:
        print("Сборка завершилась с ошибкой.")
        return result.returncode

    executable = ROOT / "dist" / ("CoworkingApp.exe" if os.name == "nt" else "CoworkingApp")
    print("Готово:", executable)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
