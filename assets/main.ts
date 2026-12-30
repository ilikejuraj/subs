import "./app.css";

import { find } from "./dom";
import { initEditor } from "./editor";
import { initLogin } from "./login";
import { notify, showServerNotification } from "./notify";

// The browser keeps a sent form with its page, and Back or Reload would send it again, even after a logout.
history.replaceState(history.state, "", location.href);

const editor = find("#subscription-editor", HTMLDialogElement);
if (editor) initEditor(editor);

const login = find(".login", HTMLFormElement);
if (login) initLogin(login);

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
