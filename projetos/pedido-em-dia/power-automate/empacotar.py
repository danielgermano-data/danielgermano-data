"""Recria o pacote a partir de arquivos inspecionáveis, sem dados do tenant."""

from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

here = Path(__file__).resolve().parent
if __name__ == "__main__":
    with ZipFile(here / "pedido-em-dia.zip", "w") as archive:
        for path in sorted((here / "fonte").rglob("*.json")):
            name = path.relative_to(here / "fonte").as_posix()
            archive.writestr(
                ZipInfo(name), path.read_bytes(), compress_type=ZIP_DEFLATED
            )
