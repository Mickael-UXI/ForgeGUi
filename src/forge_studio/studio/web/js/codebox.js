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
  { tag: [tag.keyword, tag.operatorKeyword, tag.modifier], color: "#c09fd2" }, { tag: [tag.string, tag.special(tag.string), tag.regexp], color: "#e8c878" },
  { tag: [tag.number, tag.bool, tag.null, tag.atom], color: "#f0a48f" }, { tag: [tag.comment, tag.quote], color: "#858591", fontStyle: "italic" },
  { tag: [tag.function(tag.variableName), tag.function(tag.propertyName), tag.standard(tag.variableName)], color: "#86b0e6" }, { tag: [tag.typeName, tag.className, tag.namespace, tag.tagName], color: "#8fcf9d" },
  { tag: [tag.propertyName, tag.attributeName], color: "#a9c6ec" }, { tag: [tag.operator, tag.punctuation, tag.bracket], color: "#a3a3ae" }, { tag: tag.heading, color: "#f1f1f3", fontWeight: "650" },
  { tag: tag.strong, fontWeight: "700" }, { tag: tag.emphasis, fontStyle: "italic" }, { tag: [tag.link, tag.url], color: "#86b0e6" }, { tag: tag.monospace, color: "#e8c878" }, { tag: tag.invalid, color: "#f0907a" },
]);

const LOOK = EditorView.theme({
  "&": { height: "100%", color: "#e4e4e8", backgroundColor: "transparent", fontSize: "13px" }, "&.cm-focused": { outline: "none" },
  ".cm-scroller": { fontFamily: 'ui-monospace, "Cascadia Mono", "SF Mono", Menlo, Consolas, monospace', lineHeight: "1.6", scrollbarWidth: "thin", scrollbarColor: "#44444e transparent" },
  ".cm-content": { padding: "10px 0", caretColor: "#fff" }, ".cm-line": { padding: "0 14px 0 8px" }, ".cm-cursor": { borderLeftColor: "#fff", borderLeftWidth: "2px" },
  ".cm-gutters": { backgroundColor: "transparent", color: "#62626d", border: "0" }, ".cm-activeLineGutter": { backgroundColor: "transparent", color: "#d6d6dc" }, ".cm-activeLine": { backgroundColor: "rgb(255 255 255 / .035)" },
  "&.cm-focused > .cm-scroller > .cm-selectionLayer .cm-selectionBackground, .cm-selectionBackground": { backgroundColor: "#35415a" }, ".cm-selectionMatch": { backgroundColor: "rgb(232 200 120 / .16)" },
  "&.cm-focused .cm-matchingBracket": { backgroundColor: "rgb(255 255 255 / .14)", outline: "none" }, ".cm-foldPlaceholder": { backgroundColor: "#26262c", border: "0", color: "#9d9da8" },
  ".cm-panels": { backgroundColor: "#101013", color: "#f1f1f3" }, ".cm-panels.cm-panels-top": { borderBottom: "1px solid #26262c" }, ".cm-panel input": { backgroundColor: "#000", border: "1px solid #44444e", borderRadius: "5px", color: "#f1f1f3" },
  ".cm-button": { backgroundImage: "none", backgroundColor: "#1f1f24", border: "1px solid #44444e", borderRadius: "5px", color: "#f1f1f3" }, ".cm-searchMatch": { backgroundColor: "rgb(232 200 120 / .28)" }, ".cm-searchMatch-selected": { backgroundColor: "rgb(232 200 120 / .55)" },
  ".cm-tooltip": { backgroundColor: "#141417", border: "1px solid #44444e", borderRadius: "8px" }, ".cm-tooltip-autocomplete ul li[aria-selected]": { backgroundColor: "#35415a", color: "#fff" }, ".cm-diagnostic": { fontFamily: "Archivo, system-ui, sans-serif" },
}, { dark: true });

export class CodeBox {
  /** `on.change()`, `on.move(line, column)`, `on.save()`. */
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
      cm.keymap.of([{ key: "Mod-s", run: () => { this.on.save?.(); return true; } }, ...cm.closeBracketsKeymap, ...cm.defaultKeymap, ...cm.searchKeymap, ...cm.historyKeymap, ...cm.foldKeymap, ...cm.completionKeymap, cm.indentWithTab]),
      EditorView.updateListener.of((update) => {
        if (update.docChanged) this.on.change?.();
        this.told();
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
