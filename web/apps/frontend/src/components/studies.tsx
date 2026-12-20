import { useEffect, useState } from "react";
import {
  ArrowLeft,
  ArrowRight,
  ChartColumn,
  CheckCircle2,
  ChevronRight,
  ClipboardCheck,
  Database,
  Dna,
  FileSpreadsheet,
  FlaskConical,
  Layers,
  ListChecks,
  Play,
  RotateCcw,
  Search,
  Sparkles,
  X,
} from "lucide-react";
import { Item, Panel, bytes, date, request, values } from "@/lib/workspace";
import { Table } from "./results";
import { CloudPreview } from "./chat";

function format(f: Item) {
  return (
    f.inspection?.format ||
    (/\.(csv|xlsx|tsv)$/i.test(f.name) ? "Table" : "Document")
  );
}
function compatible(c: Item, files: Item[]) {
  return (
    files.length >= c.minimum &&
    files.length <= c.maximum &&
    files.every((f) => c.formats.includes(format(f)))
  );
}
function modelName(p: Panel, id: string) {
  return (
    p.lib.models.find((m: Item) => m.id === id)?.label ||
    (id === "none" ? "Calculation only" : id === "codex" ? "Codex" : id)
  );
}
function inspect(p: Panel, c?: Item) {
  p.change({ card: c?.id });
  if (c && p.lib.areas.includes(c.area)) p.choose(c.area);
  document.querySelector(".center")?.scrollTo(0, 0);
}
export function Steps({ p, tab }: { p: Panel; tab: string }) {
  return (
    <div className="studySteps">
      {["Data & Samples", "Analysis Library", "Running Jobs", "Results"].map(
        (v, i) => (
          <button
            key={v}
            className={v === tab ? "active" : ""}
            disabled={!p.task.id && v !== "Analysis Library"}
            onClick={() => p.go(v)}
          >
            <span>{i + 1}</span>
            {["Inputs", "Study", "Review & run", "Results"][i]}
          </button>
        ),
      )}
    </div>
  );
}

function Plan({ card, stage }: { card: Item; stage?: number }) {
  return (
    <ol className="timeline">
      {card.stages.map((s: Item, i: number) => (
        <li
          key={s.name}
          className={stage !== undefined && i < stage ? "done" : ""}
        >
          <span>
            {stage !== undefined && i < stage ? (
              <CheckCircle2 size={18} />
            ) : (
              i + 1
            )}
          </span>
          <div>
            <b>{s.name}</b>
            <p>{s.description}</p>
            <small>
              {s.tool} · {s.output}
            </small>
          </div>
        </li>
      ))}
    </ol>
  );
}

