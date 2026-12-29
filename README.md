# Auditoria Magazan

Aplicativo Windows para bipagem de produtos e conferência com o banco RMS.
A versão atual usa Python e Tkinter; o computador que apenas executa o
aplicativo não precisa ter Python instalado.
O instalador também inclui as bibliotecas necessárias para gerar e imprimir
relatórios PDF; não é preciso instalar componentes adicionais.

## Instalar no Windows

A distribuição oficial é publicada em **GitHub Releases**:

1. Abra [Releases](https://github.com/cpdmagazanpgm-collab/auditoria-mgz/releases).
2. Baixe `AuditoriaMagazan-Setup.exe` e `SHA256SUMS.txt`.
3. (Recomendado) Compare o SHA-256 do instalador com o valor publicado em
   `SHA256SUMS.txt`.
4. Execute o instalador. Ele instala somente para o usuário atual, sem exigir
   privilégios de administrador.
5. Conclua o assistente e use o atalho do menu Iniciar ou da área de trabalho.

O instalador coloca o programa em
`%LOCALAPPDATA%\Programs\CPD Magazan\Auditoria Magazan`, registra o
desinstalador do Windows e oferece a criação de atalho na área de trabalho.
O aplicativo pode ser iniciado ao final da instalação.

**Desinstalação:** use Aplicativos instalados do Windows ou o desinstalador.
A desinstalação remove os arquivos do programa, mas preserva configurações,
bipagens, relatórios e banco local em
`%USERPROFILE%\.auditoria_magazan\`. Faça cópia de segurança desses dados
antes de limpar o perfil do usuário.

## Versão portátil

Também é publicado `AuditoriaMagazan-Windows.zip`:

1. Baixe o ZIP e extraia a pasta inteira.
2. Execute `AuditoriaMagazan.exe` de dentro da pasta `AuditoriaMagazan`.
3. Não mova nem apague arquivos internos da pasta extraída.

A versão portátil não instala atalhos nem registra um desinstalador.

## Verificação de integridade

Cada Release inclui `SHA256SUMS.txt`, com hashes do instalador, do ZIP
portátil e do executável principal. Para verificar o instalador no PowerShell:

```powershell
Get-FileHash .\AuditoriaMagazan-Setup.exe -Algorithm SHA256
```

Para verificar o ZIP portátil:

```powershell
Get-FileHash .\AuditoriaMagazan-Windows.zip -Algorithm SHA256
```

Compare os resultados com as linhas correspondentes em `SHA256SUMS.txt`.
O hash confirma que o arquivo recebido corresponde ao valor publicado; não
substitui uma assinatura digital nem autentica sozinho o publicador.

## Assinatura digital Authenticode

O workflow assina o executável e o instalador quando os dois GitHub Actions
Secrets abaixo estão configurados com um certificado de assinatura de código
válido (arquivo PFX com chave privada):

- `WINDOWS_CERTIFICATE_BASE64`: conteúdo do PFX codificado em Base64.
- `WINDOWS_CERTIFICATE_PASSWORD`: senha do PFX.

No PowerShell local, o Base64 pode ser obtido com:

```powershell
[Convert]::ToBase64String([IO.File]::ReadAllBytes("C:\caminho\certificado.pfx"))
```

Cadastre os dados diretamente como Secrets no GitHub. Não coloque o PFX ou
sua senha no código, em arquivos do repositório, em logs ou em mensagens.
Sem os dois Secrets, o build continua, mas os arquivos são publicados sem
assinatura digital.

Para conferir a assinatura de um arquivo no Windows:

```powershell
Get-AuthenticodeSignature .\AuditoriaMagazan-Setup.exe | Format-List Status,StatusMessage,SignerCertificate
```

## Alertas de antivírus

Uma detecção heurística ou genérica, isoladamente, não prova que um arquivo
seja malware nem comprova um falso positivo. Não desative o antivírus nem
crie uma exclusão ampla para executar o aplicativo.

Baixe somente a distribuição publicada neste repositório, confira a origem,
a assinatura e o hash e, se um produto de segurança sinalizar o arquivo,
registre o nome completo da detecção e envie o mesmo arquivo, sem
modificações, ao canal oficial de análise de falso positivo do fabricante.
Consulte [`docs/ANTIVIRUS.md`](docs/ANTIVIRUS.md).

## Gerar os arquivos localmente

Requisitos: Python 3.11 ou superior e Inno Setup 6 instalados no Windows.

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements-build.txt
.\scripts\build_windows.bat
```

O script gera:

- `dist\AuditoriaMagazan-Setup.exe`: instalador.
- `dist\AuditoriaMagazan-Windows.zip`: versão portátil.
- `dist\SHA256SUMS.txt`: hashes SHA-256 do instalador, ZIP e EXE.

Para informar a versão, defina `APP_VERSION` antes da compilação, por
exemplo `$env:APP_VERSION = "1.2.3"`. Em builds de tags `v*`, o workflow
usa automaticamente a versão da tag.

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
- Filtros e pesquisa no relatório; exportação em PDF colorido por status, CSV ou TXT e impressão.
- Desfazer/refazer as últimas ações (`Ctrl+Z` / `Ctrl+Y`).
- Atalhos de pesquisa: `Ctrl+F` para pesquisar e `Esc` para limpar.
- Na coleta, dois cliques em um item alteram a quantidade.

Na primeira execução, abra **CONFIGURAÇÕES**, selecione o arquivo `.txt`
do banco de produtos e salve. Configurações, bipagens e relatórios ficam em
`%USERPROFILE%\.auditoria_magazan\`. Se o banco salvo não existir neste
computador, o programa abrirá **CONFIGURAÇÕES** para selecionar o TXT atual.

## Licença e dependências

O código-fonte deste projeto é disponibilizado sob os termos proprietários
descritos em [LICENSE](LICENSE). Isso não altera as licenças de Python,
PyInstaller, ReportLab, Inno Setup ou de outras dependências de terceiros,
que continuam regidas por seus respectivos titulares e termos. Consulte os
avisos de cada dependência antes de redistribuir o aplicativo.

## Organização do projeto

- `src\`: código-fonte Python.
- `tests\`: testes automatizados.
- `scripts\`: geração de metadados e scripts de build, assinatura e pacote.
- `packaging\`: script do instalador Inno Setup.
- `.github\workflows\`: build automático e publicação de Releases.
- `docs\`: documentação complementar.
- `legacy\electron-runtime\`: código-fonte antigo do Electron; arquivos
  binários locais são ignorados pelo Git.
