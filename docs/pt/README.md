# Forge Studio em português

O Forge Studio é um app para computador em que agentes de IA constroem o jogo com você: cenas em 3D, personagens animados, sons,
músicas, telas, capas e vídeos. Você conversa, vê a cena mudar e decide sobre o que é arriscado.

![O marketplace do app](../images/market-pt.jpg)

*App e banco de dados reais, com pessoas inventadas. Os modelos foram feitos com as ferramentas do Forge.*

Este guia tem o essencial. O [guia completo](../studio.md) e os outros documentos estão em inglês.

[Instalar](#instalar) | [Conectar a IA](#conectar-a-ia) | [Mandar arquivos](#mandar-arquivos-para-a-ia) |
[Marketplace](#marketplace) | [Moderação](#moderação) | [Parte online](#ligar-a-parte-online) | [Problemas](#quando-algo-não-funciona)

## Instalar

**No Windows,** baixe `ForgeStudio-Setup-X.Y.Z.exe` na [versão mais nova](https://github.com/Mickael-UXI/ForgeGUi/releases/latest) e
abra. Ele não pede Python nem direitos de administrador. O arquivo não é assinado, então o Windows pode mostrar um aviso.

**A partir do código,** você precisa do Python 3.11 ou mais novo.

```bash
git clone https://github.com/Mickael-UXI/ForgeGUi.git
cd ForgeGUi
python -m venv .venv
```

No Windows:

```powershell
.venv\Scripts\activate
pip install -e ".[studio]"
forge studio
```

No Linux e no macOS:

```bash
source .venv/bin/activate
pip install -e ".[studio]"
forge studio
```

O app constrói no Blender, que é grátis. Se ele não encontrar um, abra **Estúdio 3D**: no Windows e no Linux de 64 bits um clique
instala o Blender 4.5.0 de blender.org (cerca de 400 MB). Isso não pede direitos de administrador.

## Conectar a IA

Abra **Configurações, Contas** e conecte pelo menos uma:

| Conta | Como | O que gasta |
|---|---|---|
| Claude, seu plano | Instale o [Claude Code](https://code.claude.com/docs/en/overview), rode `claude auth login` uma vez e clique em verificar de novo | O seu plano |
| Claude, chave de API | Cole uma chave do Claude Console | Cobrado por uso |
| ChatGPT, seu plano | **Continuar com o ChatGPT** e permita no navegador | O que o seu plano inclui |
| ChatGPT, chave de API | Cole uma chave da plataforma da OpenAI | Cobrado por uso |
| Outras 21 | Planos grátis como Groq, Gemini e OpenRouter, serviços como DeepSeek e OpenCode, ou modelos no seu computador com Ollama e LM Studio | Depende da conta |

As chaves ficam no cofre de senhas do sistema, nunca em um arquivo do app. O app não troca a forma de pagamento sozinho: quando um
plano chega ao limite, ele para e avisa.

## Jeitos de trabalhar

| | O que acontece |
|---|---|
| **Direto** | Respondem uma vez |
| **Perguntar antes** | Você recebe até quatro perguntas com respostas prontas, depois um plano, e nada é feito antes do seu sim. No fim perguntam o que pode melhorar |
| **Ultra Code** | Um divide o trabalho, vários fazem ao mesmo tempo, dois outros verificam |
| **Persistente** | Você confirma o que precisa ser verdade, e eles trabalham e verificam até ser. Ninguém pergunta nada no caminho |

**Você não precisa esperar.** O que você envia enquanto eles trabalham entra na fila acima da caixa de mensagem, até 20 pedidos, e cada um
começa quando o anterior termina, em qualquer conversa. O X tira um da fila. Quando você para os agentes, quando um falha ou quando o app
foi fechado, a fila espera você escolher **Continuar**: o próximo pedido quase sempre depende do anterior.

**Duelo.** Em quem responde, escolha **Duelo** e marque de duas a quatro IAs. Todas fazem o mesmo pedido, uma depois da outra, cada
uma começando do mesmo ponto e sem ver o que as outras fizeram. Veja cada resultado, use **Comparar** para ver dois lado a lado em 3D e diga
quem venceu: a conversa segue com esse, e os outros continuam guardados. O placar fica na Jornada. Um duelo gasta uma resposta de cada
IA, e cada uma recebe uma parte igual do seu limite de tokens.

**A varinha**, ao lado do botão de enviar, melhora o seu prompt antes de alguém trabalhar nele. Você recebe um texto maior, dividido em
partes, o que foi acrescentado, e perguntas. Edite, responda, escolha **Mais detalhes** ou escreva o que deve mudar, quantas vezes
quiser. Nada vai para a conversa até você escolher **Usar este** e enviar. Cada tentativa é uma pergunta ao serviço escolhido, e conta lá.

## ForgeInfinity

Aqui os serviços que você conectou se revezam. Quando um chega ao limite ou não responde, o próximo continua o mesmo trabalho: ele lê a
conversa e olha o que já foi feito. A conversa mostra quem parou, por quê, e quem continuou.

- **Como começar.** Todo mundo pode usar. Escolha **ForgeInfinity** na caixa de mensagem, ou **Conversar aqui** na área.
- **A ordem.** Arraste os serviços ou use as setas. A chave tira um deles.
- **Dinheiro.** Serviços pagos por uso começam desligados. Uma resposta deles custa o que eles cobram.
- **Descanso.** Um serviço que acabou fica em paz até o limite dele terminar. **Tentar agora** termina o descanso.
- **Não é não.** Quando um serviço recusa um pedido por causa do assunto, o próximo não é perguntado.

**É uma conta sua para cada serviço.** Entrar com várias contas do mesmo serviço para somar os limites grátis não existe aqui: isso
contorna os limites, o que as regras da [Anthropic](https://www.anthropic.com/legal/aup) e da
[OpenAI](https://openai.com/policies/terms-of-use/) proíbem, e as pessoas podem perder as contas. Mais serviços fazem o mesmo papel dentro
das regras. Os limites continuam existindo: quando todos acabam, a área mostra quem volta primeiro.

Um serviço que não está na lista entra em **Contas, Seu próprio servidor**, se ele fala o formato da OpenAI.

## Mandar arquivos para a IA

Use o **+** na caixa de mensagem, arraste arquivos ou uma pasta para a janela, ou cole uma imagem. Até 60 arquivos por mensagem, de
até 200 MB cada.

| Arquivo | O que a IA recebe |
|---|---|
| Imagem | A própria imagem |
| Vídeo | Duração, tamanho e nove momentos em uma folha |
| Som | Duração e volume. **Nenhuma IA ouve o som** |
| Texto e código | O texto |
| Roblox (`.rbxm`, `.rbxl`, `.rbxmx`, `.rbxlx`) | A árvore do que há dentro e cada script |
| 3D (GLB, glTF, FBX, OBJ, STL, PLY, `.blend`) | O modelo, que pode entrar na cena |
| O resto, PDF também | Só o nome e o tamanho |

Clique em um arquivo da conversa para ver, mostrar na pasta ou abrir com o programa dele.

## Mandar para o Roblox

A área **Roblox** tem dois caminhos. Um não depende do outro.

**O cabo**, para mapas, scripts, telas e peças entrarem direto no jogo que está aberto no Roblox Studio (Windows ou Mac):

1. Clique em **Instalar o plugin**. É nosso, grátis, e só conversa com este computador.
2. Feche o Roblox Studio, abra de novo e abra o seu jogo.
3. Se ele perguntar se o plugin pode acessar `127.0.0.1`, permita. Para escrever scripts, ele também pode pedir a permissão de mudar scripts.
4. Quando os dois plugues se encontram na tela, está ligado. **Ctrl+Z no Roblox Studio desfaz** o que entrou.

**A sua conta**, para enviar modelos, imagens e sons e receber os ids. Um modelo 3D precisa dela: ele é enviado e depois entra no jogo.

1. Clique em **Abrir a página de chaves do Roblox** e crie uma chave de API.
2. Adicione o acesso **assets** com leitura e escrita, para você ou para o seu grupo.
3. Copie a chave e cole no app. Ele testa na hora e guarda no cofre de senhas do computador.

O Roblox aceita até 20 MB por arquivo, imagens menores que 8000 × 8000 e sons de até 7 minutos; são 100 sons por mês para conta com
identidade verificada e 10 para as outras. **Tudo passa pela moderação do Roblox**, então envie só o que é seu.

Se ficar em **Esperando o Roblox Studio**, feche o Studio por completo e abra outra vez; em *Plugins, Gerenciar plugins*, veja se o Forge
Studio está ligado e com as permissões. O [guia completo](../roblox.md) tem o resto, também como o dono do app liga o "Entrar com Roblox".

> Esta parte foi testada com substitutos, não com o Roblox Studio nem com uma conta real.

## Marketplace

Quem entra na mesma comunidade pode publicar e baixar modelos, sons, efeitos, código, skills, prompts, notas, servidores MCP e serviços.
Tudo é grátis; o app não movimenta dinheiro.

- **Baixar** guarda os arquivos em uma pasta própria, com o nome do autor e a licença. Nada é executado.
- **Colocar na cena** traz um modelo 3D. **Inserir na mensagem** escreve um prompt na caixa, para você ler antes de enviar.
- **Adicionar às minhas skills** pergunta antes. Uma skill diz aos agentes o que fazer: leia primeiro.
- **Publicar algo** pede nome, licença e um arquivo ou texto. O rascunho só você vê.

Ao publicar, o servidor olha cada arquivo e recusa chaves e senhas, programas dentro de um zip e arquivos que não são o que o nome diz.
Ele não encontra código ruim: quem baixa ainda precisa olhar. Texturas de um modelo vão dentro do GLB ou em um zip. Publique só o que é seu.

## Moderação

A área **Moderação** aparece para moderadores e administradores.

![As denúncias, como um moderador as vê](../images/moderation-pt.jpg)

| | Moderador | Administrador |
|---|---|---|
| Decidir sobre denúncias, publicações em espera ou escondidas e comentários | sim | sim |
| Silenciar e banir membros | sim | sim |
| Silenciar e banir moderadores | não | sim |
| Dar e tirar cargos, mudar os limites, encerrar versões antigas | não | sim |

- **Silenciado**: olha, baixa, curte e denuncia, mas não publica nem comenta.
- **Banido**: sai da conta e não usa o app; o que publicou deixa de aparecer.
- Vale por um dia, uma semana, um mês ou até alguém encerrar. A pessoa lê o motivo.
- Uma publicação denunciada por três pessoas fica escondida até um moderador decidir.
- **O que foi decidido** mostra quem fez o quê e por quê.

O servidor aplica a decisão na hora. O app da pessoa fica sabendo quando abre de novo ou em até dez minutos.

### Obrigar a atualizar

Em **Moderação, Limites, Versões antigas** o administrador diz qual é a versão mais antiga que ainda funciona. No começo, todas funcionam.

1. Publique a versão nova no GitHub, instale no seu computador e veja se está tudo certo.
2. Clique em **Só a mais nova**, ou escreva uma versão, como `0.2.0`, e clique em **Exigir esta versão**.
3. Quem está com um app mais antigo aberto recebe um aviso e termina o que está fazendo. Na próxima vez que abrir, aparece só uma tela que
   pede a atualização, com o botão para baixar. Projetos, conversas e configurações continuam no computador.

O app olha isso quando abre e a cada dez minutos, e guarda a resposta: ficar sem internet não faz a versão antiga voltar. Ele não aceita
uma versão mais nova que a sua nem uma que ainda não foi publicada, para ninguém ficar de fora por engano. **Deixar todas funcionarem**
desfaz.

O que isto não faz: parar uma versão feita sem login, o `forge serve`, ou uma cópia com o código alterado, porque o código é aberto.

## Ligar a parte online

O login com Discord, o marketplace e a moderação precisam de um projeto no [Supabase](https://supabase.com) e de um
[aplicativo no Discord](https://discord.com/developers/applications). Os dois têm plano grátis.

**1. Discord, o aplicativo.** Em *OAuth2*, adicione este redirecionamento: `https://SEU-PROJETO.supabase.co/auth/v1/callback`. Copie o
*Client ID* e o *Client Secret*.

**2. Discord, o bot.** Em *Bot*, crie um token. Convide o bot para o seu servidor com o escopo `bot` e as permissões *Criar convite* e
*Gerenciar cargos*. Nas configurações do servidor, arraste o cargo do bot **para cima** do cargo que ele vai dar.

**3. Supabase, o login.** Em *Authentication, Sign In / Providers, Discord*, ligue e cole o Client ID e o Client Secret. O segredo fica
só ali.

**4. Supabase, tabelas e função.** Com a [CLI do Supabase](https://supabase.com/docs/guides/cli), nesta pasta:

```bash
supabase link --project-ref SEU-PROJETO
```

```bash
supabase db push
```

```bash
supabase functions deploy forge
```

Rode os dois últimos de novo sempre que uma atualização mudar algo em `supabase/`. **Se você configurou isto antes de 25 de dezembro de
2026, faça agora**: o marketplace e o fim das versões antigas precisam da parte mais nova.

**5. Supabase, os segredos da função.** Em *Edge Functions, Secrets*:

| Nome | Valor |
|---|---|
| `DISCORD_BOT_TOKEN` | O token do bot |
| `DISCORD_GUILD_ID` | O ID do seu servidor |
| `DISCORD_ROLE_ID` | O ID do cargo que todos recebem |

**6. O app.** Ele precisa do endereço do projeto e da chave *publishable*, que é feita para ser pública. O app não abre com uma chave
secreta.

- Para testar pelo código: defina `FORGE_STUDIO__CLOUD_URL` e `FORGE_STUDIO__CLOUD_KEY` e rode `forge studio`.
- Para os arquivos de Windows: no GitHub, em *Settings, Secrets and variables, Actions, Variables*, crie `FORGE_CLOUD_URL` e
  `FORGE_CLOUD_KEY`. A próxima montagem coloca as duas no app.

**7. O primeiro administrador.** Entre no app uma vez. Depois, no *SQL Editor* do Supabase, com o seu nome do Discord:

```sql
update public.standing set role = 'admin'
where id = (select id from public.profiles where name = 'SEU NOME');
```

Feche e abra o app: **Moderação** aparece à esquerda. Os outros cargos você dá ali, em **Pessoas**.

## Quando algo não funciona

- **A conta não conecta**: o cartão dela mostra até onde o caminho chega e o que está no meio (um proxy desligado, um antivírus, a
  internet). **Ignorar essa configuração no app** resolve o caso mais comum. [Mais sobre isso](../studio.md#when-an-account-does-not-connect).
- **O login termina, mas a pessoa não entra no servidor do Discord**: o motivo aparece no menu da foto. Quase sempre o cargo do bot está
  abaixo do cargo que ele deve dar.
- **O marketplace diz que não está conectado**: faltam o endereço e a chave do passo 6.
- **Um erro sem explicação**: **Configurações, Ajuda e atualizações** tem um relatório para copiar, sem mensagens, chaves ou nomes.

## O que ainda não foi testado

O app foi testado com substitutos dos serviços, porque o projeto não tem contas para isso. Ainda não foram usados: contas reais do Claude e
do ChatGPT, um projeto real do Supabase, um login real do Discord e o Roblox Studio. A [tabela completa](../SUPPORT_MATRIX.md) diz o que
foi verificado e como.