function Configure({ p, c, files }: { p: Panel; c: Item; files: Item[] }) {
  const b = c.body,
    previous = p.flow.previous?.plan;
  const [cols, setCols] = useState<string[]>([]);
  const [busy, wait] = useState(false);
  const choices = p.lib.models.filter(
    (m: Item) => m.id !== "codex" || p.task.permission === "owner",
  );
  const [model, select] = useState(() => {
    const wanted =
      previous?.model || localStorage.getItem("assistant-" + p.user.id);
    return wanted === "none" || choices.some((m: Item) => m.id === wanted)
      ? wanted
      : p.lib.model;
  });
  const profile = p.lib.areas.includes(c.area) ? c.area : p.area;
  const [useSession, toggle] = useState(previous ? !!previous.guidance : true);
  const guidance = p.lib.connections.find(
    (x: Item) => x.area === profile && x.status === "published",
  );
  const ready = compatible(c, files);
  const fields = c.key === "heatmap" ? ["matrix"] : b.fields;
  useEffect(() => {
    let active = true;
    setCols([]);
    if (!ready || !fields.length) return;
    Promise.all(
      files.map(
        async (f) =>
          f.inspection?.columns ||
          (await request("storage/" + p.task.id + "/" + f.id + "/preview"))
            .columns,
      ),
    )
      .then((all) => {
        if (active)
          setCols(
            all[0].filter((x: string) => all.every((v) => v.includes(x))),
          );
      })
      .catch(p.showError);
    return () => {
      active = false;
    };
  }, [p.task.id, c.id, files.map((f) => f.id).join()]);
  return (
    <>
      <button className="link back" onClick={() => inspect(p)}>
        <ArrowLeft /> All studies
      </button>
      <div className="box stack">
        <div className="row between">
          <span className="tag">
            {c.area} · v{c.version}
          </span>
          <small>{c.stages.length} fixed steps</small>
        </div>
        <h2>{b.title}</h2>
        <p>{b.question}</p>
        <div className="studyMeta">
          <div>
            <small>Inputs</small>
            {c.minimum}–{c.maximum} {c.formats.join(" or ")}
          </div>
          <div>
            <small>Figure</small>
            {b.chart}
          </div>
        </div>
        <Plan card={c} />
        <small>
          {c.software} · {c.database}
        </small>
        <small>{c.resources}</small>
        <div className="caution">{b.limitations}</div>
        <details>
          <summary>Source and synthetic example</summary>
          <p>{b.source}</p>
          {b.guidance_note && <p>{b.guidance_note}</p>}
          {b.doi && (
            <a
              target="_blank"
              rel="noreferrer"
              href={"https://doi.org/" + b.doi}
            >
              {b.citation} · {b.doi}
            </a>
          )}
          <Table data={b.example} />
        </details>
        {p.user.role === "administrator" && (
          <details>
            <summary>Make a reviewed variation</summary>
            <form
              className="stack"
              onSubmit={async (e) => {
                e.preventDefault();
                if (
                  await p.act(
                    "admin/studies",
                    { ...values(e.currentTarget), card: c.id, area: c.area },
                    "Draft saved for review",
                  )
                )
                  p.go("Administration");
              }}
            >
              <label>
                New title
                <input name="title" maxLength={120} required />
              </label>
              <label>
                Research question
                <textarea
                  name="question"
                  required
                  maxLength={1000}
                  defaultValue={b.question}
                />
              </label>
              <small>
                The copy retains the calculation and source. Publish it
                separately after review.
              </small>
              <button>Save as a separate card</button>
            </form>
          </details>
        )}
      </div>
      {!ready ? (
        <div className="box stack">
          <h3>Choose compatible inputs</h3>
          <p>
            This study accepts {c.minimum} to {c.maximum}{" "}
            {c.formats.join(" or ")} files.
          </p>
          <button
            onClick={() =>
              p.task.id ? p.go("Data & Samples") : p.newProject()
            }
          >
            {p.task.id ? "Change files" : "Create a project"}
          </button>
        </div>
      ) : (
        <form
          className="box stack"
          onSubmit={async (e) => {
            e.preventDefault();
            const form = new FormData(e.currentTarget);
            wait(true);
            const result = await p.act("analysis/plans/" + p.task.id, {
              card: c.id,
              fields: form.getAll("fields"),
              references: form.getAll("references").map(Number),
              files: files.map((f) => f.id),
              instructions: p.flow.instructions,
              model,
              profile: p.area,
              use_session: !!guidance && useSession,
              parent: p.flow.previous?.id,
              review: p.flow.review,
            });
            wait(false);
            if (result) {
              p.resetFlow();
              p.change({ focus: result.id });
              p.go("Running Jobs");
            }
          }}
        >
          <div className="row between">
            <h3>
              <ClipboardCheck /> Configure this run
            </h3>
            <button
              type="button"
              className="link"
              onClick={() => p.go("Data & Samples")}
            >
              Change files
            </button>
          </div>
          {files.map((f, i) => (
            <small key={f.id}>
              S{i + 1} · {f.name} v{f.version} · {f.sample} {f.cohort} ·{" "}
              {bytes(f.bytes)}
            </small>
          ))}
          {fields.map((field: string, i: number) => (
            <label key={field}>
              {
                (
                  {
                    measure: "Numeric measure",
                    second: "Second measure",
                    matrix: "Numeric fields · select 2 to 12",
                    group: "Grouping column",
                    observed: "Observed measure",
                    expected: "Expected measure",
                  } as Item
                )[field]
              }
              <select
                name="fields"
                key={cols.join("|")}
                multiple={field === "matrix"}
                required
                defaultValue={
                  field === "matrix"
                    ? previous?.fields || []
                    : previous?.fields[i] || ""
                }
              >
                {field !== "matrix" && (
                  <option disabled value="">
                    Choose column
                  </option>
                )}
                {cols.map((x) => (
                  <option key={x}>{x}</option>
                ))}
              </select>
            </label>
          ))}
          {!!fields.length && !cols.length && (
            <small>Choose tables with matching headers.</small>
          )}
          {p.refs.some((x) => x.body.verified) && (
            <details>
              <summary>Verified references to include</summary>
              {p.refs
                .filter((x) => x.body.verified)
                .map((x) => (
                  <label key={x.id}>
                    <input
                      type="checkbox"
                      name="references"
                      defaultChecked={previous?.references?.includes(x.id)}
                      value={x.id}
                    />
                    {x.body.title || x.body.doi}
                  </label>
                ))}
            </details>
          )}
          <label>
            Report assistant
            <select value={model} onChange={(e) => select(e.target.value)}>
              {p.lib.models
                .filter(
                  (m: Item) =>
                    m.id !== "codex" || p.task.permission === "owner",
                )
                .map((m: Item) => (
                  <option key={m.id} value={m.id}>
                    {m.label}
                    {!m.online ? " (offline)" : ""}
                  </option>
                ))}
              <option value="none">Calculation only</option>
            </select>
          </label>
          {guidance && (
            <label>
              <input
                type="checkbox"
                checked={useSession}
                onChange={(e) => toggle(e.target.checked)}
              />{" "}
              Include reviewed {profile} guidance · v{guidance.version}
            </label>
          )}
          <label>
            Additional reporting instructions
            <textarea
              maxLength={1500}
              value={p.flow.instructions}
              onChange={(e) => p.change({ instructions: e.target.value })}
              placeholder="For example, highlight missing measurements and use a short caption."
            />
          </label>
          <small>
            The study steps stay fixed.{" "}
            {model === "codex"
              ? "Review the summary after calculation before sending anything to Codex."
              : model === "none"
                ? "Instructions will be stored with the plan."
                : "The local assistant drafts an interpretation after calculation."}
          </small>
          <div className="row between">
            <button
              type="button"
              onClick={() =>
                p.openChat(
                  "Review this fixed study and suggest reporting instructions. " +
                    b.title +
                    ". " +
                    b.question +
                    " " +
                    c.stages.map((s: Item) => s.description).join(" "),
                )
              }
            >
              <Sparkles /> Discuss in chat
            </button>
            <button
              className="primary"
              disabled={!p.canEdit || busy || (!!fields.length && !cols.length)}
            >
              Review plan <ArrowRight />
            </button>
          </div>
        </form>
      )}
    </>
  );
}

