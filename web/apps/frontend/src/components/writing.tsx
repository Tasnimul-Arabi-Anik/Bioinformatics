import { useEffect, useRef, useState } from "react";
import {
  Sparkles,
  MessageSquare,
  Download,
  History,
  BookOpen,
} from "lucide-react";
import { repeat } from "./studies";
import { Item, Panel, values, latest, date, outputName } from "@/lib/workspace";

function Evidence({
  p,
  ids,
  change,
}: {
  p: Panel;
  ids: number[];
  change?: (ids: number[]) => void;
}) {
  return (
    <div>
      <b>Linked evidence</b>
      {p.outputs.map((o) => (
        <label key={o.id}>
          <input
            disabled={!change}
            type="checkbox"
            checked={ids.includes(o.id)}
            onChange={(e) =>
              change?.(
                e.target.checked
                  ? [...ids, o.id]
                  : ids.filter((x) => x !== o.id),
              )
            }
          />
          {outputName(o)}
        </label>
      ))}
      {!p.outputs.length && <p>No saved outputs yet.</p>}
    </div>
  );
}

function DraftEditor(p: Panel) {
  const history = p.records
    .filter((r) => r.kind === "section" && r.key === p.section)
    .reverse();
  const saved = history[0];
  const [text, set] = useState<string>(saved?.body.text || ""),
    [ids, link] = useState<number[]>(saved?.body.evidence || []);
  const [status, notify] = useState(
    saved ? "Saved · v" + saved.version : "New section",
  );
  const revision = useRef(saved?.version || 0),
    dirty = useRef(false),
    saving = useRef(false);
  const area = useRef<HTMLTextAreaElement>(null);
  const pending = useRef({ text, ids });
  const path = "manuscript/" + p.task.id;
  async function flush() {
    if (!dirty.current || saving.current) return;
    saving.current = true;
    dirty.current = false;
    const copy = pending.current;
    notify("Saving…");
    const r = await p.act(path, {
      section: p.section,
      text: copy.text,
      evidence: copy.ids,
      base: revision.current,
    });
    saving.current = false;
    if (r) {
      revision.current = r.version;
      notify("Saved · v" + r.version);
      if (dirty.current) flush();
    } else {
      dirty.current = true;
      notify("Unsaved · copy your edits before leaving");
    }
  }
  function update(t: string, e = ids) {
    pending.current = { text: t, ids: e };
    dirty.current = true;
    notify("Unsaved");
    set(t);
    link(e);
  }
  useEffect(() => {
    const timer = setTimeout(flush, 850);
    return () => clearTimeout(timer);
  }, [text, ids]);
  useEffect(() => {
    function guard(e: BeforeUnloadEvent) {
      if (dirty.current || saving.current) {
        e.preventDefault();
        e.returnValue = "";
      }
    }
    window.addEventListener("beforeunload", guard);
    return () => {
      window.removeEventListener("beforeunload", guard);
      flush();
    };
  }, []);
  return (
    <div className="stack editor">
      <div className="row between">
        <small>
          {status} · {text.match(/\S+/g)?.length || 0} words
        </small>
        {p.canEdit && (
          <button
            onClick={() =>
              p.openChat(
                "Suggest a concise draft for " +
                  p.section +
                  ". Flag any unsupported claims.",
              )
            }
          >
            <Sparkles /> Suggest
          </button>
        )}
      </div>
      {p.draft && (!p.draft.section || p.draft.section === p.section) && (
        <div className="callout">
          <b>Suggested draft · review before insertion</b>
          <p className="preserve">{p.draft.answer}</p>
          <div className="row">
            <button
              disabled={!p.canEdit}
              onClick={() => {
                update(
                  (text + "\n\n" + p.draft!.answer).trim(),
                  p.draft!.evidence
                    ? [
                        ...new Set([
                          ...ids,
                          ...(p.draft!.outputs || [p.draft!.evidence]),
                        ]),
                      ]
                    : ids,
                );
                p.setDraft(null);
              }}
            >
              Accept draft
            </button>
            <button onClick={() => p.setDraft(null)}>Discard</button>
          </div>
        </div>
      )}
      <textarea
        ref={area}
        aria-label={"Edit " + p.section}
        readOnly={!p.canEdit}
        value={text}
        placeholder={"Write " + p.section.toLowerCase() + "…"}
        onChange={(e) => update(e.target.value)}
        onBlur={() => {
          if (dirty.current) flush();
        }}
      />
      {/\d/.test(text.replace(/\[\d+\]/g, "")) && !ids.length && (
        <div className="warn">Numerical claims need linked evidence.</div>
      )}
      <div className="row">
        {p.canEdit && (
          <>
            <button onClick={flush}>Save now</button>
            <select
              aria-label="Insert citation"
              value=""
              onChange={(e) => {
                const a = area.current!;
                update(
                  text.slice(0, a.selectionStart) +
                    " [" +
                    e.target.value +
                    "]" +
                    text.slice(a.selectionEnd),
                );
                a.focus();
              }}
            >
              <option value="" disabled>
                Insert citation…
              </option>
              {p.refs.map((r, i) => (
                <option key={r.id} value={i + 1}>
                  [{i + 1}] {r.body.title || r.body.doi}
                  {!r.body.verified && " · unverified"}
                </option>
              ))}
            </select>
          </>
        )}
      </div>
      <Evidence
        p={p}
        ids={ids}
        change={p.canEdit ? (v) => update(text, v) : undefined}
      />
      <details>
        <summary>
          <History /> Revisions ({history.length})
        </summary>
        {history.map((r) => (
          <div className="line" key={r.id}>
            <small>
              v{r.version} · {date(r.created)} · #{r.id}
            </small>
            <p className="preserve">{r.body.text}</p>
            {p.canEdit && (
              <button onClick={() => update(r.body.text, r.body.evidence)}>
                Restore as draft
              </button>
            )}
          </div>
        ))}
      </details>
      <h4>
        <MessageSquare /> Comments
      </h4>
      {p.records
        .filter((r) => r.kind === "comment" && r.body.section === p.section)
        .map((r) => (
          <div key={r.id}>
            <small>
              {r.body.by} · {date(r.created)}
            </small>
            <p>{r.body.text}</p>
          </div>
        ))}
      {!p.task.archived && (
        <form
          className="row"
          onSubmit={async (e) => {
            e.preventDefault();
            const f = e.currentTarget;
            if (
              await p.act(path + "/comments", {
                ...values(f),
                section: p.section,
              })
            )
              f.reset();
          }}
        >
          <input
            className="grow"
            required
            name="text"
            placeholder="Comment on this section…"
          />
          <button>Post</button>
        </form>
      )}
    </div>
  );
}
export function Manuscript(p: Panel) {
  return (
    <>
      {p.sections.map((s, i) => {
        const active = p.section === s,
          r = latest(p.records, "section").find((x) => x.key === s);
        return (
          <div key={s} className={"box chapter " + (active ? "expanded" : "")}>
            <button
              className="plain"
              onClick={() => p.setSection(active ? "" : s)}
            >
              <span>{String(i + 1).padStart(2, "0")}</span>
              <strong className="grow">{s}</strong>
              <small>{r ? "v" + r.version : "Empty"}</small>
              {active ? "−" : "+"}
            </button>
            {active && <DraftEditor {...p} />}
          </div>
        );
      })}
    </>
  );
}

