---
name: roblox-trailer-studio
description: Cria vídeo comercial, trailer, teaser ou anúncio 3D de jogo Roblox do zero, em MP4 com som - personagens em blocos animados, pets, ovos chocando, hordas, chefes gigantes, VFX (raios, fogo, explosões, domo, partículas), câmera de cinema, texto cinético, logo neon, música e efeitos sonoros gerados por código, sem Roblox Studio nem serviço pago. Use sempre que o pedido envolver fazer comercial, trailer, teaser, propaganda, anúncio, intro, cutscene em vídeo, vídeo de divulgação ou de lançamento de um jogo Roblox ou de estilo blocos, vídeo vertical para TikTok, Shorts ou Reels do jogo, "animação com VFX e modelos bonitos", "vídeo igual ao APAGÃO Z" ou um mega prompt para esse tipo de vídeo, mesmo que a palavra skill ou trailer não apareça e mesmo que o jogo ainda não exista. Não use para criar assets que rodam dentro do jogo (malhas, scripts Luau, HUD) nem para editar gravação de gameplay.
metadata:
  area: "scenes"
---

# Roblox Trailer Studio

Entrega um MP4 pronto a partir de um arquivo só: `trailer.config.js`, a ficha do jogo. O motor (three.js
em Chromium sem tela) desenha cada quadro, e o som é sintetizado a partir dos mesmos tempos da imagem.
Por isso um impacto na tela e o seu barulho nunca saem de sincronia: os dois leem o mesmo evento.

## Fluxo

1. **Entender o jogo.** Se o usuário deu tema livre ou disse para começar, decidir tudo e declarar a escolha
   em uma linha; perguntar só se faltar algo que ele claramente quer escolher. Precisa sair daqui: nome,
   promessa do jogo em uma frase, 1 a 4 heróis, ameaça ou objeto de desejo, final.
2. **Criar o projeto** (a pasta da skill pode ser só leitura):
   ```bash
   python3 <skill>/scripts/novo_projeto.py <pasta> [--exemplo folclore-pets|zumbi-cidade|doces-pets]
   cd <pasta>
   ```
3. **Escrever a ficha** em `trailer.config.js`. O modelo é comentado. Ler `references/modelos.md` para
   personagens, pets, chefes e cenários, e `references/planos.md` para o roteiro.
4. **Conferir a ficha:** `python3 make.py check`. Nome errado, plano sem o que precisa e corte fora da batida
   aparecem aqui, com a lista do que é aceito.
5. **Olhar os quadros:** `python3 make.py previa` gera `out/previa.jpg` com 4 quadros por plano. Abrir a imagem
   e usar a régua abaixo. `--shot N` mostra 12 quadros de um plano. Corrigir e repetir até passar.
6. **Conferir ritmo e som:** `python3 make.py rascunho` faz o vídeo inteiro em 960x540.
7. **Renderizar:** `python3 make.py final` faz 1920x1080 e uma cópia leve em 720p, com a verificação no fim.
   Com `--vertical`, sai 1080x1920. É demorado: rodar em segundo plano, ou com `--tempo 500` e repetir o mesmo
   comando até terminar. Os quadros prontos são reaproveitados enquanto a ficha não mudar.
8. **Entregar** o MP4, a cópia leve e, se pedido, o prompt preenchido. Dizer o que foi conferido e o que não foi.

Avisar o usuário no começo de cada etapa longa; uma renderização calada parece travamento.

Precisa de Node 18+, ffmpeg, Python 3 com numpy, scipy e Pillow, e Chromium via Playwright. Um ambiente de agente com terminal
costuma ter tudo. No computador do usuário, `npm install` na pasta do projeto traz o que é de Node, e o kit usa o Chrome ou o Edge que já
estiver instalado; sem nenhum dos dois, `npx playwright-core install chromium`. Sem terminal não há como
renderizar: nesse caso entregar a ficha e o mega prompt, e dizer que o vídeo não foi feito.

No Windows, o comando é `python` em vez de `python3`. O que costuma faltar:
`winget install OpenJS.NodeJS.LTS`, `winget install Gyan.FFmpeg` e `pip install numpy scipy pillow`.

## Dentro do Forge Studio

Os agentes do aplicativo não têm terminal, então `make.py` não roda ali. Existem dois caminhos; pergunte qual a pessoa quer quando não estiver claro.

**Vídeo pronto pelo aplicativo.** Usa os modelos do projeto aberto. É o caminho quando a pessoa já tem personagens ou pets feitos no Forge,
ou não quer instalar nada.

| Aqui | No Forge |
|---|---|
| herói da ficha | `forge_create_character` e `forge_animate_character` |
| pet, inimigo, chefe | `forge_create_creature` ou `forge_build_creature` |
| cenário | `forge_create_game_map` (mapa de jogo), `forge_create_map` (paisagem) ou `forge_create_block_prop` |
| um plano da linha do tempo | `forge_render_video`: `push_in` para ameaça, `orbit` para ficha, `pull_out` para chefe, `shake` para impacto |
| texto na tela, logo, corte, legenda | `forge_edit_video`, com `card` para o título e o final |
| `audio.style` | `forge_create_music`; cada barulho com `forge_create_sound` |
| `previa` | `forge_render_preview` no tempo de cada plano, antes de renderizar o vídeo |