export function StudyLibrary(p: Panel) {
  const files = p.flow.selected
    .map((id) => p.files.find((f) => f.id === id))
    .filter((f): f is Item => !!f);
  const [category, setCategory] = useState("");
  const [filter, search] = useState("");
  const [match, restrict] = useState(files.length > 0);
  const all: Item[] = p.lib.studies;
  const current = all.find((c) => c.id === p.flow.card);
  if (current)
    return <Configure key={current.id} p={p} c={current} files={files} />;
  const cards = all.filter(
    (c) =>
      (!category || category === c.category || category === c.area) &&
      (c.category !== "Statistics & Visualization" ||
        c.area === (p.lib.areas.includes(category) ? category : p.area)) &&
      (!match || compatible(c, files)) &&
      [
        c.body.title,
        c.body.question,
        c.area,
        c.category,
        c.body.citation,
        ...c.formats,
      ]
        .join(" ")
        .toLowerCase()
        .includes(filter.toLowerCase()),
  );
  return (
    <>
      {p.task.id && (
        <div className="row between">
          <div>
            <b>
              {files.length
                ? files.length +
                  " selected · " +
                  [...new Set(files.map(format))].join(", ")
                : "Browse all studies"}
            </b>
            <small>
              {files.length
                ? files
                    .slice(0, 3)
                    .map((f) => f.name)
                    .join(" · ")
                : "Choose files to see compatible studies."}
            </small>
          </div>
          <button onClick={() => p.go("Data & Samples")}>
            <Database /> {files.length ? "Change files" : "Add data"}
          </button>
        </div>
      )}
      <div className="row libraryFilter">
        <label className="searchField">
          <Search size={18} />
          <input
            placeholder="Search studies or sources"
            value={filter}
            onChange={(e) => search(e.target.value)}
          />
        </label>
        <select
          aria-label="Study category"
          value={category}
          onChange={(e) => {
            const v = e.target.value;
            setCategory(v);
            if (p.lib.areas.includes(v)) p.choose(v);
          }}
        >
          <option value="">All categories</option>
          {p.lib.categories.map((a: string) => (
            <option key={a}>{a}</option>
          ))}
        </select>
      </div>
      <div className="row between">
        <small>{cards.length} studies</small>
        {!!files.length && (
          <label>
            <input
              type="checkbox"
              checked={match}
              onChange={(e) => restrict(e.target.checked)}
            />{" "}
            Compatible only
          </label>
        )}
      </div>
      <div className="cards studies">
        {cards.map((c) => {
          const compatibleFiles = compatible(c, files);
          const ready = compatibleFiles && p.lib.compute && p.canEdit;
          const Icon =
            c.key === "cohort"
              ? Layers
              : c.formats.includes("FASTQ")
                ? Dna
                : c.key === "agreement"
                  ? FlaskConical
                  : c.category === "Statistics & Visualization"
                    ? ChartColumn
                    : FileSpreadsheet;
          return (
            <div className="box stack studyCard" key={c.id}>
              <div className="row between">
                <span
                  className={
                    "studyIcon " +
                    (Icon === Dna ? "dna" : Icon === ChartColumn ? "chart" : "")
                  }
                >
                  <Icon size={22} />
                </span>
                <small>
                  {c.stages.length} steps · v{c.version}
                </small>
              </div>
              <div>
                <small className="eyebrow">{c.area}</small>
                <h3>{c.body.title}</h3>
              </div>
              <p>{c.body.question}</p>
              <div className="bottom stack">
                <small>
                  {c.minimum > 1 ? "Multiple " : ""}
                  {c.formats.join(" / ")} · {c.body.chart}
                </small>
                <small>{c.database}</small>
                {c.body.doi ? (
                  <small>Source · {c.body.doi}</small>
                ) : (
                  <small>{c.body.source}</small>
                )}
                <div className="row between">
                  <span className={ready ? "tag" : "muted"}>
                    {ready
                      ? "Ready to run"
                      : !p.lib.compute
                        ? "Worker offline"
                        : compatibleFiles
                          ? "View only"
                          : files.length
                            ? "Change inputs"
                            : "Available"}
                  </span>
                  <button className="link" onClick={() => inspect(p, c)}>
                    View study <ChevronRight />
                  </button>
                </div>
              </div>
            </div>
          );
        })}
      </div>
      {!cards.length && (
        <div className="box empty">
          <h3>No matching studies</h3>
          <p>Select a different file combination or clear your filters.</p>
          <button
            onClick={() => {
              restrict(false);
              setCategory("");
              search("");
            }}
          >
            Browse all studies
          </button>
        </div>
      )}
    </>
  );
}

