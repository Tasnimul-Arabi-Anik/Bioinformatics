import { useEffect, useRef, useState } from "react";
import {
  ArrowUp,
  Check,
  Cloud,
  Lock,
  MessageSquarePlus,
  RefreshCw,
  Sparkles,
  ThumbsDown,
  ThumbsUp,
  X,
} from "lucide-react";
import { Item, Panel, request, outputName, values } from "@/lib/workspace";

export function FeedbackForm({
  close,
  notify,
}: {
  close: () => void;
  notify: (x: any) => void;
}) {
  return (
    <div
      className="overlay"
      onKeyDown={(e) => {
        if (e.key === "Escape") close();
      }}
    >
      <form
        className="box stack"
        role="dialog"
        aria-label="Website feedback"
        onSubmit={async (e) => {
          e.preventDefault();
          try {
            await request("feedback", values(e.currentTarget));
            close();
            notify("Feedback sent");
          } catch (err) {
            notify(err);
          }
        }}
      >
        <div className="row between">
          <h3>
            <MessageSquarePlus /> Website feedback
          </h3>
          <button
            type="button"
            className="icon"
            aria-label="Cancel"
            onClick={close}
          >
            <X />
          </button>
        </div>
        <label>
          What would you like to share?
          <select name="rating">
            <option value="bug">Report a problem</option>
            <option value="feature">Request a feature</option>
            <option value="helpful">Something worked well</option>
            <option value="other">Other feedback</option>
          </select>
        </label>
        <label>
          Details
          <textarea
            autoFocus
            name="note"
            maxLength={1500}
            required
            placeholder="What happened? What would you change?"
          />
        </label>
        <small>
          Administrators receive this feedback. Leave out private research
          details.
        </small>
        <button className="primary">Submit feedback</button>
      </form>
    </div>
  );
}

function Rating({ m, notify }: { m: Item; notify: (x: any) => void }) {
  const [rating, set] = useState(m.rating || ""),
    [open, show] = useState(false);
  async function save(value: string, note: string) {
    try {
      await request("feedback", { rating: value, note, message: m.id });
      set(value);
      m.note = note;
      show(false);
      notify("Feedback saved");
    } catch (e) {
      notify(e);
    }
  }
  return (
    <>
      <div className="row rating">
        <button
          className="icon"
          aria-label="Helpful"
          title="Helpful"
          aria-pressed={rating === "helpful"}
          onClick={() => save("helpful", "")}
        >
          <ThumbsUp />
        </button>
        <button
          className="icon"
          aria-label="Report an issue"
          title="Report an issue"
          aria-pressed={!!rating && rating !== "helpful"}
          onClick={() => show(!open)}
        >
          <ThumbsDown />
        </button>
        <button className="link" onClick={() => show(!open)}>
          {rating ? "Edit feedback" : "Give feedback"}
        </button>
      </div>
      {open && (
        <form
          className="stack callout"
          onSubmit={(e) => {
            e.preventDefault();
            const f = values(e.currentTarget);
            save(f.rating, f.note);
          }}
        >
          <select
            aria-label="Feedback type"
            name="rating"
            defaultValue={rating || "incorrect"}
          >
            <option value="incorrect">Incorrect answer</option>
            <option value="unclear">Hard to follow</option>
            <option value="helpful">Helpful</option>
            <option value="other">Other</option>
          </select>
          <textarea
            name="note"
            maxLength={1500}
            defaultValue={m.note || ""}
            placeholder="Optional details…"
          />
          <small>
            Admins receive the rating, area and note. Chat text stays private to
            its participants.
          </small>
          <div className="row">
            <button type="submit">Send feedback</button>
            <button type="button" onClick={() => show(false)}>
              Cancel
            </button>
          </div>
        </form>
      )}
    </>
  );
}

export function CloudPreview({
  data,
  close,
  approve,
  busy,
}: {
  data: Item;
  close: () => void;
  approve: () => void;
  busy: boolean;
}) {
  return (
    <div
      className="overlay"
      role="dialog"
      aria-modal="true"
      aria-label="Codex preview"
    >
      <div className="box stack cloudPanel">
        <h3>
          <Cloud /> Review before sending to Codex
        </h3>
        <p>
          These messages will go to OpenAI through the signed-in CLI. Check your
          question and any summary for private details. Previous messages and
          raw files stay here.
        </p>
        <div className="previewText">
          {data.messages.map((m: Item, i: number) => (
            <div key={i}>
              <small>{m.role}</small>
              <p className="preserve">{m.content}</p>
            </div>
          ))}
        </div>
        <div className="row">
          <button type="button" disabled={busy} onClick={close}>
            Cancel
          </button>
          <button
            className="primary"
            type="button"
            disabled={busy}
            onClick={approve}
          >
            Approve and send
          </button>
        </div>
      </div>
    </div>
  );
}