Os raios, o domo, a horda e o logo neon deste kit não existem nessas ferramentas. Não os prometa por esse caminho.

**Este kit, no computador da pessoa.** É o caminho para o visual da galeria daqui: hordas, chefes gigantes, logo neon.

1. Com uma pasta aberta no Editor, `skill_copy_files` com `files="assets/kit"` e `into="trailer"`. Copie só uma vez: nada é substituído.
2. Escreva a ficha em `trailer/trailer.config.js`, partindo de um dos arquivos de `assets/examples`.
3. Passe os comandos, um por linha: `cd trailer`, `npm install`, `python make.py previa`, e depois `python make.py final`.
4. Peça para a pessoa anexar `out/previa.jpg` à conversa. Olhe a imagem com a régua abaixo e corrija a ficha antes do `final`.

Diga que o vídeo ainda não existe enquanto a pessoa não rodar os comandos.

## Régua de qualidade (olhar, não supor)

Compilar não prova que ficou bonito. Em cada quadro da prévia:

- **Assunto em 1 segundo:** dá para dizer quem é e o que faz. Nada passa na frente do rosto ou do logo.
- **Silhueta:** cada herói se reconhece em preto: cabelo ou chapéu, arma e proporção diferentes. Quatro bonecos
  iguais em cores diferentes é o erro mais comum.
- **Luz:** nem estourado (rosto virando mancha branca) nem apagado. Um brilho forte por quadro basta.
- **Cor:** cada bloco do vídeo tem um clima próprio (`mood`); três planos seguidos iguais cansam.
- **Texto:** 1 a 4 palavras, dentro da tela, sem cobrir a ação. Com acento correto.
- **Ritmo:** planos de 1 a 3 s na ação, até 5 s na abertura e 6 s no logo.
- **Fidelidade:** o traço que define o personagem está lá (o Saci tem uma perna, o Curupira tem pés para trás).

Quando um plano não convence depois de duas correções, trocar o plano ou o enquadramento em vez de
continuar mexendo em brilho.

## Roteiros que funcionam

| Objetivo | Sequência | Duração |
|---|---|---|
| Terror ou ação | abertura (apagar) → revelacao → susto → horda → despertar → esquadrao → golpe → tiroteio → esmagar → construcao → chefe → rugido → golpe_final → logo | 35 a 42 s |
| Pets e coleção | mundo → chocar → colecao → esquadrao → ficha → chefe → logo | 20 a 28 s |
| Teaser | despertar → horda → rugido → logo | 10 a 13 s |
| Vertical (Shorts) | chocar ou susto no primeiro segundo → colecao → golpe → logo | 10 a 15 s |

O primeiro segundo decide se a pessoa fica: começar por imagem forte, não por tela preta com texto.

## Quando a ficha não basta

- **Personagem fora das opções:** `build(p)` na ficha do herói acrescenta blocos em qualquer junta (`references/modelos.md`).
- **Plano que não existe:** escrever em `shots.custom.js` (`references/planos.md`, seção "Plano novo"). Preferir isso a
  alterar `src/`, porque o motor é compartilhado por todos os planos.
- **Efeito novo:** `references/vfx-motor.md` tem as primitivas (raio, arco, anel, fumaça, estilhaço, domo).
- **Narração:** `references/audio.md`. Sem voz, os títulos contam a história.
- **Algo estranho na imagem ou no som:** `references/problemas.md` antes de investigar do zero.

## Referências

| Arquivo | Ler quando |
|---|---|
| `references/planos.md` | montar a linha do tempo, criar plano novo, câmera |
| `references/modelos.md` | criar heróis, inimigos, pets, chefes, cenário, climas, logo |
| `references/vfx-motor.md` | criar efeito ou plano próprio, entender o motor |
| `references/audio.md` | escolher música, juntar narração, acrescentar som |
| `references/problemas.md` | defeito visual, lentidão, erro de build |
| `references/mega-prompt.md` | usuário pediu "mega prompt" ou quer um texto para reutilizar |

## Regras

- Personagens, nomes e logos próprios. Não recriar marca ou personagem de terceiros; "estilo Roblox" é a linguagem
  de blocos, não o logotipo nem o avatar oficial.
- O logo final traz a linha "Animação conceitual. Não representa a jogabilidade final." Manter, a menos que o
  usuário peça para tirar: a peça é animação, não gravação do jogo, e anúncio que engana é recusado nas plataformas.
- "EM BREVE NO ROBLOX" é o texto padrão do botão. Trocar por "JOGUE AGORA" só se o jogo estiver publicado.
- Não prometer números, prêmios ou recursos que o usuário não confirmou.
- Dizer com clareza o que não deu para verificar. O áudio é medido (volume, pico, duração), não ouvido.
