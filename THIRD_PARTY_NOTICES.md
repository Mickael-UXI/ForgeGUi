# Third-party notices

Forge Studio has [its own licence](LICENSE) and is not open source. These files in it come from others and keep their own licence:

| What | Where | Licence |
|---|---|---|
| three.js r188 and its loader, controls and helpers | `src/forge_studio/studio/web/vendor/three/` | MIT, `LICENSE` in that folder. Import paths were made relative |
| CodeMirror 6 and its languages | `src/forge_studio/studio/web/vendor/codemirror/` | MIT, `LICENSE` in that folder. Bundled into one file by `scripts/editor/`, which pins every version |
| Archivo, variable font | `src/forge_studio/studio/web/fonts/` | SIL Open Font License 1.1, `OFL-Archivo.txt` |
| Bungee, Cinzel, Creepster, Fredoka, Inter, Lilita One, Press Start 2P and Russo One, fonts for interfaces and pictures | `src/forge_studio/media/fonts/` | SIL Open Font License 1.1, one `-OFL.txt` beside each font. Interface files made with Forge carry a copy of both |
| Bangers, Fredoka One, Luckiest Guy and Montserrat, fonts that a skill hands out | `src/forge_studio/skillpack/forgegui-mega-studio/assets/fonts/` | One `LICENSE-*.txt` for each font in that folder |
| Anton, Bungee, Lilita One and Russo One, fonts that a skill hands out | `src/forge_studio/skillpack/roblox-trailer-studio/assets/kit/fonts/` | SIL Open Font License 1.1, one `OFL-*.txt` for each font in that folder |
| The OpenAI mark on the "Continue with ChatGPT" button | `src/forge_studio/studio/web/index.html` | OpenAI's trademark, drawn from the Simple Icons outline (CC0) and used only where OpenAI's sign-in requires it |

The skills about making a Roblox game were written after reading Roblox's
[creator documentation](https://github.com/Roblox/creator-docs) (text CC BY 4.0, code MIT), and compared with
[roblox-brain](https://github.com/TabooHarmony/roblox-brain) (MIT) and
[awesome-gamedev-agent-skills](https://github.com/gamedev-skills/awesome-gamedev-agent-skills) (Apache 2.0). No text or code of them is
in this package; each skill names the pages that its facts come from.

Claude, Claude Code and Anthropic are trademarks of Anthropic; ChatGPT and OpenAI are trademarks of OpenAI; Blender is a
trademark of the Blender Foundation. This project is not affiliated with any of them.
