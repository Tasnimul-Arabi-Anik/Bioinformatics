export type Item = Record<string, any>;
export type Action = (
  path: string,
  body: Item | FormData,
  message?: string,
) => Promise<any>;
export type Flow = {
  selected: string[];
  category?: string;
  fields?: string[];
  card?: number;
  previous?: Item;
  review?: number;
  focus?: number;
  instructions: string;
};
export type Panel = {
  flow: Flow;
  model: string;
  selectModel: (v: string) => void;
  models: Item[];
  change: (patch: Partial<Flow>) => void;
  resetFlow: () => void;
  refresh: () => Promise<void>;
  choose: (area: string) => void;
  lib: Item;
  runs: Item[];
  transfers: Item[];
  newProject: () => void;
  task: Item;
  user: Item;
  area: string;
  records: Item[];
  files: Item[];
  sections: string[];
  canEdit: boolean;
  act: Action;
  go: (v: string) => void;
  showError: (e: any) => void;
  outputs: Item[];
  refs: Item[];
  evidence: string;
  setEvidence: (id: string) => void;
  section: string;
  setSection: (s: string) => void;
  draft: Item | null;
  setDraft: (d: Item | null) => void;
  openChat: (q: string) => void;
};
export function latest(records: Item[], kind: string) {
  const rows = new Map<string, Item>();
  records.filter((r) => r.kind === kind).forEach((r) => rows.set(r.key, r));
  return [...rows.values()];
}
export async function request(path: string, body?: Item | FormData) {
  const form = body instanceof FormData;
  const res = await fetch("/api/" + path, {
    cache: "no-store",
    method: body ? "POST" : "GET",
    headers: form
      ? { "x-bioresearch": "1" }
      : { "Content-Type": "application/json", "x-bioresearch": "1" },
    body: body ? (form ? body : JSON.stringify(body)) : undefined,
  });
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    if (res.status === 401 && !path.startsWith("auth/"))
      window.dispatchEvent(new Event("expired"));
    throw new Error(data?.detail || "Request failed (" + res.status + ")");
  }
  return data;
}
export const bytes = (n: number) =>
  n < 1000
    ? n + " B"
    : n < 1e6
      ? (n / 1e3).toFixed(1) + " KB"
      : n < 1e9
        ? (n / 1e6).toFixed(1) + " MB"
        : (n / 1e9).toFixed(2) + " GB";
export const date = (s: string) =>
  new Date(s).toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
export const values = (f: HTMLFormElement) =>
  Object.fromEntries(new FormData(f)) as Record<string, string>;
export const outputName = (o: Item) =>
  "#" +
  o.id +
  " · " +
  o.body.card.body.title +
  " · " +
  o.body.fields.join(", ");