export function repeat(p: Panel, r: Item, review?: Item) {
  const plan = r.plan;
  p.choose(plan.profile);
  p.change({
    previous: r,
    review: review?.id ?? r.review,
    card: plan.card.id,
    selected: plan.files.map((f: Item) => f.id),
    instructions: (review?.body.original || plan.instructions).slice(0, 1500),
    focus: undefined,
  });
  p.go("Analysis Library");
}

function CodexReport({ p, r }: { p: Panel; r: Item }) {
  const [preview, set] = useState<Item>();
  const [busy, wait] = useState(false);
  const path = "chat/" + p.task.id;
  const [include, setInclude] = useState(!!r.plan.guidance);
  const [question, write] = useState(
    "Draft Methods, Results and Discussion for the reviewed summary. Flag missing evidence. " +
      r.plan.instructions,
  );
  const payload = {
    area: r.plan.profile,
    model: "codex",
    question,
    evidence: r.artifacts.outputs[0],
    study: r.id,
    use_session: include,
  };
  return (
    <div className="stack">
      <label>
        Instructions for Codex
        <textarea
          maxLength={3500}
          value={question}
          onChange={(e) => write(e.target.value)}
        />
      </label>
      {r.plan.guidance && (
        <label>
          <input
            type="checkbox"
            checked={include}
            onChange={(e) => setInclude(e.target.checked)}
          />{" "}
          Include the approved linked guidance
        </label>
      )}
      <button
        disabled={busy || !question.trim()}
        onClick={async () => {
          try {
            set(await request(path + "/preview", payload));
          } catch (e) {
            p.showError(e);
          }
        }}
      >
        Preview for Codex
      </button>
      {preview && (
        <CloudPreview
          data={preview}
          close={() => set(undefined)}
          busy={busy}
          approve={async () => {
            wait(true);
            if (
              await p.act(
                path,
                { ...payload, cloud_consent: true, approval: preview.approval },
                "Sent to Codex",
              )
            )
              set(undefined);
            wait(false);
          }}
        />
      )}
    </div>
  );
}

