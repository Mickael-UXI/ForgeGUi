// What the code editor of the Studio takes from CodeMirror 6, bundled into one file.
export { EditorState, Compartment } from "@codemirror/state";
export {
  EditorView, keymap, lineNumbers, highlightActiveLine, highlightActiveLineGutter, drawSelection,
  dropCursor, rectangularSelection, crosshairCursor, highlightSpecialChars,
} from "@codemirror/view";
export { defaultKeymap, history, historyKeymap, indentWithTab } from "@codemirror/commands";
export {
  HighlightStyle, StreamLanguage, bracketMatching, foldGutter, foldKeymap, indentOnInput,
  indentUnit, syntaxHighlighting,
} from "@codemirror/language";
export { highlightSelectionMatches, openSearchPanel, searchKeymap } from "@codemirror/search";
export { autocompletion, closeBrackets, closeBracketsKeymap, completionKeymap } from "@codemirror/autocomplete";
export { lintGutter, linter, forEachDiagnostic } from "@codemirror/lint";
export { tags } from "@lezer/highlight";
export { javascript } from "@codemirror/lang-javascript";
export { css } from "@codemirror/lang-css";
export { html } from "@codemirror/lang-html";
export { json, jsonParseLinter } from "@codemirror/lang-json";
export { python } from "@codemirror/lang-python";
export { markdown, markdownLanguage } from "@codemirror/lang-markdown";
export { cpp } from "@codemirror/lang-cpp";
export { csharp, java, shader } from "@codemirror/legacy-modes/mode/clike";
export { lua } from "@codemirror/legacy-modes/mode/lua";
export { yaml } from "@codemirror/legacy-modes/mode/yaml";
export { toml } from "@codemirror/legacy-modes/mode/toml";
export { shell } from "@codemirror/legacy-modes/mode/shell";
