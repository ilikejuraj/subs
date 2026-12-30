import { find, need } from "./dom";

const TYPING_PAUSE_MS = 200;
const PREVIEW_FIELDS = ["service", "start_date", "billing_interval", "billing_period", "billing_date_offset"];
const OPENED_HERE = "editor";
const CLOSED_BY_HISTORY = "history";

type Preview = Record<"letters" | "next_charges" | "end_date", string | null>;

const isTextOrNull = (value: unknown): value is string | null => value === null || typeof value === "string";

const isPreview = (value: unknown): value is Preview =>
  typeof value === "object" &&
  value !== null &&
  "letters" in value &&
  isTextOrNull(value.letters) &&
  "next_charges" in value &&
  isTextOrNull(value.next_charges) &&
  "end_date" in value &&
  isTextOrNull(value.end_date);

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

const afterTyping = (action: (form: HTMLFormElement) => void): ((form: HTMLFormElement) => void) => {
  let timer: number | undefined;
  return (form) => {
    clearTimeout(timer);
    timer = window.setTimeout(action, TYPING_PAUSE_MS, form);
  };
};

const describeIcon = (form: HTMLFormElement): void => {
  const tile = need(".icon", HTMLElement, form);
  const link = need("[name=image_url]", HTMLInputElement, form);
  const withoutLink = tile.textContent ? "letters" : "empty";
  const withLink = !link.validity.valid ? "invalid" : find("img", HTMLImageElement, tile) ? "link" : "failed";
  const note = link.value ? withLink : withoutLink;
  for (const text of form.querySelectorAll<HTMLElement>("[data-icon-note]")) {
    text.hidden = text.dataset.iconNote !== note;
  }
};

const showImage = (form: HTMLFormElement): void => {
  const tile = need(".icon", HTMLElement, form);
  const link = need("[name=image_url]", HTMLInputElement, form);
  find("img", HTMLImageElement, tile)?.remove();
  if (link.value && link.validity.valid) {
    const image = new Image();
    image.alt = "";
    image.referrerPolicy = "no-referrer";
    image.addEventListener("error", () => {
      image.remove();
      describeIcon(form);
    });
    image.src = link.value;
    tile.append(image);
  }
  describeIcon(form);
};

const showPreview = (form: HTMLFormElement, preview: Preview): void => {
  const tile = need(".icon", HTMLElement, form);
  tile.replaceChildren(preview.letters ?? "", ...tile.querySelectorAll("img"));
  describeIcon(form);
  need("[data-next-charges]", HTMLElement, form).textContent = preview.next_charges;
  const endDate = find("[data-end-date]", HTMLElement, form);
  if (endDate) endDate.textContent = preview.end_date;
};

let latestRequest = 0;

const requestPreview = async (form: HTMLFormElement): Promise<void> => {
  const request = ++latestRequest;
  const values = new FormData(form);
  const url = new URL(form.dataset.preview ?? "", location.origin);
  for (const name of PREVIEW_FIELDS) {
    const value = values.get(name);
    if (typeof value === "string") url.searchParams.set(name, value);
  }
  const response = await fetch(url);
  if (!response.ok || response.redirected) return;
  const preview: unknown = await response.json();
  if (request === latestRequest && isPreview(preview)) showPreview(form, preview);
};

const refreshImage = afterTyping(showImage);
const refreshPreview = afterTyping(requestPreview);

const setLocked = async (form: HTMLFormElement, locked: boolean): Promise<void> => {
  const details = need("#billing-details", HTMLFieldSetElement, form);
  details.disabled = locked;
  if (!locked || form.dataset.savedAsCancelled === undefined) return;
  // Still cancelled, so the server keeps the saved details. Show those instead of what was typed meanwhile.
  const saved = await loadEditor(form.action);
  if (saved && details.disabled) {
    details.replaceChildren(...need("#billing-details", HTMLFieldSetElement, saved).childNodes);
    await requestPreview(form);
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
    showImage(form);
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
    if (target.name === "image_url") refreshImage(target.form);
    if (PREVIEW_FIELDS.includes(target.name)) refreshPreview(target.form);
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
