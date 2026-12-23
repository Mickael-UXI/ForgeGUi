// The error report: shown first, copied only by a click.

import { get } from "./api.js";
import { dialog, h, toast } from "./dom.js";
import { t } from "./i18n.js";

export async function showReport(app) {
  const found = await app.attempt(() => get("/api/report"));
  if (!found) return;
  const text = h("textarea", { class: "box report", readonly: true, rows: 18, "aria-label": t("Error report"), spellcheck: false });
  text.value = found.text;
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text.value);
    } catch { // a window without the clipboard permission
      text.select();
      document.execCommand("copy");
    }
    toast(t("Report copied"));
  };
  const box = dialog(t("Error report"), h("div", { class: "dialog-body" },
    h("p", {}, t("Send this to whoever helps you. It holds no messages, keys, e-mail addresses or your name in paths. Read it before you share it.")),
    text,
    h("div", { class: "row end" }, h("button", { class: "button", onclick: () => box.close() }, t("Close")), h("button", { class: "button main", onclick: copy }, t("Copy report")))),
  { close: t("Close") });
}