export function Assistant(
  p: Panel & {
    lib: Item;
    choose: (v: string) => void;
    prompt: string;
    write: (s: string) => void;
    hide: () => void;
    tab: string;
  },
) {
  const [personal, privateMode] = useState(!p.task.id || !!p.task.archived);
  const path = "chat/" + (personal ? "personal" : p.task.id);
  const models = p.lib.models.filter(
    (m: Item) => m.id !== "codex" || personal || p.task.permission === "owner",
  );
  const [selection, select] = useState(
    () => localStorage.getItem("assistant-" + p.user.id) || "",
  );
  const selected =
    models.find((m: Item) => m.id === selection) ||
    models.find((m: Item) => m.online && m.id === p.lib.model) ||
    models.find((m: Item) => m.online) ||
    models[0];
  const cloud = selected.id === "codex";
  const connection = p.lib.connections.find((c: Item) => c.area === p.area);
  const [useSession, toggle] = useState(true);
  const [messages, set] = useState<Item[]>([]),
    [busy, start] = useState(false),
    [version, bump] = useState(0);
  const [loading, wait] = useState(true),
    [error, fail] = useState("");
  const bottom = useRef<HTMLDivElement>(null);
  const section =
    !personal &&
    p.tab === "Research Reports" &&
    p.user.preferences.context !== false
      ? p.section
      : "";
  const evidence = !personal ? Number(p.evidence) || null : null;
  const [preview, setPreview] = useState<Item>();
  const projectRun = !personal && p.runs.find((r) => r.plan.profile === p.area);
  const refresh = () => bump((v) => v + 1);
  useEffect(() => {
    let valid = true,
      timer: ReturnType<typeof setTimeout>;
    async function poll() {
      try {
        const q = await request(path + "?area=" + encodeURIComponent(p.area));
        if (!valid) return;
        set(q);
        fail("");
        wait(false);
        if (q.some((m: Item) => ["queued", "running"].includes(m.state)))
          timer = setTimeout(poll, 1700);
      } catch (e: any) {
        if (valid) {
          fail(e.message);
          wait(false);
        }
      }
    }
    poll();
    return () => {
      valid = false;
      clearTimeout(timer);
    };
  }, [path, p.area, version, p.runs[0]?.assistant]);
  useEffect(() => {
    bottom.current?.scrollIntoView({ block: "nearest" });
  }, [messages.length, messages.at(-1)?.state]);
  function scope(isPrivate: boolean) {
    set([]);
    p.write("");
    privateMode(isPrivate);
    wait(true);
    fail("");
  }
  async function send(approval?: string) {
    if (!p.prompt.trim() || busy) return;
    const text = p.prompt;
    start(true);
    fail("");
    try {
      const payload = {
        area: p.area,
        question: text,
        section: cloud ? "" : section,
        evidence,
        model: selected.id,
        cloud_consent: !!approval,
        approval,
        use_session: useSession && connection?.status === "published",
      };
      if (cloud && !approval) {
        setPreview(await request(path + "/preview", payload));
        return;
      }
      const job = await request(path, payload);
      setPreview(undefined);
      set((prev) => [...prev.filter((m) => m.id !== job.id), job]);
      p.write("");
      refresh();
    } catch (e: any) {
      setPreview(undefined);
      fail(e.message);
    } finally {
      start(false);
    }
  }
  return (
    <aside className="assistant">
      {preview && (
        <CloudPreview
          data={preview}
          busy={busy}
          close={() => setPreview(undefined)}
          approve={() => send(preview.approval)}
        />
      )}
      <div className="row between">
        <h3>
          <Sparkles /> AI Assistant
        </h3>
        <div className="row">
          <button
            className="icon"
            onClick={refresh}
            title="Refresh chat"
            aria-label="Refresh chat"
          >
            <RefreshCw />
          </button>
          <button
            className="icon"
            aria-label="Close assistant"
            onClick={p.hide}
          >
            <X />
          </button>
        </div>
      </div>
      <div className="context">
        <div className="row between">
          <strong>{personal ? "Private chat" : p.task.title}</strong>
          {p.task.id && !p.task.archived && (
            <button
              className="link"
              onClick={() => scope(!personal)}
              disabled={busy}
            >
              {personal ? "Project chat" : "Private chat"}
            </button>
          )}
        </div>
        <div className="chatChoices">
          <select
            aria-label="Assistant profile"
            value={p.area}
            onChange={(e) => p.choose(e.target.value)}
          >
            {p.lib.areas.map((x: string) => (
              <option key={x}>{x}</option>
            ))}
          </select>
          <select
            aria-label="Chat model"
            value={selected.id}
            onChange={(e) => {
              select(e.target.value);
              localStorage.setItem("assistant-" + p.user.id, e.target.value);
            }}
          >
            {models.map((x: Item) => (
              <option key={x.id} value={x.id}>
                {x.label}
                {x.online ? "" : " (offline)"}
              </option>
            ))}
          </select>
          {!personal && p.outputs.length > 0 && (
            <select
              aria-label="Attach evidence"
              value={p.evidence}
              onChange={(e) => p.setEvidence(e.target.value)}
            >
              <option value="">Attach saved evidence…</option>
              {p.outputs.map((o) => (
                <option key={o.id} value={o.id}>
                  {outputName(o)}
                </option>
              ))}
            </select>
          )}
        </div>
        {connection?.status === "published" && (
          <label>
            <input
              type="checkbox"
              checked={useSession}
              onChange={(e) => toggle(e.target.checked)}
            />
            Use linked session guidance · v{connection.version}
          </label>
        )}
        {connection?.status === "pending" && (
          <button className="link" onClick={() => p.go("Administration")}>
            Review linked session guidance
          </button>
        )}
        {!personal && (
          <small>Project members can read this conversation.</small>
        )}
      </div>
      {!personal && (
        <div className="chatAction">
          {projectRun ? (
            <button
              className="link"
              onClick={() => {
                p.change({ focus: projectRun.id });
                p.go(
                  projectRun.state === "completed"
                    ? "Research Reports"
                    : "Running Jobs",
                );
              }}
            >
              {projectRun.state === "proposed"
                ? "Review plan"
                : projectRun.state === "completed"
                  ? "View study report"
                  : "View job"}{" "}
              #{projectRun.id} · {projectRun.plan.card.body.title}
            </button>
          ) : (
            <button className="link" onClick={() => p.go("Analysis Library")}>
              Choose an analysis card
            </button>
          )}
        </div>
      )}
      <div className="thread" aria-live="polite">
        {loading && <small>Loading chat…</small>}
        {!loading && !messages.length && (
          <div className="welcome">
            <div className="aicon">
              <Sparkles />
            </div>
            <h3>
              {personal
                ? "Ask a research question"
                : "Plan or interpret a study"}
            </h3>
            <p>
              {personal
                ? "Only you can see this conversation. You can chat before creating a project."
                : "Discuss a card, refine report instructions or attach saved results."}
            </p>
            {(personal
              ? [
                  "How should I compare sample summaries?",
                  "What should a figure caption include?",
                ]
              : [
                  "What should I check before comparing samples?",
                  "Flag unsupported claims",
                  "Suggest a figure caption",
                ]
            ).map((x) => (
              <button className="suggest" key={x} onClick={() => p.write(x)}>
                {x}
              </button>
            ))}
          </div>
        )}
        {messages.map((m) => (
          <article key={m.id}>
            <p className="mine preserve">{m.question}</p>
            <small>
              {m.model === "codex"
                ? "Codex"
                : m.model.startsWith("qwen4")
                  ? "Qwen 4 35B"
                  : "Qwen 3.6 27B"}{" "}
              · {m.state === "done" ? "Draft" : m.state}
              {m.evidence ? " · Table " + m.evidence : ""}
              {m.session_guidance ? " · Linked guidance" : ""}
            </small>
            <p className="preserve">
              {m.answer ||
                (m.state === "queued"
                  ? "Request queued…"
                  : "Generating a response…")}
            </p>
            {m.state === "failed" && (
              <button onClick={() => p.write(m.question)}>
                Copy question to retry
              </button>
            )}
            {m.state === "done" && p.canEdit && !personal && (
              <button
                onClick={() => {
                  p.setDraft(m);
                  p.setSection(m.section || p.section || "Results");
                  p.go("Research Reports");
                }}
              >
                Review in editor
              </button>
            )}
            {m.state === "done" && !personal && p.canEdit && p.flow.card && (
              <button
                onClick={() => {
                  p.change({ instructions: m.answer.slice(0, 1500) });
                  p.go("Analysis Library");
                  p.showError(
                    "Review the copied instructions before creating a plan.",
                  );
                }}
              >
                Use as run instructions
              </button>
            )}
            {m.answer && <Rating m={m} notify={p.showError} />}
          </article>
        ))}
        <div ref={bottom} />
      </div>
      {error && <div role="alert">{error}</div>}
      {!p.lib.worker && (
        <small className="warn">
          Worker offline. Messages will queue until it reconnects.
        </small>
      )}
      <form
        className="ask"
        onSubmit={(e) => {
          e.preventDefault();
          send();
        }}
      >
        <textarea
          aria-label="Your question"
          disabled={busy}
          maxLength={3500}
          placeholder="Ask a question…"
          value={p.prompt}
          onChange={(e) => p.write(e.target.value)}
          onKeyDown={(e) => {
            if (
              e.key === "Enter" &&
              !e.shiftKey &&
              !e.nativeEvent.isComposing
            ) {
              e.preventDefault();
              send();
            }
          }}
        />
        <div className="row between">
          <small className="grow">
            {cloud ? (
              <>
                <Cloud size={15} /> Preview before sending to OpenAI
              </>
            ) : (
              <>
                <Lock size={14} /> Runs on this PC
              </>
            )}
          </small>
          <button
            className="primary icon"
            aria-label="Send question"
            title="Send · Enter"
            disabled={busy || !p.prompt.trim()}
          >
            <ArrowUp />
          </button>
        </div>
      </form>
    </aside>
  );
}

