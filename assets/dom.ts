export const find = <T extends Element>(selector: string, type: new () => T, root: ParentNode = document): T | null => {
  const element = root.querySelector(selector);
  if (element !== null && !(element instanceof type)) throw new Error(`${selector} is not a ${type.name}`);
  return element;
};

export const need = <T extends Element>(selector: string, type: new () => T, root: ParentNode = document): T => {
  const element = find(selector, type, root);
  if (element === null) throw new Error(`Missing ${selector}`);
  return element;
};

/** Null when the server cannot answer or answers with an error. */
export const loadPage = async (address: string): Promise<Document | null> => {
  const html = await fetch(address, { cache: "no-store" })
    .then((response) => (response.ok ? response.text() : null))
    .catch(() => null);
  return html === null ? null : new DOMParser().parseFromString(html, "text/html");
};
