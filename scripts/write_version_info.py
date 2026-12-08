"""Gera o recurso VERSIONINFO usado pelo PyInstaller no executável Windows."""

from __future__ import annotations

import re
import sys
from pathlib import Path

_VERSION_RE = re.compile(
    r"^v?(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)"
    r"(?:\.(0|[1-9]\d*))?(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?$"
)


def generate_version_info(version: str) -> str:
    """Gera um recurso VSVersionInfo; aceita versões semânticas com 3 ou 4 partes."""
    normalized = version.strip()
    match = _VERSION_RE.fullmatch(normalized)
    if not match:
        raise ValueError(
            "Versão inválida. Use, por exemplo, 1.2.3, 1.2.3.4 ou v1.2.3-rc.1."
        )

    components = [int(value or 0) for value in match.groups()]
    if any(value > 65535 for value in components):
        raise ValueError("Cada componente numérico da versão deve ser menor ou igual a 65535.")

    display_version = normalized[1:] if normalized.startswith("v") else normalized
    numeric_version = tuple(components)
    return f"""VSVersionInfo(
  ffi=FixedFileInfo(
    filevers={numeric_version},
    prodvers={numeric_version},
    mask=0x3f,
    flags=0x0,
    OS=0x4,
    fileType=0x1,
    subtype=0x0,
    date=(0, 0)
  ),
  kids=[
    StringFileInfo([
      StringTable(
        '040904B0',
        [
          StringStruct('CompanyName', 'CPD Magazan'),
          StringStruct('FileDescription', 'Sistema de Auditoria de Produtos'),
          StringStruct('FileVersion', '{display_version}'),
          StringStruct('InternalName', 'AuditoriaMagazan'),
          StringStruct('LegalCopyright', 'Copyright (c) 2026 CPD Magazan. Todos os direitos reservados.'),
          StringStruct('OriginalFilename', 'AuditoriaMagazan.exe'),
          StringStruct('ProductName', 'Auditoria Magazan'),
          StringStruct('ProductVersion', '{display_version}')
        ]
      )
    ]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
"""


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 2:
        print("Uso: python scripts/write_version_info.py <versao> <arquivo_saida>", file=sys.stderr)
        return 2

    try:
        content = generate_version_info(args[0])
    except ValueError as error:
        print(f"Erro: {error}", file=sys.stderr)
        return 2

    output = Path(args[1])
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(content, encoding="utf-8")
    print(f"Recurso de versão gerado: {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