function RunPanel({ p, r }: { p: Panel; r: Item }) {
  const plan = r.plan,
    c = plan.card;
  const [busy, wait] = useState(false);
  const proposed = r.state === "proposed",
    done = r.state === "completed",
    running = ["queued", "running"].includes(r.state);
  async function transition(action: string) {
    wait(true);
    await p.act("runs/" + p.task.id + "/" + r.id + "/" + action, {});
    wait(false);
  }
  return (
    <div className="box stack">
      <div className="row between">
        <span className={r.state === "failed" ? "warn" : "tag"}>
          {proposed ? "Awaiting approval" : r.state}
        </span>
        <small>
          Run #{r.id} · {date(r.created)}
        </small>
      </div>
      <h3>
        {c.body.title} · v{c.version}
      </h3>
      <small>
        {plan.files.length} files · {modelName(p, plan.model)}
        {r.parent && " · From run #" + r.parent}
        {r.review && " · Review #" + r.review}
      </small>
      {r.message && <p role="alert">{r.message}</p>}
      {running && (
        <>
          <progress max={c.stages.length} value={r.stage} />
          <small>
            {r.state === "queued"
              ? "Waiting for the local worker"
              : c.stages[r.stage]?.name}
          </small>
        </>
      )}
      <details open={proposed}>
        <summary>Plan and inputs</summary>
        <p>{c.body.question}</p>
        {plan.files.map((f: Item, i: number) => (
          <div key={f.id} className="line">
            S{i + 1} · {f.name} v{f.version} · {f.sample} {f.cohort}
            <small>
              {bytes(f.bytes)} · SHA-256 {f.sha}
            </small>
          </div>
        ))}
        {!!plan.fields.length && <p>Columns · {plan.fields.join(", ")}</p>}
        {plan.references?.map((id: number) => (
          <small key={id}>
            Source ·{" "}
            {p.refs.find((x) => x.id === id)?.body.title || "Reference #" + id}
          </small>
        ))}
        <Plan card={c} stage={r.stage} />
        <small>
          {c.software} · {c.database}
        </small>
        <p>{c.body.limitations}</p>
        {plan.guidance && (
          <p>
            {plan.profile} · reviewed guidance v{plan.guidance_version}
          </p>
        )}
        {plan.instructions && (
          <div className="callout preserve">{plan.instructions}</div>
        )}
      </details>
      {proposed && (
        <p>
          Approval queues the local calculation and saves a draft report.{" "}
          {plan.model === "codex"
            ? "Codex requires a separate preview and approval."
            : plan.model !== "none"
              ? "Qwen will also interpret the evidence on this PC."
              : ""}
        </p>
      )}
      <div className="row">
        {proposed && p.canEdit && (
          <button
            disabled={busy}
            className="primary"
            onClick={() => transition("approve")}
          >
            <Play /> Approve & run
          </button>
        )}
        {done && (
          <>
            {["Results", "Figures", "Research Reports"].map((tab, i) => (
              <button
                key={tab}
                className={i === 0 ? "primary" : ""}
                onClick={() => {
                  p.change({ focus: r.id });
                  p.setEvidence("");
                  p.go(tab);
                }}
              >
                {tab}
              </button>
            ))}
            <a
              className="button"
              href={"/api/reports/" + p.task.id + "/" + r.id}
            >
              Run JSON
            </a>
            <button
              onClick={() => {
                p.change({ focus: r.id });
                p.go("Reviewer Comments");
              }}
            >
              Add review
            </button>
          </>
        )}
        {p.canEdit && !running && (
          <button onClick={() => repeat(p, r)}>
            <RotateCcw /> {proposed ? "Revise as copy" : "Run again"}
          </button>
        )}
        {p.canEdit && (proposed || running) && (
          <button disabled={busy} onClick={() => transition("cancel")}>
            <X /> Cancel
          </button>
        )}
      </div>
      {done && r.assistant_state && (
        <small>Assistant · {r.assistant_state}</small>
      )}
      {done &&
        plan.model === "codex" &&
        p.lib.models.some((m: Item) => m.id === "codex") &&
        p.task.permission === "owner" &&
        (!r.assistant || r.assistant_state === "failed") && (
          <CodexReport p={p} r={r} />
        )}
    </div>
  );
}

