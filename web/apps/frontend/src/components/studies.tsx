import { useEffect, useState } from "react";
import {
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  ClipboardCheck,
  Database,
  ListChecks,
  Play,
  RotateCcw,
  Search,
  Sparkles,
  X,
  Dna,
  ChartColumn,
  Layers,
  FileSpreadsheet,
  Microscope,
  ScanSearch,
  ChevronRight,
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
  p.change({ card: c?.id, fields: [], previous: undefined, focus: undefined });
  p.setEvidence("");
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function cardsFor(p: Panel, category: string) {
  return (p.lib.studies as Item[]).filter(
    (c) =>
      (c.area === category || c.category === category) &&
      (category !== "Statistics & Visualization" || c.area === p.lib.areas[1]),
  );
}
function selectedFiles(p: Panel) {
  return p.flow.selected
    .map((id) => p.files.find((f) => f.id === id))
    .filter((f): f is Item => !!f);
}
export function Areas(p: Panel) {
  const icons = [
    Microscope,
    Layers,
    Dna,
    ScanSearch,
    FileSpreadsheet,
    ChartColumn,
  ];
  const files = selectedFiles(p);
  const [profile, choose] = useState(
    p.lib.areas.includes(p.area) ? p.area : p.lib.areas[0],
  );
  function pick(category: string) {
    const a = p.lib.areas.includes(category)
      ? category
      : category === "Comparative Genomics"
        ? profile
        : category;
    p.choose(a);
    p.selectModel("");
    p.change({
      category,
      card: undefined,
      previous: undefined,
      review: undefined,
      fields: [],
      instructions: "",
      focus: undefined,
    });
    p.go("Analysis Library");
  }
  return (
    <>
      <div className="row between">
        <p>
          {files.length} selected ·{" "}
          {Array.from(new Set(files.map(format))).join(", ")}
        </p>
        <button className="link" onClick={() => p.go("Upload Data")}>
          Change files
        </button>
      </div>
      <div className="areaTiles">
        {p.lib.categories.map((a: string, i: number) => {
          const Icon = icons[i];
          const count = cardsFor(p, a).filter((c) =>
            compatible(c, files),
          ).length;
          return (
            <div key={a} className="areaTile">
              <button
                className={p.flow.category === a ? "selected" : ""}
                onClick={() => pick(a)}
                disabled={!files.length}
              >
                <span className="studyIcon">
                  <Icon />
                </span>
                <strong>{a}</strong>
                <span>
                  {count
                    ? count + " compatible " + (count === 1 ? "card" : "cards")
                    : "Browse · change inputs to run"}
                </span>
                <ChevronRight />
              </button>
              {i === 3 && (
                <select
                  aria-label="Comparative analysis profile"
                  value={profile}
                  onChange={(e) => choose(e.target.value)}
                >
                  {p.lib.areas.map((a: string) => (
                    <option key={a}>{a}</option>
                  ))}
                </select>
              )}
            </div>
          );
        })}
      </div>
      {!files.length && (
        <button className="primary" onClick={() => p.go("Upload Data")}>
          Choose inputs first
        </button>
      )}
    </>
  );
}

function Graphic({ card }: { card: Item }) {
  const key = card.key;
  const paired = [
    "storage",
    "layout",
    "comparison",
    "cohort",
    "files",
  ].includes(key);
  const dot = ["agreement", "correlation"].includes(key);
  const sequence = ["reads", "length"].includes(key);
  const grid = key === "heatmap";
  const histogram = key === "distribution";
  const tone = sequence || histogram ? 0 : paired || grid ? 2 : 1;
  return (
    <svg
      className={"graphic tone" + tone}
      viewBox="0 0 320 108"
      aria-hidden="true"
      fill="currentColor"
    >
      {sequence
        ? Array.from({ length: 31 }, (_, i) => {
            const y = 54 + 33 * Math.sin(i / 4);
            return (
              <g key={i}>
                <path
                  d={"M" + (10 + i * 10) + " " + y + " v" + (108 - 2 * y)}
                  stroke="currentColor"
                  opacity=".32"
                />
                <circle cx={10 + i * 10} cy={y} r="3.2" />
                <circle cx={10 + i * 10} cy={108 - y} r="2.6" opacity=".65" />
              </g>
            );
          })
        : grid
          ? Array.from({ length: 65 }, (_, i) => (
              <rect
                key={i}
                x={39 + 19 * (i % 13)}
                y={8 + 19 * Math.floor(i / 13)}
                width="16"
                height="16"
                rx="2"
                opacity={0.23 + 0.7 * Math.abs(Math.sin(i * 0.13 + (i % 13)))}
              />
            ))
          : dot
            ? Array.from({ length: 48 }, (_, i) => (
                <circle
                  key={i}
                  cx={36 + i * 5.3}
                  cy={80 - i * 1.08 + 13 * Math.sin(i * 26.2)}
                  r={3.6}
                  opacity={0.35 + 0.52 * Math.abs(Math.cos(i))}
                />
              ))
            : key === "layout"
              ? Array.from({ length: 6 }, (_, i) => (
                  <g key={i}>
                    <rect
                      x={36}
                      y={14 + i * 14}
                      height={7}
                      width={168 + 60 * Math.cos(i * 1.3)}
                      rx={3}
                    />
                    <rect
                      x={210 + 60 * Math.cos(i * 1.3)}
                      y={14 + i * 14}
                      height={7}
                      width={25}
                      rx={3}
                      opacity=".4"
                    />
                  </g>
                ))
              : histogram
                ? Array.from({ length: 15 }, (_, i) => {
                    const h =
                      8 + Math.round(66 * Math.exp(-Math.pow(i - 6.5, 2) / 13));
                    return (
                      <rect
                        key={i}
                        x={34 + 17 * i}
                        y={91 - h}
                        width="15"
                        height={h}
                        rx="2"
                        opacity={0.5 + h / 160}
                      />
                    );
                  })
                : paired
                  ? Array.from({ length: 6 }, (_, i) => {
                      const h =
                        30 + Math.round(40 * Math.abs(Math.cos(i * 0.86)));
                      return (
                        <g key={i}>
                          <rect
                            x={38 + 42 * i}
                            y={90 - h}
                            height={h}
                            width="13"
                            rx="3"
                          />
                          <rect
                            x={54 + 42 * i}
                            y={90 - h * 0.7}
                            height={h * 0.7}
                            width="13"
                            rx="3"
                            opacity=".45"
                          />
                        </g>
                      );
                    })
                  : [36, 60, 48, 72, 39, 65, 47, 32].map((h, i) => (
                      <g key={i}>
                        <rect
                          x={39 + i * 31}
                          width={18}
                          rx={4}
                          y={94 - h}
                          height={h}
                          opacity=".74"
                        />
                        <circle cx={48 + i * 31} cy={85 - h} r={3} />
                      </g>
                    ))}
    </svg>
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
  const model = p.model;
  const profile = p.area;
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
        <ArrowLeft /> All cards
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
              category: p.flow.category,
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
              p.change({ focus: result.id, fields: result.plan.fields });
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
                onChange={(e) => {
                  const values = Array.from(
                    e.target.selectedOptions,
                    (o) => o.value,
                  );
                  const next = [...(p.flow.fields || previous?.fields || [])];
                  while (next.length <= i) next.push("");
                  next[i] = values[0];
                  p.change({ fields: field === "matrix" ? values : next });
                }}
                multiple={field === "matrix"}
                required
                defaultValue={
                  field === "matrix"
                    ? p.flow.fields || previous?.fields || []
                    : p.flow.fields?.[i] || previous?.fields[i] || ""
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
          {p.lib.models.some((m: Item) => m.id === "codex") &&
            p.lib.areas.includes(p.area) &&
            !p.models.some((m) => m.id === "codex") && (
              <small>
                Original session unavailable for this task. Check the private
                task and workstation link in Administration, or use local Qwen.
              </small>
            )}
          <label>
            Task assistant
            <select
              value={model}
              onChange={(e) => p.selectModel(e.target.value)}
            >
              {p.models.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.label}
                  {m.online ? "" : " (offline)"}
                </option>
              ))}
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
            Only the local worker performs the fixed steps. You can discuss the
            plan in the next step and request writing in step 6.
          </small>
          <div className="row between">
            <button
              className="primary"
              disabled={!p.canEdit || busy || (!!fields.length && !cols.length)}
            >
              Continue to run <ArrowRight />
            </button>
          </div>
        </form>
      )}
    </>
  );
}

