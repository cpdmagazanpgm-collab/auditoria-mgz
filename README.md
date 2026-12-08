# Auditoria Magazan

Aplicativo Windows para bipagem de produtos e conferência com o banco RMS.
A versão atual usa Python e Tkinter; o computador que apenas executa o
aplicativo não precisa ter Python instalado.

## Baixar e executar no Windows

A distribuição oficial é publicada em **GitHub Releases**:

1. Abra [Releases](https://github.com/cpdmagazanpgm-collab/auditoria-mgz/releases).
2. Baixe `AuditoriaMagazan-Windows.zip` e `SHA256SUMS.txt` da versão desejada.
3. (Recomendado) Compare o SHA-256 do ZIP com o valor publicado em
   `SHA256SUMS.txt`.
4. Extraia o ZIP inteiro. Não mova arquivos internos para fora da pasta
   `AuditoriaMagazan`.
5. Execute `AuditoriaMagazan.exe` dentro dessa pasta.

Na primeira execução, abra **CONFIGURAÇÕES**, selecione o arquivo `.txt`
do banco de produtos e salve. Configurações, bipagens e relatórios ficam em
`%USERPROFILE%\.auditoria_magazan\` no computador local.

O pacote usa o modo `onedir` do PyInstaller: o executável e suas dependências
ficam juntos na pasta extraída. Não execute o EXE isoladamente nem apague os
arquivos auxiliares.

## Assinatura digital e verificação

O workflow aceita assinatura Authenticode opcional. Para habilitá-la, o
responsável pelo repositório deve possuir um certificado de assinatura de
código válido (arquivo PFX com chave privada) emitido por uma autoridade
certificadora confiável e cadastrar estes **GitHub Actions Secrets** no
repositório:

- `WINDOWS_CERTIFICATE_BASE64`: conteúdo do PFX codificado em Base64.
- `WINDOWS_CERTIFICATE_PASSWORD`: senha do PFX.

No PowerShell local, o Base64 pode ser obtido com:

```powershell
[Convert]::ToBase64String([IO.File]::ReadAllBytes("C:\caminho\certificado.pfx"))
```

Cadastre o resultado diretamente como secret no GitHub; não o coloque no
código, em arquivos do repositório, em logs ou em mensagens. A senha também
deve ser cadastrada somente como secret. Não envie o PFX ao repositório.

Quando os dois secrets estão configurados, o workflow assina o executável
com SHA-256, aplica carimbo de tempo RFC 3161 e verifica a assinatura antes
de empacotar. **Sem certificado, o build continua funcionando, mas o EXE
permanece sem assinatura digital.** O SHA-256 publicado identifica o pacote,
mas não substitui uma assinatura digital nem prova por si só quem o criou.

Para conferir a assinatura de um executável no Windows:

```powershell
Get-AuthenticodeSignature .\AuditoriaMagazan.exe | Format-List Status,StatusMessage,SignerCertificate
```

Para conferir o hash do ZIP:

```powershell
Get-FileHash .\AuditoriaMagazan-Windows.zip -Algorithm SHA256
```

Depois de extrair o pacote, para conferir o hash do executável:

```powershell
Get-FileHash .\AuditoriaMagazan\AuditoriaMagazan.exe -Algorithm SHA256
```

Compare cada valor com a linha correspondente em `SHA256SUMS.txt`.

## Alertas de antivírus

Uma detecção heurística ou genérica, isoladamente, não prova que um arquivo
seja malware nem comprova um falso positivo. Não desative o antivírus nem
crie uma exclusão ampla para executar o aplicativo.

Baixe somente a distribuição publicada neste repositório, confira a origem e
o hash e, se um produto de segurança sinalizar o arquivo, registre o nome
completo da detecção e envie **o mesmo arquivo, sem modificações**, ao canal
oficial de análise de falso positivo do fabricante. Consulte
[`docs/ANTIVIRUS.md`](docs/ANTIVIRUS.md).

## Gerar o executável localmente

Com Python 3.11 ou superior instalado, abra o PowerShell na pasta do projeto:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements-build.txt
.\scripts\build_windows.bat
```

O script também cria a `.venv` quando necessário, executa a compilação no
modo `onedir` e gera:

- `dist\AuditoriaMagazan\AuditoriaMagazan.exe`
- `dist\AuditoriaMagazan-Windows.zip`
- `dist\SHA256SUMS.txt`

Para informar uma versão no recurso de metadados do Windows, defina
`APP_VERSION` antes da compilação, por exemplo
`$env:APP_VERSION = "1.2.3"`. Em builds de tags `v*`, o workflow usa
automaticamente a versão da tag.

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

Se o caminho do banco salvo vier de outro computador ou não existir, o programa
abrirá **CONFIGURAÇÕES** para selecionar o arquivo TXT disponível neste
computador.

## Licença e dependências

O código-fonte deste projeto é disponibilizado sob os termos proprietários
descritos em [LICENSE](LICENSE). Isso não altera as licenças de Python,
PyInstaller, ReportLab ou de outras dependências de terceiros, que continuam
regidas por seus respectivos titulares e termos. Consulte os avisos de cada
dependência antes de redistribuir o aplicativo.

## Organização do projeto

- `src\`: código-fonte Python.
- `tests\`: testes automatizados.
- `scripts\`: geração de metadados e scripts de build/empacotamento.
- `.github\workflows\`: build automático e publicação de Releases.
- `docs\`: documentação complementar.
- `legacy\electron-runtime\`: código-fonte antigo do Electron; arquivos
  binários locais são ignorados pelo Git.