export function Jobs(p: Panel) {
  return (
    <>
      <div className="row between">
        <h3>
          <ListChecks /> Plans & history
        </h3>
        <button
          onClick={() => {
            p.resetFlow();
            p.go("Analysis Library");
          }}
        >
          New study
        </button>
      </div>
      {!p.lib.compute && (
        <div className="warn">
          Calculation worker offline. Approved jobs will wait.
        </div>
      )}
      {!p.runs.length && (
        <div className="box empty">
          <h3>No runs yet</h3>
          <p>Choose a study, then review its plan here.</p>
        </div>
      )}
      {[...p.runs]
        .sort(
          (a, b) =>
            Number(b.id === p.flow.focus) - Number(a.id === p.flow.focus),
        )
        .map((r) => (
          <RunPanel key={r.id} p={p} r={r} />
        ))}
    </>
  );
}

export function Reports(p: Panel) {
  const runs = p.runs.filter((r) => r.state === "completed");
  const selected = runs.find((r) => r.id === p.flow.focus) || runs[0];
  if (!selected)
    return <p>Completed studies will add evidence-linked drafts here.</p>;
  const edit = (section: string, text: string) => {
    p.setSection(section);
    p.setDraft({
      answer: text,
      evidence: selected.artifacts.outputs[0],
      outputs: selected.artifacts.outputs,
    });
    setTimeout(
      () =>
        document
          .querySelector(".editor")
          ?.scrollIntoView({ behavior: "smooth" }),
      80,
    );
  };
  return (
    <div className="box stack">
      <h3>Study draft</h3>
      <select
        aria-label="Report run"
        value={selected.id}
        onChange={(e) => p.change({ focus: +e.target.value })}
      >
        {runs.map((r) => (
          <option key={r.id} value={r.id}>
            Run #{r.id} · {r.plan.card.body.title}
          </option>
        ))}
      </select>
      <small>
        Tables {selected.artifacts.outputs.join(", ")} · Review drafts before
        adding them to your report.
      </small>
      {Object.entries(selected.report)
        .sort(([a], [b]) => p.sections.indexOf(a) - p.sections.indexOf(b))
        .map(([section, text]) => (
          <div key={section} className="line">
            <b>{section}</b>
            <p className="preserve">{String(text)}</p>
            {p.canEdit && (
              <button
                className="link"
                onClick={() => edit(section, String(text))}
              >
                Review in editor <ArrowRight />
              </button>
            )}
          </div>
        ))}
      {selected.assistant_state && (
        <div className="callout">
          <b>
            {modelName(p, selected.plan.model)} · {selected.assistant_state}
          </b>
          <p className="preserve">{selected.assistant_answer}</p>
          {selected.assistant_state === "done" && p.canEdit && (
            <button
              onClick={() => edit("Discussion", selected.assistant_answer)}
            >
              Review interpretation
            </button>
          )}
        </div>
      )}
      {selected.plan.model === "codex" && !selected.assistant && (
        <button onClick={() => p.go("Running Jobs")}>
          Review Codex sharing in Running Jobs
        </button>
      )}
      <a
        className="button"
        href={"/api/reports/" + p.task.id + "/" + selected.id + "/word"}
      >
        Download study draft with figures (.docx)
      </a>
      <a href={"/api/reports/" + p.task.id + "/" + selected.id}>
        Download report and run details
      </a>
    </div>
  );
}