export function References(p: Panel) {
  const path = "references/" + p.task.id;
  return (
    <>
      {p.canEdit && (
        <>
          <details className="box" open={!p.refs.length}>
            <summary>Add a reference</summary>
            <form
              className="stack"
              onSubmit={async (e) => {
                e.preventDefault();
                const f = e.currentTarget,
                  x = values(f);
                if (
                  await p.act(
                    path,
                    { ...x, verified: !!x.verified },
                    "Reference added",
                  )
                )
                  f.reset();
              }}
            >
              <div className="grid2">
                {["doi", "title", "authors", "journal", "year"].map((k) => (
                  <label key={k}>
                    {k === "doi" ? "DOI" : k}
                    <input name={k} />
                  </label>
                ))}
              </div>
              <label>
                <input type="checkbox" name="verified" /> I checked this
                citation against the source
              </label>
              <button>Save reference</button>
            </form>
          </details>
          <label className="box">
            Import BibTeX or RIS
            <input
              type="file"
              accept=".bib,.ris,.bibtex"
              onChange={async (e) => {
                const file = e.target.files?.[0];
                if (file) {
                  const r = await p.act(path + "/import", {
                    format: file.name.toLowerCase().endsWith(".ris")
                      ? "RIS"
                      : "BibTeX",
                    text: await file.text(),
                  });
                  if (r)
                    p.showError(
                      r.added +
                        " added · " +
                        r.duplicates +
                        " duplicates skipped",
                    );
                }
              }}
            />
          </label>
        </>
      )}
      <div className="box">
        <h3>
          <BookOpen /> Bibliography · {p.refs.length}
        </h3>
        {p.refs.map((r, i) => {
          const b = r.body;
          return (
            <div className="line" key={r.key}>
              <b>
                [{i + 1}] {b.title || b.doi}
              </b>
              <p>
                {b.authors} {b.year} · {b.journal} {b.doi}
              </p>
              <div className="row">
                <small>{b.source.format}</small>
                <span className={b.verified ? "tag" : "warn"}>
                  {b.verified ? "Verified by user" : "Unverified"}
                </span>
                {!b.verified && p.canEdit && (
                  <button
                    onClick={() =>
                      p.act(
                        path + "/" + r.id + "/verify",
                        {},
                        "Marked as verified",
                      )
                    }
                  >
                    I checked the source
                  </button>
                )}
              </div>
            </div>
          );
        })}
        {!p.refs.length && (
          <p>
            Enter a title or DOI, or import references. Citation numbers follow
            the order you add them.
          </p>
        )}
      </div>
    </>
  );
}

