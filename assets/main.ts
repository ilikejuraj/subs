import "./app.css";

import { find } from "./dom";
import { initEditor } from "./editor";
import { notify, showServerNotification } from "./notify";

const editor = find("#subscription-editor", HTMLDialogElement);
if (editor) initEditor(editor);

const calendarLink = find("[data-copy]", HTMLAnchorElement);
calendarLink?.addEventListener("click", async (event) => {
  event.preventDefault();
  try {
    await navigator.clipboard.writeText(calendarLink.href);
    notify("Calendar link copied");
  } catch {
    notify("Copying was blocked. Try again.", { isError: true });
  }
});

showServerNotification();

// iOS Safari shows pressed styles only on pages that listen for touches.
document.addEventListener("touchstart", () => {}, { passive: true });
