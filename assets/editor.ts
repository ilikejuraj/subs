import { find, need } from "./dom";

const TYPING_PAUSE_MS = 200;
const ICON_FIELDS = ["service", "image_url"];
const DATE_FIELDS = ["start_date", "billing_interval", "billing_period", "billing_date_offset"];
const OPENED_HERE = "editor";
const CLOSED_BY_HISTORY = "history";

type LogoColors = { tone: string; style: string };
type Icon = { note: string; image: string | null; fills_tile: boolean; colors: LogoColors | null };
/** The icon is null until it is looked up. */
type Preview = { letters: string | null; next_charges: string | null; end_date: string | null; icon: Icon | null };

const isObject = (value: unknown): value is Record<string, unknown> => typeof value === "object" && value !== null;

const isTextOrNull = (value: unknown): value is string | null => value === null || typeof value === "string";

const isLogoColors = (value: unknown): value is LogoColors =>
  isObject(value) && typeof value.tone === "string" && typeof value.style === "string";

const isIcon = (value: unknown): value is Icon =>
  isObject(value) &&
  typeof value.note === "string" &&
  isTextOrNull(value.image) &&
  typeof value.fills_tile === "boolean" &&
  (value.colors === null || isLogoColors(value.colors));

const isPreview = (value: unknown): value is Preview =>
  isObject(value) &&
  isTextOrNull(value.letters) &&
  isTextOrNull(value.next_charges) &&
  isTextOrNull(value.end_date) &&
  (value.icon === null || isIcon(value.icon));

const isEditorPath = (path: string): boolean => /^\/subscriptions\/(\d+|add)$/.test(path);

const currentAddress = (): string => location.pathname + location.search;

const clickedLink = (event: Event): HTMLAnchorElement | null =>
  event.target instanceof Element ? event.target.closest("a") : null;

const editorAddress = (link: HTMLAnchorElement | null): string | null =>
  link && link.origin === location.origin && isEditorPath(link.pathname) ? link.pathname + link.search : null;

/** Null when the server answers with anything but an editor, such as the login page. */
const loadEditor = async (address: string): Promise<HTMLFormElement | null> => {
  const html = await fetch(address, { cache: "no-store" })
    .then((response) => (response.ok ? response.text() : null))
    .catch(() => null);
  if (html === null) return null;
  const page = new DOMParser().parseFromString(html, "text/html");
  return find("#subscription-editor[open] form", HTMLFormElement, page);
};

/** Waits for a pause in typing. Every new input cancels the request before it, so a late answer never wins. */
const afterTyping = (
  refresh: (form: HTMLFormElement, signal: AbortSignal) => Promise<void>,
): ((form: HTMLFormElement) => void) => {
  let timer: number | undefined;
  let running = new AbortController();
  return (form) => {
    clearTimeout(timer);
    running.abort();
    running = new AbortController();
    timer = window.setTimeout(refresh, TYPING_PAUSE_MS, form, running.signal);
  };
};

/** Null when the request was canceled or the server could not answer it. */
const askForPreview = async (
  form: HTMLFormElement,
  fields: string[],
  signal: AbortSignal,
  { lookUpIcon = false } = {},
): Promise<Preview | null> => {
  const values = new FormData(form);
  const url = new URL(form.dataset.preview ?? "", location.origin);
  for (const name of fields) {
    const value = values.get(name);
    if (typeof value === "string") url.searchParams.set(name, value);
  }
  if (lookUpIcon) url.searchParams.set("look_up_icon", "1");
  const preview: unknown = await fetch(url, { signal })
    .then((response) => (response.ok && !response.redirected ? response.json() : null))
    .catch(() => null);
  return isPreview(preview) ? preview : null;
};

const showIcon = (form: HTMLFormElement, { letters, icon }: Preview, noteWithoutIcon: string): void => {
  const tile = need(".icon", HTMLElement, form);
  tile.classList.toggle("full", icon?.fills_tile ?? false);
  tile.replaceChildren(letters ?? "");
  if (icon?.image) {
    const image = new Image();
    image.alt = "";
    image.src = icon.image;
    tile.replaceChildren(image);
  }
  need("[data-icon-note]", HTMLElement, form).textContent = icon?.note ?? noteWithoutIcon;
  form.setAttribute("style", icon?.colors?.style ?? "");
  if (icon?.colors) form.dataset.logo = icon.colors.tone;
  else delete form.dataset.logo;
};

/** A lookup can take seconds, so the letters come first and the icon follows. */
const refreshIcon = afterTyping(async (form, signal) => {
  const preview = await askForPreview(form, ICON_FIELDS, signal);
  if (!preview) return;
  showIcon(form, preview, "Looking for an icon.");
  if (preview.icon) return;
  const found = await askForPreview(form, ICON_FIELDS, signal, { lookUpIcon: true });
  if (!signal.aborted) showIcon(form, found ?? preview, "Subs looks for an icon when you save.");
});

const refreshDates = afterTyping(async (form, signal) => {
  const preview = await askForPreview(form, DATE_FIELDS, signal);
  if (!preview) return;
  need("[data-next-charges]", HTMLElement, form).textContent = preview.next_charges;
  const endDate = find("[data-end-date]", HTMLElement, form);
  if (endDate) endDate.textContent = preview.end_date;
});

