# Som

`python3 make.py audio` cria `audio/mix.wav`: música, efeitos e narração, por volta de −14 LUFS e pico até −1 dB.
Tudo é sintetizado em `audio/synth.py`; não há amostra de terceiros, então não há licença a pagar.

## Música

`audio:{style,bpm,root,musicGain,sfxGain,lufs}` na ficha.

| `style` | Para |
|---|---|
| `epico` | ação, aventura, chefe (808, metais, coro) |
| `sombrio` | terror e zumbi (mesma base, mais espaçada) |
| `alegre` | pets, simulador, doces (marimba, palmas) |
| `folclore` | tema brasileiro (zabumba, triângulo, agogô, flauta) |

Cada plano tem uma etiqueta que define o trecho: `calm`, `tense`, `riser` (sobe), `drop` (batida cheia), `half` (meia velocidade),
`boss`, `charge` (acelera até o golpe), `logo`. Planos seguidos com a mesma etiqueta viram um trecho só.
A estrutura que funciona é calm ou tense → riser → drop → half → boss → charge → logo.

`bpm` diferente de 120 muda a grade: cada batida dura 60/bpm segundos, e `dur` deve seguir esses múltiplos.
`root` é a nota MIDI de base (38 = ré).

## Efeitos

Cada plano declara os seus em `cues`: `[tempo,'nome',volume,{pan,p,d}]`, com `pan` de −1 a 1, `p` tom em Hz e `d` duração.

boom impact debris whoosh riser zap laser growl scream roar clunk click metal step stomp wind ambience sting power shield charge
reverse hatch reveal pop sparkle coin

Som avulso, sem plano: `audio:{extra:[{t:4.2,n:'coin',g:.6}]}`.
Som novo: função em `audio/synth.py` que recebe `(p,d)` e devolve um vetor, mais uma linha na tabela `SFX` com os dois envios de reverb.

## Narração

Os arquivos ficam na pasta do projeto:

```js
voice:[{file:'audio/voz.mp3',at:1.2,from:0,to:2.4},{file:'audio/voz.mp3',at:8.0,from:2.6,to:4.1}]
```

- `from` e `to` cortam um arquivo único com várias frases. `gain` corrige uma frase baixa.
- Música e efeitos baixam sozinhos sob a voz. O programa imprime quantos dB a voz está acima do fundo: abaixo de 5, a fala se perde;
  subir `gain` ou tirar som forte daquele momento.
- Escrever para ser falado: cerca de 2,5 palavras por segundo em português, frases de 2 a 6 palavras, sem repetir o título que está na tela.
- De onde vem a voz: gravação do usuário, ou um conector de voz da sessão, se houver. Conferir o que o plano da conta permite, porque
  plano grátis de voz costuma proibir uso comercial, e avisar o usuário. Não clonar voz de ninguém sem autorização.

O som é conferido por medida, não por audição. Dizer isso na entrega e pedir ao usuário para ouvir.