export function StudyLibrary(p: Panel) {
  const files = selectedFiles(p);
  const category = p.flow.category || "";
  const all = cardsFor(p, category);
  const current = all.find((c) => c.id === p.flow.card);
  const [filter, search] = useState(""),
    [match, restrict] = useState(() => all.some((c) => compatible(c, files))),
    [page, setPage] = useState(0),
    [size, resize] = useState(3);
  useEffect(() => {
    function render() {
      resize(innerWidth < 700 ? 1 : innerWidth < 1050 ? 2 : 3);
    }
    render();
    window.addEventListener("resize", render);
    return () => window.removeEventListener("resize", render);
  }, []);
  if (current)
    return <Configure key={current.id} p={p} c={current} files={files} />;
  const cards = all.filter(
    (c) =>
      (!match || compatible(c, files)) &&
      [c.body.title, c.body.question, c.body.citation, ...c.formats]
        .join(" ")
        .toLowerCase()
        .includes(filter.toLowerCase()),
  );
  const pages = Math.ceil(cards.length / size),
    index = Math.max(0, Math.min(page, pages - 1));
  return (
    <>
      <div className="row between">
        <div>
          <strong>{category}</strong>
          <small>{files.map((f) => f.name).join(" · ")}</small>
        </div>
        <button onClick={() => p.go("Select Analysis")}>
          <Database /> Change analysis
        </button>
      </div>
      <div className="row between libraryFilter">
        <label className="searchField">
          <Search />
          <input
            type="search"
            placeholder="Search cards or sources"
            value={filter}
            onChange={(e) => {
              search(e.target.value);
              setPage(0);
            }}
          />
        </label>
        <label>
          <input
            type="checkbox"
            checked={match}
            onChange={(e) => {
              restrict(e.target.checked);
              setPage(0);
            }}
          />{" "}
          Compatible only
        </label>
      </div>
      <div className="carousel">
        <button
          className="turn"
          aria-label="Previous cards"
          disabled={index === 0}
          onClick={() => setPage(index - 1)}
        >
          <ArrowLeft />
        </button>
        <div className="cards studies" key={index}>
          {cards.slice(index * size, (index + 1) * size).map((c) => (
            <button
              key={c.id}
              className="box stack studyCard"
              onClick={() => inspect(p, c)}
            >
              <Graphic card={c} />
              <div className="row between">
                <small>
                  {c.stages.length} steps · v{c.version}
                </small>
                <span className={compatible(c, files) ? "tag" : "muted"}>
                  {compatible(c, files) ? "Compatible" : "Change inputs"}
                </span>
              </div>
              <strong>{c.body.title}</strong>
              <p>{c.body.question}</p>
              <div className="bottom stack">
                <small>
                  {c.formats.join(" / ")} · {c.body.chart}
                </small>
                <small>{c.body.doi || c.body.source}</small>
                <span className="row">
                  View steps <ArrowRight />
                </span>
              </div>
            </button>
          ))}
          {!cards.length && (
            <div className="box empty">
              <h3>No matching cards</h3>
              <p>Try a different analysis or change files.</p>
              <button
                onClick={() => {
                  restrict(false);
                  search("");
                }}
              >
                Clear filters
              </button>
            </div>
          )}
        </div>
        <button
          className="turn"
          aria-label="Next cards"
          disabled={index >= pages - 1}
          onClick={() => setPage(index + 1)}
        >
          <ArrowRight />
        </button>
      </div>
      <div className="pager">
        {Array.from({ length: pages }, (_, i) => (
          <button
            key={i}
            aria-label={"Card page " + (i + 1)}
            aria-pressed={i === index}
            onClick={() => setPage(i)}
          />
        ))}
        <small>{cards.length} cards</small>
      </div>
    </>
  );
}
export function repeat(p: Panel, r: Item, review?: Item) {
  const plan = r.plan;
  p.choose(plan.profile);
  p.selectModel(r.assistant_model || plan.model);
  p.change({
    previous: r,
    category: plan.category || plan.card.category,
    fields: plan.fields,
    review: review?.id ?? r.review,
    card: plan.card.id,
    selected: plan.files.map((f: Item) => f.id),
    instructions: (review?.body.original || plan.instructions).slice(0, 1500),
    focus: undefined,
  });
  p.go("Analysis Library");
}

