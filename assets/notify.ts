import { find, need } from "./dom";

const SHOWN_MS = 3000;
const ERROR_SHOWN_MS = 6000;
const REMOVE_AFTER_FADE_MS = 350;

const fadeOut = (toast: Element): void => {
  toast.classList.remove("show");
  setTimeout(() => toast.remove(), REMOVE_AFTER_FADE_MS);
};

const show = (toast: HTMLElement): void => {
  const region = need("#notifications", HTMLElement);
  for (const older of region.children) if (older !== toast) fadeOut(older);
  // Screen readers announce what is added to the live region, so a message from the server is added again.
  region.append(toast);
  toast.getBoundingClientRect(); // starts the fade from the hidden state
  toast.classList.add("show");
  setTimeout(() => fadeOut(toast), toast.classList.contains("bad") ? ERROR_SHOWN_MS : SHOWN_MS);
};

export const notify = (message: string, { isError = false } = {}): void => {
  const toast = document.createElement("p");
  toast.className = isError ? "toast bad" : "toast";
  toast.textContent = message;
  show(toast);
};

export const showServerNotification = (): void => {
  const toast = find("#notifications .toast", HTMLElement);
  if (toast) show(toast);
};
