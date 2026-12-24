# Forge Studio

**Um app para computador em que agentes de IA constroem o jogo com você:** cenas em 3D, personagens animados, sons, músicas, telas,
capas e vídeos. Você conversa, vê a cena mudar e decide sobre o que é arriscado.

[English below](#in-english)

## Baixar

1. Abra [a versão mais nova](https://github.com/Mickael-UXI/ForgeStudio/releases/latest) e baixe `ForgeStudio-Setup-X.Y.Z.exe`.
2. Abra o arquivo. Ele instala só para o seu usuário e não pede direitos de administrador. É para Windows 10 ou 11 de 64 bits.
3. Abra o **Forge Studio** no menu Iniciar. Ele constrói no [Blender](https://www.blender.org/download/) 4.2 ou mais novo, que é
   grátis; se você não tiver, o app oferece para instalar.
4. Em **Configurações, Contas**, conecte uma IA: seu plano do Claude ou do ChatGPT, uma chave de API, um serviço com plano grátis ou um
   modelo no seu computador.

**O arquivo não é assinado**, então o Windows pode mostrar "O Windows protegeu o computador". Antes de continuar, compare o arquivo com
`SHA256SUMS.txt`, que está na mesma página. No PowerShell:

```powershell
Get-FileHash .\ForgeStudio-Setup-X.Y.Z.exe
```

Se os números forem iguais, escolha **Mais informações** e **Executar assim mesmo**.

## Problemas e ideias

Escreva em [Issues](https://github.com/Mickael-UXI/ForgeStudio/issues). Em **Configurações, Ajuda e atualizações** o app tem um
relatório para copiar, sem mensagens, chaves ou nomes.

## Licença

Grátis para usar, e o que você cria é seu, para vender também. O app não é de código aberto e não pode ser repassado ou vendido:
compartilhe o endereço desta página. Os termos inteiros estão em [LICENSE](LICENSE).

---

## In English

A desktop app where AI agents build your game with you: 3D scenes, animated characters, sounds, music, interfaces, covers and videos.

**Download** `ForgeStudio-Setup-X.Y.Z.exe` from [the newest version](https://github.com/Mickael-UXI/ForgeStudio/releases/latest) and run
it. It is for 64-bit Windows 10 or 11 and needs no administrator rights. The app builds in
[Blender](https://www.blender.org/download/) 4.2 or newer, which is free, and offers to install it. Then connect an AI under
**Settings, Accounts**.

**The file is not signed**, so Windows may show a warning. Compare it with `SHA256SUMS.txt` from the same page first
(`Get-FileHash .\ForgeStudio-Setup-X.Y.Z.exe`), then choose **More info** and **Run anyway**.

**Problems and ideas** go into [Issues](https://github.com/Mickael-UXI/ForgeStudio/issues). **Settings, Help and updates** has a report
to copy, without messages, keys or names.

**Free to use, and what you make is yours,** to sell too. The app is not open source and may not be passed on or sold: share the
address of this page. All terms are in [LICENSE](LICENSE).