function RequestAction({
  p,
  r,
  draft = false,
}: {
  p: Panel;
  r: Item;
  draft?: boolean;
}) {
  const [preview, set] = useState<Item>(),
    [busy, wait] = useState(false),
    [consult, toggle] = useState(p.user.preferences.assistant !== false),
    [extras, include] = useState<string[]>([]);
  const path = "chat/" + p.task.id;
  const question = draft
    ? "Use separate Markdown headings for each section. Draft Materials and Methods, Results, Discussion and References" +
      (extras.length ? ", plus " + extras.join(", ") : "") +
      ". Use the attached evidence only. Cite table numbers and only verified sources. State limitations and identify any missing references."
    : "Review the selected study plan. Summarize the expected tables and figures and what they can establish. Do not claim it has run.";
  const payload = {
    model: p.model,
    area: r.plan.profile,
    question,
    use_session: !!r.plan.guidance,
    ...(draft
      ? { evidence: r.artifacts.outputs[0], study: r.id }
      : { plan_id: r.id }),
  };
  async function submit(approval?: string) {
    wait(true);
    try {
      const ask = draft || consult;
      if (ask && p.model === "codex" && !approval) {
        set(await request(path + "/preview", payload));
        return;
      }
      const q = approval
        ? { ...payload, approval, cloud_consent: true, history_consent: true }
        : payload;
      const result = draft
        ? await p.act(path, q, "Manuscript requested")
        : await p.act(
            "runs/" + p.task.id + "/" + r.id + "/approve",
            ask ? { consultation: q } : {},
          );
      set(undefined);
      if (!result) return;
    } catch (e) {
      p.showError(e);
    } finally {
      wait(false);
    }
  }
  return (
    <div className="stack requestAction">
      {draft ? (
        <>
          <p>
            Generate Methods, Results, Discussion and References from the
            selected evidence. Review the draft before saving sections.
          </p>
          <div className="row">
            {["Abstract", "Introduction", "Conclusion"].map((x) => (
              <label key={x}>
                <input
                  type="checkbox"
                  checked={extras.includes(x)}
                  onChange={(e) =>
                    include(
                      e.target.checked
                        ? [...extras, x]
                        : extras.filter((y) => y !== x),
                    )
                  }
                />{" "}
                {x}
              </label>
            ))}
          </div>
        </>
      ) : (
        <label>
          <input
            type="checkbox"
            checked={consult}
            onChange={(e) => toggle(e.target.checked)}
          />{" "}
          Ask {modelName(p, p.model)} to review this plan in chat
        </label>
      )}
      <button className="primary" disabled={busy} onClick={() => submit()}>
        {draft ? <Sparkles /> : <Play />}
        {draft
          ? r.assistant_state === "done"
            ? "Generate again"
            : "Generate Manuscript"
          : "Run Analysis"}
      </button>
      {(consult || draft) && p.model === "codex" && (
        <small>
          Review what goes to the original {r.plan.profile} session before
          continuing.
        </small>
      )}
      {preview && (
        <CloudPreview
          data={preview}
          busy={busy}
          close={() => set(undefined)}
          approve={() => submit(preview.approval)}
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
        {plan.files.length} {plan.files.length === 1 ? "file" : "files"} ·{" "}
        {modelName(p, p.model)}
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
      <div className="brief stack">
        <strong>Run instructions</strong>
        <p>
          Use{" "}
          {plan.files.map((f: Item) => f.name + " v" + f.version).join(", ")}{" "}
          from this task’s Upload Data. {c.stages[2].description} Save tables to
          Outputs and charts to Figures.
        </p>
        {plan.fields.length > 0 && <p>Columns · {plan.fields.join(", ")}</p>}
        {plan.instructions && <p className="preserve">{plan.instructions}</p>}
        <small>
          The local worker performs the calculation. Chat can review the plan
          and help with writing. It cannot control the worker.
        </small>
      </div>
      {proposed && p.canEdit && <RequestAction p={p} r={r} />}
      <details>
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
      <div className="row">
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
                {["Outputs", "Figures", "Manuscript"][i]}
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
    </div>
  );
}

export function Jobs(p: Panel & { history?: boolean }) {
  const active = p.runs.find((r) => r.id === p.flow.focus);
  if (!p.history)
    return (
      <>
        {!p.lib.compute && (
          <div className="warn">
            Local worker offline. Approved runs will wait.
          </div>
        )}
        {active ? (
          <RunPanel key={active.id} p={p} r={active} />
        ) : (
          <button onClick={() => p.go("Select Card")}>
            Select a card first
          </button>
        )}
      </>
    );
  return (
    <>
      <div className="row between">
        <h3>
          <ListChecks /> Plans and runs
        </h3>
        <button
          onClick={() => {
            p.resetFlow();
            p.go("Upload Data");
          }}
        >
          New analysis
        </button>
      </div>
      {p.runs.map((r) => (
        <button
          key={r.id}
          className="box row between"
          onClick={() => {
            p.change({ focus: r.id });
            p.go("Run Analysis");
          }}
        >
          <span>
            #{r.id} · {r.plan.card.body.title}
          </span>
          <small>{date(r.created)}</small>
          <span className="tag">{r.state}</span>
          <ChevronRight />
        </button>
      ))}
    </>
  );
}

function manuscriptParts(text: string, sections: string[]) {
  const parts: { section: string; text: string }[] = [];
  let active: (typeof parts)[number] | undefined;
  for (const line of text.split(/\r?\n/)) {
    const label = line
      .replace(/^#{1,6}\s+/, "")
      .replaceAll("**", "")
      .replace(/^\d+\.\s+/, "")
      .replace(/:$/, "")
      .trim();
    const section =
      sections.find((s) => s.toLowerCase() === label.toLowerCase()) ||
      (/^(methods|methodology)$/i.test(label) ? "Materials and Methods" : "");
    if (section) {
      active = { section, text: "" };
      parts.push(active);
    } else if (/^#{1,2}\s+/.test(line)) active = undefined;
    else if (active) active.text += line + "\n";
  }
  return parts.filter((p) => p.text.trim());
}

export function Reports(p: Panel) {
  const runs = p.runs.filter((r) => r.state === "completed");
  const selected = runs.find((r) => r.id === p.flow.focus) || runs[0];
  useEffect(() => {
    if (selected && selected.id !== p.flow.focus)
      p.change({ focus: selected.id });
  }, [selected?.id, p.flow.focus]);
  if (!selected) return <p>Complete a run to generate a manuscript.</p>;
  const parts = manuscriptParts(selected.assistant_answer || "", p.sections);
  const edit = (section: string, text: string) => {
    p.setSection(section);
    p.setDraft({
      answer: text,
      section,
      model: selected.assistant_model,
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
      <h3>Run evidence</h3>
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
        {modelName(p, p.model)} · Tables {selected.artifacts.outputs.join(", ")}{" "}
        · Review drafts before adding them to your report.
      </small>
      {p.canEdit &&
        !["queued", "running"].includes(selected.assistant_state) && (
          <RequestAction key={selected.id} p={p} r={selected} draft />
        )}
      <details>
        <summary>Measurements, methods and limitations</summary>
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
      </details>
      {selected.assistant_state && (
        <div className="callout">
          <b>
            {modelName(p, selected.assistant_model || selected.plan.model)} ·{" "}
            {selected.assistant_state}
          </b>
          <p className="preserve">{selected.assistant_answer}</p>
          {selected.assistant_state === "done" && p.canEdit && (
            <div className="row">
              {parts.length ? (
                parts.map((part, i) => (
                  <button
                    key={i}
                    onClick={() => edit(part.section, part.text.trim())}
                  >
                    Review {part.section}
                  </button>
                ))
              ) : (
                <button
                  onClick={() =>
                    edit(p.section || "Results", selected.assistant_answer)
                  }
                >
                  Review in editor
                </button>
              )}
            </div>
          )}
        </div>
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