const setLocked = async (form: HTMLFormElement, locked: boolean): Promise<void> => {
  const details = need("#billing-details", HTMLFieldSetElement, form);
  details.disabled = locked;
  if (!locked || form.dataset.savedAsCancelled === undefined) return;
  // Still cancelled, so the server keeps the saved details. Show those instead of what was typed meanwhile.
  const saved = await loadEditor(form.action);
  if (saved && details.disabled) {
    details.replaceChildren(...need("#billing-details", HTMLFieldSetElement, saved).childNodes);
    refreshDates(form);
  }
};

const toggleDeleteQuestion = (link: HTMLAnchorElement): void => {
  const form = need("#subscription-editor form", HTMLFormElement);
  const opener = need(".delete", HTMLAnchorElement, form);
  const question = need("#delete-question", HTMLElement, form);
  history.replaceState(history.state, "", link.href);
  opener.hidden = question.hidden;
  question.hidden = !question.hidden;
  (question.hidden ? opener : need("a", HTMLAnchorElement, question)).focus();
};

export const initEditor = (dialog: HTMLDialogElement): void => {
  let prefetched: { address: string; form: Promise<HTMLFormElement | null> } | null = null;

  const open = (form: HTMLFormElement): void => {
    if (form.dataset.iconUnknown !== undefined) refreshIcon(form);
    if (!dialog.contains(form)) dialog.replaceChildren(form);
    if (!dialog.matches(":modal")) {
      dialog.removeAttribute("open");
      dialog.returnValue = "";
      dialog.showModal();
    }
    dialog.scrollTop = 0;
    const target = find("[autofocus]", HTMLElement, form);
    const canStartTyping = matchMedia("(hover: hover)").matches && location.pathname === "/subscriptions/add";
    const service = need("[name=service]", HTMLInputElement, form);
    const focused = canStartTyping && target?.id === "editor-title" ? service : target;
    focused?.focus();
    focused?.scrollIntoView({ block: "nearest" }); // focusing again what showModal focused does not scroll
  };

  const showAddress = async (address: string): Promise<void> => {
    const loading = prefetched?.address === address ? prefetched.form : loadEditor(address);
    prefetched = null;
    const form = await loading;
    if (address !== currentAddress()) return;
    if (form) open(form);
    else location.assign(address);
  };

  document.addEventListener("pointerdown", (event) => {
    const link = clickedLink(event);
    const address = editorAddress(link);
    if (address && !dialog.open) prefetched = { address, form: loadEditor(address) };
  });

  document.addEventListener("click", (event) => {
    const link = clickedLink(event);
    if (!link || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    const address = editorAddress(link);
    if (link.dataset.close !== undefined) {
      event.preventDefault();
      dialog.close();
    } else if (link.dataset.delete !== undefined) {
      event.preventDefault();
      toggleDeleteQuestion(link);
    } else if (address) {
      event.preventDefault();
      if (address === currentAddress()) return;
      history.pushState(OPENED_HERE, "", address);
      void showAddress(address);
    }
  });

  addEventListener("popstate", () => {
    if (isEditorPath(location.pathname)) void showAddress(currentAddress());
    else dialog.close(CLOSED_BY_HISTORY);
  });

  dialog.addEventListener("close", () => {
    dialog.replaceChildren();
    if (dialog.returnValue === CLOSED_BY_HISTORY) return;
    if (history.state === OPENED_HERE) history.back();
    else history.replaceState(null, "", "/");
  });

  const isOutside = (event: MouseEvent): boolean =>
    event.target === dialog && event.clientX < dialog.getBoundingClientRect().left;
  let pressedOutside = false;
  dialog.addEventListener("pointerdown", (event) => {
    pressedOutside = isOutside(event);
  });
  dialog.addEventListener("click", (event) => {
    if (pressedOutside && isOutside(event)) dialog.close();
  });

  dialog.addEventListener("input", ({ target }) => {
    if (!(target instanceof HTMLInputElement || target instanceof HTMLSelectElement) || !target.form) return;
    target.removeAttribute("aria-invalid");
    find(`#${target.name}-error`, HTMLElement, target.form)?.remove();
    if (target.name === "active") void setLocked(target.form, target.value === "false");
    if (ICON_FIELDS.includes(target.name)) refreshIcon(target.form);
    if (DATE_FIELDS.includes(target.name)) refreshDates(target.form);
  });

  // Browsers do not submit disabled fields, but edits made before choosing Cancelled must still be saved.
  dialog.addEventListener("formdata", (event) => {
    for (const field of dialog.querySelectorAll("#billing-details:disabled :is(input, select)")) {
      if (!(field instanceof HTMLInputElement || field instanceof HTMLSelectElement)) continue;
      if (field instanceof HTMLInputElement && field.type === "radio" && !field.checked) continue;
      event.formData.set(field.name, field.value);
    }
  });

  if (dialog.open) open(need("form", HTMLFormElement, dialog));
};
