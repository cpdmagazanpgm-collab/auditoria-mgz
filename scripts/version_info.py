"""Gera os dados de identificação que o Windows mostra em Propriedades > Detalhes.

Uso: python scripts/version_info.py v1.0.1
"""

import re
import sys
from pathlib import Path

TEMPLATE = """VSVersionInfo(
  ffi=FixedFileInfo(filevers={numbers}, prodvers={numbers}),
  kids=[
    StringFileInfo([StringTable('041604B0', [
      StringStruct('CompanyName', 'Magazan'),
      StringStruct('FileDescription', 'Auditoria Magazan - conferência de estoque'),
      StringStruct('FileVersion', '{text}'),
      StringStruct('InternalName', 'AuditoriaMagazan'),
      StringStruct('OriginalFilename', 'AuditoriaMagazan.exe'),
      StringStruct('ProductName', 'Auditoria Magazan'),
      StringStruct('ProductVersion', '{text}')])]),
    VarFileInfo([VarStruct('Translation', [1046, 1200])])
  ]
)
"""


def main() -> None:
    match = re.fullmatch(r"v(\d+)\.(\d+)\.(\d+)", sys.argv[1] if len(sys.argv) > 1 else "")
    parts = [int(part) for part in match.groups()] if match else [0, 0, 0]
    output = Path("build/version_info.txt")
    output.parent.mkdir(exist_ok=True)
    output.write_text(
        TEMPLATE.format(numbers=(*parts, 0), text=".".join(map(str, parts))), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
