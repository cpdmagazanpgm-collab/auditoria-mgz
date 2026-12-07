# Auditoria Magazan

Aplicativo Windows para bipagem de produtos e conferência com o banco RMS.
A versão atual usa Python e Tkinter; o computador que apenas executa o
aplicativo não precisa ter Python instalado.

## Baixar e executar no Windows

O GitHub Actions compila o aplicativo para Windows. Depois que a execução
**Build Windows app** terminar com sucesso:

1. Abra a aba **Actions** do repositório e selecione a execução mais recente.
2. Na seção **Artifacts**, baixe `AuditoriaMagazan-Windows`.
3. Extraia o artefato e, dentro dele, `AuditoriaMagazan-Windows.zip`.
4. Execute `AuditoriaMagazan.exe` na pasta `AuditoriaMagazan`.

Para distribuir, prefira o `AuditoriaMagazan-Windows.zip` da aba **Releases**.

O artefato fica disponível por 30 dias. Não mova arquivos internos para fora
da pasta extraída. Na primeira execução, abra **CONFIGURAÇÕES**, selecione o
arquivo `.txt` do banco de produtos e salve.

## Gerar o executável localmente

Com Python 3.11 ou superior instalado, abra o PowerShell na pasta do projeto:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements-build.txt
.\scripts\build_windows.bat
```

O script `scripts\build_windows.bat` também cria `.venv` automaticamente se
ela ainda não existir e instala as dependências dentro dela. O executável será
gerado em `dist\AuditoriaMagazan\AuditoriaMagazan.exe`. Para distribuir, compacte
a pasta `dist\AuditoriaMagazan` inteira.

## Banco de produtos

O arquivo TXT deve ter uma linha por produto. Os campos são separados por `|`
e seguem a ordem EAN, código, descrição e quantidade:

```text
EAN|Código|Descrição|Quantidade
7891529286357|3467797-6|KIT REL ACO ANALOG FEM LINCE DOUR|1,000
```

O aplicativo também aceita arquivos RMS com campos vazios, tabulações,
ponto e vírgula e quantidades com vírgula decimal.

## Recursos

- Bipagem individual ou de vários códigos colados, com busca e ajuste de quantidade.
- Conferência com classificação **OK**, **FALTA**, **SOBRA** e **NÃO BIPADO**.
- Consulta, inclusão, edição e exclusão de produtos do banco.
- Filtros e pesquisa no relatório; exportação em PDF, CSV ou TXT e impressão.
- Desfazer/refazer as últimas ações (`Ctrl+Z` / `Ctrl+Y`).
- Atalhos de pesquisa: `Ctrl+F` para pesquisar e `Esc` para limpar.
- Na coleta, dois cliques em um item alteram a quantidade.

Configurações, bipagens e relatório ficam em
`%USERPROFILE%\.auditoria_magazan\` no computador local. Esses dados não são
incluídos no repositório.

Se o caminho do banco salvo vier de outro computador ou não existir, o programa
abrirá **CONFIGURAÇÕES** para selecionar o arquivo TXT disponível neste
computador.

Se o antivírus detectar o executável como ameaça, não desative a proteção:
confira a origem do arquivo, envie-o para reanálise ao fabricante do antivírus
e peça a liberação ao administrador.

## Organização do projeto

- `src\`: código-fonte Python.
- `tests\`: testes automatizados.
- `scripts\`: scripts locais de build.
- `.github\workflows\`: build automático do executável.
- `docs\`: documentação complementar.
- `legacy\electron-runtime\`: código-fonte antigo do Electron e, quando
  presentes, binários locais ignorados pelo Git.