export function ConnectionSettings({
  info,
  areas,
  act,
}: {
  info: Item;
  areas: string[];
  act: Panel["act"];
}) {
  return (
    <>
      <div className="box stack">
        <h3>Feedback inbox</h3>
        {!info.feedback.length && <p>No feedback yet.</p>}
        {info.feedback.map((f: Item) => (
          <div key={f.id} className="line">
            <div className="row between">
              <b>
                {f.area || "Website"} · {f.rating}
              </b>
              <small>{new Date(f.created).toLocaleDateString()}</small>
            </div>
            <p>{f.note}</p>
            <button
              onClick={() =>
                act(
                  "admin/feedback/" + f.id,
                  { resolved: !f.resolved },
                  "Feedback updated",
                )
              }
            >
              {f.resolved ? "Reopen" : "Mark reviewed"}
            </button>
          </div>
        ))}
      </div>
      {info.codex_owner && (
        <div className="box stack">
          <h3>Codex session links</h3>
          <p>
            The Codex option uses this PC’s current CLI sign-in. Each area can
            use a reviewed note with either model. Private transcripts stay
            outside the app.
          </p>
          {areas.map((area) => {
            const c = info.connections.find((x: Item) => x.area === area);
            return (
              <details key={area + (c?.id || 0)} open={c?.status === "pending"}>
                <summary>
                  {area} · {c?.status || "Not linked"}
                </summary>
                {c && (
                  <>
                    <small>Session {c.thread}</small>
                    <p>{c.note}</p>
                    {c.status === "pending" && (
                      <button
                        className="primary"
                        onClick={() =>
                          act(
                            "admin/library/" + c.id,
                            { action: "publish" },
                            "Session guidance approved",
                          )
                        }
                      >
                        <Check /> Approve guidance
                      </button>
                    )}
                    {c.status === "published" && (
                      <button
                        onClick={() =>
                          act(
                            "admin/studies",
                            { area },
                            "Study draft added to Cards and guidance for review",
                          )
                        }
                      >
                        Draft study from guidance
                      </button>
                    )}
                    {c.status === "published" && (
                      <button
                        onClick={() =>
                          act(
                            "admin/library/" + c.id,
                            { action: "retire" },
                            "Guidance retired",
                          )
                        }
                      >
                        Retire guidance
                      </button>
                    )}
                  </>
                )}
                <details>
                  <summary>
                    {c ? "Replace session link" : "Link a session"}
                  </summary>
                  <form
                    className="stack"
                    onSubmit={(e) => {
                      e.preventDefault();
                      act(
                        "admin/sessions",
                        { area, ...values(e.currentTarget) },
                        "Saved for review",
                      );
                    }}
                  >
                    <label>
                      Codex session ID
                      <input name="thread" required defaultValue={c?.thread} />
                    </label>
                    <label>
                      Guidance for this area
                      <textarea
                        name="note"
                        required
                        maxLength={2000}
                        defaultValue={c?.note}
                      />
                    </label>
                    <small>
                      Only enter reusable guidance. Publishing makes it
                      available to all members. Replacing the link deactivates
                      the previous note.
                    </small>
                    <button>Save link for review</button>
                  </form>
                </details>
              </details>
            );
          })}
        </div>
      )}
    </>
  );
}
