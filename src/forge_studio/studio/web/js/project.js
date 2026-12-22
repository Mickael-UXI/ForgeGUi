// The open project: its menu, saving, exporting, and measures in words.

import { post, tool } from "./api.js";
import { askText, dialog, h, icon, toast, toggleMenu } from "./dom.js";
import { language, t } from "./i18n.js";

const FORMATS = [["glb", "GLB", "Unity, Godot, Unreal, web"], ["fbx", "FBX", "Unity, Unreal, Roblox"], ["obj", "OBJ", "Any 3D program"], ["stl", "STL", "3D printing"]];

export async function projectMenu(app, button, up = false) {
  const { project, blender } = app.state.stage;
  const listed = blender === "ready" ? (await app.attempt(() => tool("forge_list_projects")))?.data.projects ?? [] : [];
  toggleMenu(button, [
    project && h("button", { onclick: () => app.saveProject() }, icon("save"), t("Save")),
    h("button", { onclick: () => newProject(app) }, icon("plus"), t("New project")),
    listed.length > 0 && h("hr"),
    listed.map((p) => h("button", { "aria-current": p.slug === project?.slug && "true", onclick: () => leave(app, () => tool("forge_open_project", { project: p.slug })) },
      icon("cube"), h("span", {}, p.name))),
  ].flat().filter(Boolean), { up });
}

/** Go to another project, but not over unsaved work. */
export function leave(app, go) {
  const { run, stage } = app.state;
  if (run) return toast(t("The agents are still working."), { hint: t("Wait, or stop them first."), bad: true });
  if (!stage.unsaved || !stage.project) return app.attempt(go);
  const box = dialog(t("Save “{name}” first?", { name: stage.project.name }), h("div", { class: "dialog-body" },
    h("p", {}, t("It has changes that are not saved.")),
    h("div", { class: "row end" },
      h("button", { class: "button", onclick: () => { box.close(); app.attempt(go); } }, t("Go on without saving")),
      h("button", { class: "button main", onclick: () => { box.close(); app.attempt(async () => { await tool("forge_save_project"); await go(); }); } }, t("Save and go on")))),
  { size: "small", close: t("Close") });
  return undefined;
}

export async function newProject(app) {
  const name = await askText(t("New project"), { label: t("Name"), go: t("Create project"), close: t("Close") });
  if (name) leave(app, () => tool("forge_create_project", { name: name.slice(0, 60) }));
}

export function exportMenu(app, button) {
  toggleMenu(button, FORMATS.map(([id, name, use]) => h("button", { onclick: () => exportAs(app, id) }, h("b", {}, name), h("span", { class: "last" }, t(use)))), { right: true });
}

function exportAs(app, format) {
  return app.attempt(async () => {
    const close = toast(t("Exporting…"));
    const name = app.state.stage.project?.name.slice(0, 60);
    const result = await tool("forge_export_asset", { format, name }).finally(close);
    const path = result.artifacts?.[0]?.path;
    toast(t("Exported as {format}", { format: format.toUpperCase() }), { hint: path, action: path && h("button", { class: "button", onclick: () => app.attempt(() => post("/api/reveal", { path })) }, t("Show file")) });
  });
}

export function measure(sizes) {
  if (!sizes) return "";
  const cm = Math.max(...sizes) < 1;
  const number = new Intl.NumberFormat(language, { maximumFractionDigits: cm ? 1 : 2 });
  return `${sizes.map((v) => number.format(cm ? v * 100 : v)).join(" × ")} ${cm ? "cm" : "m"}`;
}
