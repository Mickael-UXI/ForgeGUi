// The code editor: CodeMirror in a shadow root, dressed like the app.

import * as cm from "../vendor/codemirror/codemirror.js";

const { EditorState, EditorView, HighlightStyle, StreamLanguage, tags: tag } = cm;
const LANGUAGES = {
  js: ["JavaScript", () => cm.javascript()], mjs: ["JavaScript", () => cm.javascript()], cjs: ["JavaScript", () => cm.javascript()], jsx: ["JavaScript", () => cm.javascript({ jsx: true })],
  ts: ["TypeScript", () => cm.javascript({ typescript: true })], tsx: ["TypeScript", () => cm.javascript({ typescript: true, jsx: true })],
  css: ["CSS", () => cm.css()], html: ["HTML", () => cm.html()], htm: ["HTML", () => cm.html()], svg: ["SVG", () => cm.html()], xml: ["XML", () => cm.html()],
  json: ["JSON", () => [cm.json(), cm.linter(cm.jsonParseLinter()), cm.lintGutter()]], py: ["Python", () => cm.python()], md: ["Markdown", () => [cm.markdown({ base: cm.markdownLanguage }), EditorView.lineWrapping]],
  c: ["C", () => cm.cpp()], h: ["C", () => cm.cpp()], cpp: ["C++", () => cm.cpp()], hpp: ["C++", () => cm.cpp()], cc: ["C++", () => cm.cpp()],
  cs: ["C#", () => StreamLanguage.define(cm.csharp)], java: ["Java", () => StreamLanguage.define(cm.java)], lua: ["Lua", () => StreamLanguage.define(cm.lua)], luau: ["Luau", () => StreamLanguage.define(cm.lua)],
  glsl: ["GLSL", () => StreamLanguage.define(cm.shader)], hlsl: ["HLSL", () => StreamLanguage.define(cm.shader)], shader: ["Shader", () => StreamLanguage.define(cm.shader)], frag: ["GLSL", () => StreamLanguage.define(cm.shader)], vert: ["GLSL", () => StreamLanguage.define(cm.shader)],
  yml: ["YAML", () => StreamLanguage.define(cm.yaml)], yaml: ["YAML", () => StreamLanguage.define(cm.yaml)], toml: ["TOML", () => StreamLanguage.define(cm.toml)], ini: ["INI", () => StreamLanguage.define(cm.toml)], sh: ["Shell", () => StreamLanguage.define(cm.shell)],
};

const kindOf = (path) => LANGUAGES[path.split(".").at(-1).toLowerCase()];
export const languageOf = (path) => kindOf(path)?.[0] ?? "";

const COLOURS = HighlightStyle.define([
  { tag: [tag.keyword, tag.operatorKeyword, tag.modifier], color: "var(--violet)" }, { tag: [tag.string, tag.special(tag.string), tag.regexp], color: "var(--straw)" },
  { tag: [tag.number, tag.bool, tag.null, tag.atom], color: "var(--hot)" }, { tag: [tag.comment, tag.quote], color: "var(--ash)", fontStyle: "italic" },
  { tag: [tag.function(tag.variableName), tag.function(tag.propertyName), tag.standard(tag.variableName)], color: "var(--blue)" }, { tag: [tag.typeName, tag.className, tag.namespace, tag.tagName], color: "var(--good)" },
  { tag: [tag.propertyName, tag.attributeName], color: "var(--blue)" }, { tag: [tag.operator, tag.punctuation, tag.bracket], color: "var(--ash)" }, { tag: tag.heading, color: "var(--chalk)", fontWeight: "650" },
  { tag: tag.strong, fontWeight: "700" }, { tag: tag.emphasis, fontStyle: "italic" }, { tag: [tag.link, tag.url], color: "var(--blue)" }, { tag: tag.monospace, color: "var(--straw)" }, { tag: tag.invalid, color: "var(--hot)" },
]);