function ResponseForm({ p, r }: { p: Panel; r?: Item }) {
  const b = r?.body || {},
    [section, choose] = useState(b.section || "Results"),
    [ids, link] = useState<number[]>(b.evidence || []);
  return (
    <form
      className="stack"
      onSubmit={async (e) => {
        e.preventDefault();
        const form = e.currentTarget,
          f = values(form);
        if (
          (await p.act(
            "reviews/" + p.task.id,
            {
              ...f,
              round: +f.round,
              revision: +f.revision || null,
              run: +f.run || null,
              figure: +f.figure || null,
              resolved: !!f.resolved,
              evidence: ids,
              base: r?.version || 0,
              key: r?.key || "",
            },
            "Review saved",
          )) &&
          !r
        ) {
          form.reset();
          link([]);
        }
      }}
    >
      <div className="grid2">
        <label>
          Submission
          <input required name="submission" defaultValue={b.submission} />
        </label>
        <label>
          Round
          <input
            name="round"
            required
            type="number"
            min="1"
            defaultValue={b.round || 1}
          />
        </label>
        <label>
          Reviewer
          <input name="reviewer" required defaultValue={b.reviewer} />
        </label>
        <label>
          Section
          <select
            name="section"
            value={section}
            onChange={(e) => choose(e.target.value)}
          >
            {p.sections.map((x) => (
              <option key={x}>{x}</option>
            ))}
          </select>
        </label>
      </div>
      <div className="grid2">
        <label>
          Study run
          <select name="run" defaultValue={b.run || (!r && p.flow.focus) || ""}>
            <option value="">No linked run</option>
            {p.runs.map((x) => (
              <option key={x.id} value={x.id}>
                #{x.id} · {x.plan.card.body.title}
              </option>
            ))}
          </select>
        </label>
        <label>
          Figure
          <select name="figure" defaultValue={b.figure || ""}>
            <option value="">No linked figure</option>
            {p.records
              .filter((x) => x.kind === "figure")
              .map((x) => (
                <option key={x.id} value={x.id}>
                  Figure {x.body.number} · v{x.version} · Table {x.body.output}
                </option>
              ))}
          </select>
        </label>
      </div>
      <label>
        Original comment
        <textarea
          required
          name="original"
          readOnly={!!r}
          defaultValue={b.original}
        />
      </label>
      {p.canEdit && (
        <>
          <label>
            Proposed response
            <textarea name="response" defaultValue={b.response} />
          </label>
          <label>
            Linked revision
            <select
              name="revision"
              key={section}
              defaultValue={b.revision || ""}
            >
              <option value="">No revision</option>
              {p.records
                .filter((x) => x.kind === "section" && x.key === section)
                .map((x) => (
                  <option key={x.id} value={x.id}>
                    v{x.version} · {date(x.created)}
                  </option>
                ))}
            </select>
          </label>

          <label>
            <input
              type="checkbox"
              name="resolved"
              defaultChecked={b.resolved}
            />{" "}
            Resolved
          </label>
        </>
      )}
      <Evidence p={p} ids={ids} change={link} />
      <button className="primary">{r ? "Save response" : "Add comment"}</button>
    </form>
  );
}

export function Reviews(p: Panel) {
  const reviews = latest(p.records, "review").sort(
    (a, b) =>
      a.body.submission.localeCompare(b.body.submission) ||
      a.body.round - b.body.round ||
      a.body.reviewer.localeCompare(b.body.reviewer),
  );
  return (
    <>
      {!p.task.archived && (
        <details className="box" open={!reviews.length}>
          <summary>New reviewer comment</summary>
          <ResponseForm p={p} />
        </details>
      )}
      {reviews.map((r) => {
        const b = r.body;
        return (
          <details className="box" key={r.id}>
            <summary>
              {b.submission} · Round {b.round} · {b.reviewer} ·{" "}
              {b.resolved ? "Resolved" : "Open"}
            </summary>
            {p.canEdit && b.run && (
              <button
                onClick={() =>
                  repeat(
                    p,
                    p.runs.find((x) => x.id === b.run)!,
                    r,
                  )
                }
              >
                Plan follow-up from comment
              </button>
            )}
            {p.canEdit ? (
              <ResponseForm p={p} r={r} />
            ) : (
              <>
                <p>{b.original}</p>
                <p>{b.response}</p>
              </>
            )}
          </details>
        );
      })}
    </>
  );
}

export function Package({ task }: { task: Item }) {
  return (
    <a
      className="button"
      href={"/api/outputs/" + task.id + "/publication/package"}
    >
      <Download /> Publication ZIP
    </a>
  );
}
