# Alertas de antivírus e análise de falso positivo

O nome de uma detecção varia conforme o fabricante e pode ser genérico ou
heurístico. Uma captura de tela ou um único nome de detecção não é suficiente
para concluir se um arquivo é malicioso ou se houve falso positivo.

## Procedimento recomendado

1. Baixe o pacote somente pela página oficial de Releases deste repositório.
2. Confira o SHA-256 do ZIP com o arquivo `SHA256SUMS.txt`.
3. Se disponível, confira a assinatura Authenticode do EXE. Uma assinatura
   válida identifica o certificado usado e detecta alterações posteriores à
   assinatura; não é uma garantia de ausência de malware.
4. Registre o nome completo da detecção, o fabricante, a versão do mecanismo,
   a data da detecção e o SHA-256 do arquivo sinalizado.
5. Envie o arquivo original, sem recomprimir, renomear, modificar ou assinar
   novamente, ao canal oficial de análise de falso positivo do fabricante.
6. Informe o link desta origem de código e explique como o aplicativo é
   compilado. Aguarde o resultado do fabricante antes de distribuir novamente.

Não desative a proteção em tempo real, não crie exclusões globais e não use
compactadores, criptografia, ofuscação ou alterações destinadas a ocultar o
comportamento do executável. A alternativa correta é investigar a causa,
fornecer a origem verificável e solicitar análise ao fornecedor.

## Build reproduzível e limites da verificação

O workflow automatizado executa os testes, compila o projeto no modo
`onedir`, publica um ZIP e calcula seu SHA-256. O hash permite confirmar que
o arquivo recebido é idêntico ao arquivo referenciado; sozinho, não autentica
o publicador.

A assinatura Authenticode é opcional e requer um certificado válido. Sem os
secrets de assinatura, o workflow publica um pacote não assinado e informa
isso no log. A execução dos testes e a compilação bem-sucedida não equivalem
a uma auditoria de segurança completa nem a uma declaração de que todos os
antivírus considerarão o arquivo seguro.
