import { find, loadPage, need } from "./dom";

export const initLogin = (form: HTMLFormElement): void => {
  const opener = need("[data-open-login]", HTMLAnchorElement);
  const cancel = need("[data-cancel-login]", HTMLAnchorElement);
  const passphrase = need("[name=passphrase]", HTMLInputElement, form);
  const token = need("[name=csrf_token]", HTMLInputElement, form);

  let latestAttempt = 0;

  const toggle = (event: Event): void => {
    event.preventDefault();
    latestAttempt += 1;
    for (const element of [form, opener, cancel]) element.hidden = !element.hidden;
    if (form.hidden) {
      form.reset();
      passphrase.removeAttribute("aria-invalid");
      find(".error", HTMLElement, form)?.remove();
      if (location.pathname === "/login") history.replaceState(null, "", "/");
    }
    (form.hidden ? opener : passphrase).focus();
  };

  opener.addEventListener("click", toggle);
  cancel.addEventListener("click", toggle);
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && !form.hidden) toggle(event);
  });

  // A token expires after an hour, or when the session changes in another tab. This tab can be older than that.
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const attempt = ++latestAttempt;
    const page = await loadPage("/login");
    if (attempt !== latestAttempt) return; // cancelled or sent again while waiting
    const fresh = page && find(".login [name=csrf_token]", HTMLInputElement, page);
    if (fresh) token.value = fresh.value;
    if (page && !fresh) location.assign("/"); // already logged in
    else form.submit();
  });
};