const LOOK = EditorView.theme({
  "&": { height: "100%", color: "var(--chalk)", backgroundColor: "transparent", fontSize: "13px" }, "&.cm-focused": { outline: "none" },
  ".cm-scroller": { fontFamily: 'ui-monospace, "Cascadia Mono", "SF Mono", Menlo, Consolas, monospace', lineHeight: "1.6", scrollbarWidth: "thin", scrollbarColor: "var(--edge-up) transparent" },
  ".cm-content": { padding: "10px 0", caretColor: "var(--chalk)" }, ".cm-line": { padding: "0 14px 0 8px" }, ".cm-cursor": { borderLeftColor: "var(--chalk)", borderLeftWidth: "2px" },
  ".cm-gutters": { backgroundColor: "transparent", color: "var(--faint)", border: "0" }, ".cm-activeLineGutter": { backgroundColor: "transparent", color: "var(--chalk)" }, ".cm-activeLine": { backgroundColor: "color-mix(in srgb, var(--chalk) 5%, transparent)" },
  "&.cm-focused > .cm-scroller > .cm-selectionLayer .cm-selectionBackground, .cm-selectionBackground": { backgroundColor: "color-mix(in srgb, var(--blue) 32%, var(--void))" }, ".cm-selectionMatch": { backgroundColor: "color-mix(in srgb, var(--straw) 18%, transparent)" },
  "&.cm-focused .cm-matchingBracket": { backgroundColor: "color-mix(in srgb, var(--chalk) 16%, transparent)", outline: "none" }, ".cm-foldPlaceholder": { backgroundColor: "var(--edge)", border: "0", color: "var(--ash)" },
  ".cm-panels": { backgroundColor: "var(--pane-up)", color: "var(--chalk)" }, ".cm-panels.cm-panels-top": { borderBottom: "1px solid var(--edge)" }, ".cm-panel input": { backgroundColor: "var(--void)", border: "1px solid var(--edge-up)", borderRadius: "5px", color: "var(--chalk)" },
  ".cm-button": { backgroundImage: "none", backgroundColor: "var(--lift-up)", border: "1px solid var(--edge-up)", borderRadius: "5px", color: "var(--chalk)" }, ".cm-searchMatch": { backgroundColor: "color-mix(in srgb, var(--straw) 30%, transparent)" }, ".cm-searchMatch-selected": { backgroundColor: "color-mix(in srgb, var(--straw) 55%, transparent)" },
  ".cm-tooltip": { backgroundColor: "var(--lift)", border: "1px solid var(--edge-up)", borderRadius: "8px" }, ".cm-tooltip-autocomplete ul li[aria-selected]": { backgroundColor: "color-mix(in srgb, var(--blue) 32%, var(--void))", color: "var(--chalk)" }, ".cm-diagnostic": { fontFamily: "Archivo, system-ui, sans-serif" },
});

export class CodeBox {
  /** `on.change()`, `on.move(line, column)`, `on.save()`, `on.mark()`: other text is marked, `on.ask()`. */
  constructor(on = {}) {
    this.on = on;
    this.el = document.createElement("div");
    this.el.className = "codebox";
    const root = this.el.attachShadow({ mode: "open" });
    this.view = new EditorView({ state: this.state("", "", false), parent: root, root });
    this.view.dom.style.height = "100%";
  }

  /** Text and its history; one for each open file. */
  state(text, path, write = true) {
    return EditorState.create({ doc: text, extensions: [
      cm.lineNumbers(), cm.foldGutter(), cm.highlightSpecialChars(), cm.history(), cm.drawSelection(), cm.dropCursor(), EditorState.allowMultipleSelections.of(true), cm.indentOnInput(), cm.bracketMatching(), cm.closeBrackets(), cm.autocompletion(),
      cm.rectangularSelection(), cm.crosshairCursor(), cm.highlightActiveLine(), cm.highlightActiveLineGutter(), cm.highlightSelectionMatches(), cm.syntaxHighlighting(COLOURS), cm.indentUnit.of(/\.(py|cs|luau?|cpp|c|java)$/.test(path) ? "    " : "  "), LOOK, EditorState.readOnly.of(!write),
      cm.keymap.of([{ key: "Mod-s", run: () => { this.on.save?.(); return true; } }, { key: "Mod-.", run: () => { this.on.ask?.(); return true; } }, ...cm.closeBracketsKeymap, ...cm.defaultKeymap, ...cm.searchKeymap, ...cm.historyKeymap, ...cm.foldKeymap, ...cm.completionKeymap, cm.indentWithTab]),
      EditorView.updateListener.of((update) => {
        if (update.docChanged) this.on.change?.();
        this.told();
        if (update.selectionSet || update.docChanged || update.focusChanged) this.on.mark?.();
      }),
      kindOf(path)?.[1]() ?? [],
    ] });
  }

  told() {
    const { head } = this.view.state.selection.main;
    const line = this.view.state.doc.lineAt(head);
    this.on.move?.(line.number, head - line.from + 1);
  }

  show(state) {
    this.view.setState(state);
    this.told();
  }

  open(text, path) {
    this.show(this.state(text, path));
  }

  get text() {
    return this.view.state.doc.toString();
  }

  get chosen() {
    const { from, to } = this.view.state.selection.main;
    return { text: this.view.state.sliceDoc(from, to), from: this.view.state.doc.lineAt(from).number, to: this.view.state.doc.lineAt(to).number };
  }

  /** Where the marked text ends on the screen, or null when that is not to be seen. */
  get end() {
    const { main } = this.view.state.selection;
    const place = this.view.coordsAtPos(main.head, main.head < main.anchor ? 1 : -1);
    const box = this.view.scrollDOM.getBoundingClientRect();
    return place && place.bottom > box.top && place.top < box.bottom ? { ...place, up: main.head < main.anchor } : null;
  }

  /** Go to a line and mark it. */
  goTo(number) {
    const line = this.view.state.doc.line(Math.min(Math.max(number, 1), this.view.state.doc.lines));
    this.view.dispatch({ selection: { anchor: line.from }, effects: EditorView.scrollIntoView(line.from, { y: "center" }) });
    this.view.focus();
  }

  find() {
    cm.openSearchPanel(this.view);
  }

  get problems() {
    let count = 0;
    cm.forEachDiagnostic(this.view.state, () => { count++; });
    return count;
  }

  focus() {
    this.view.focus();
  }
}
