# Problemas conhecidos

## Imagem

| Sintoma | Causa | Correção |
|---|---|---|
| Rosto ou chefe vira mancha branca | luz `pt` perto demais ou várias somadas | afastar a luz, baixar a força, `aura` com `light=false`; em chefe claro multiplicar a luz por `bossLit()` |
| Personagem preto contra a lua | só há luz por trás | somar um `spot` ou `pt` quente do lado da câmera, com força de 60 a 100 |
| Árvore ou poste na frente | cenário entre a lente e o assunto | chamar `openStage()` depois de `S.mood`, ou manter a câmera com \|x\| < 6 e z < 25 |
| Raios enormes atravessando a tela | efeito nasce perto da lente | levar o alvo do `bolt` para z negativo |
| Arma aponta para baixo com o braço erguido | a arma segue a mão | `up:1` na pose gira a arma para cima |
| Chuvisco nas partículas | `Math.random()` no plano | trocar por `hash(i)` |
| Rastro estranho no corte | plano escolhido dentro do subquadro | manter a escolha só em k = 0 (`main.js`) |
| Chão piscando | dois planos na mesma altura | subir o efeito para y ≥ .05 |
| Linhas escuras finas no chão, só em 1080p | leitura da profundidade na borda do pixel, porque a cena é desenhada a 2/3 | já corrigido em `vp()` no `engine.js`; se criar passe novo que leia `tD`, alinhar ao centro do pixel do mesmo jeito |
| Contorno duplicado no fundo desfocado | `dof` maior do que N subquadros conseguem preencher | o motor já limita; subir `--qualidade 16` se quiser fundo mais macio |
| Texto cortado | frase longa | até 4 palavras, ou `maxW`; no vertical, dividir em `title` e `sub` |
| Logo sem contraste | cenário claro | de dia o logo ganha contorno escuro sozinho; escolher `neon` diferente da cor do céu, ou `mood:'noite'` no plano `logo` |
| Pet flutuando | escala com pose de pulo | normal no `hop`; usar `PP.idle` para parado |

`openStage` e `bossLit` vêm de `./src/presets.js`.

## Execução

| Sintoma | Causa | Correção |
|---|---|---|
| `check` lista nomes | valor que não existe na ficha | copiar um da lista impressa |
| `npm install` falha | sem acesso a registry.npmjs.org | liberar o host ou levar `node_modules` pronto |
| Chromium não abre | nenhum Chrome, Edge ou Chromium encontrado | instalar um deles, ou dizer onde está: `CHROMIUM=/caminho/do/chrome python3 make.py ...`; no PowerShell, `$env:CHROMIUM="C:\...\chrome.exe"` antes do comando |
| Mais de 8 s por quadro | processos demais ou máquina ocupada | `--workers 2`; conferir com `rascunho` antes do final |
| Comando estoura o tempo do ambiente | render longo em primeiro plano | segundo plano, ou `--tempo 500` repetido (código de saída 3 = falta quadro) |
| "descartando quadros antigos" | ficha ou código mudou depois do render | esperado; misturar versões gera salto visível |
| Disco cheio | quadros antigos | apagar `out/_rascunho`, `out/_previa` e `out/_final` depois de entregar |

Tempo de referência em 4 núcleos sem placa de vídeo: prévia em cerca de 40 s, rascunho de 30 s de vídeo em cerca de 4 min,
final em 1080p em cerca de 15 a 20 min.

## Som

| Sintoma | Correção |
|---|---|
| `sons desconhecidos` | nome errado em `cues`; a mensagem lista os aceitos |
| Voz sumindo | ver os dB impressos; `gain:1.2` ou afastar do impacto |
| Batida fora do corte | `dur` fora do múltiplo de meio segundo; o `check` avisa |

## Antes de entregar

Conferir o vídeo pronto, não só os quadros: extrair uma folha de `out/final.mp4` e olhar.

```bash
ffmpeg -v error -y -i out/final.mp4 -vf "fps=1,scale=480:-1,tile=6x6" -frames:v 1 out/folha_final.jpg
```
