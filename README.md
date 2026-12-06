# Auditoria Magazan

Aplicativo para conferência de produtos da Loja 36 - Paragominas. Esta versão
é distribuída como um aplicativo Windows (`.exe`) e seus arquivos auxiliares.

## Executar em outro computador (Windows)

O executável e alguns arquivos auxiliares são armazenados no Git LFS. Por isso,
instale o Git e o Git LFS e clone o repositório pelos comandos abaixo. Não use
apenas **Code > Download ZIP**: o ZIP pode não conter os binários reais do LFS.

1. Abra o PowerShell e instale o Git e o Git LFS:

   ```powershell
   winget install --id Git.Git -e
   winget install --id GitHub.GitLFS -e
   ```

2. Feche e abra novamente o PowerShell. Configure o Git LFS e baixe o projeto:

   ```powershell
   git lfs install
   git clone https://github.com/cpdmagazanpgm-collab/auditoria-mgz.git
   Set-Location auditoria-mgz
   git lfs pull
   ```

3. Inicie o programa a partir da pasta clonada:

   ```powershell
   .\AuditoriaMagazan.exe
   ```

   Mantenha juntos o `.exe`, os arquivos auxiliares e as pastas `resources` e
   `locales`. Não copie nem mova somente o executável.

## Configuração inicial

Na primeira execução, abra **CONFIGURAÇÕES**, selecione o arquivo `.txt` do
banco de produtos, ajuste o nome da loja se necessário e salve.

O banco deve ter uma linha por produto, com os campos separados por `|`, na
ordem:

```text
EAN | Código | Descrição | Quantidade
```

Exemplo:

```text
7891529286357| |3467797-6| |KIT REL ACO ANALOG FEM LINCE DOUR| |    1,000
```

As configurações, bipagens e o último relatório ficam em
`%USERPROFILE%\.auditoria_magazan\` no computador onde o programa é executado.
Esses dados não são sincronizados pelo Git.

## Problemas comuns

- **O Git LFS não é reconhecido:** feche e reabra o terminal depois de instalar
  o Git LFS. Depois execute `git lfs install` e `git lfs pull` dentro da pasta
  clonada.
- **O executável não abre ou faltam arquivos:** confirme que clonou o
  repositório com Git LFS e que está iniciando o programa na pasta completa.
- **Aviso do Windows ou antivírus:** o executável pode ser sinalizado por não
  ter assinatura digital. Só permita a execução se confiar na origem do
  aplicativo.

Para mais detalhes sobre os recursos do aplicativo e atalhos, consulte
[LEIA-ME.txt](LEIA-ME.txt).
