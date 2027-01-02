import os
from pathlib import Path


def replace_file(file: Path, content: str) -> None:
    unfinished = file.with_name(f".{file.name}.tmp")
    unfinished.write_text(content, encoding="utf-8")
    os.replace(unfinished, file)
