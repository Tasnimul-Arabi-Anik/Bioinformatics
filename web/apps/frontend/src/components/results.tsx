import { useState, useEffect } from "react";
import {
  UploadCloud,
  FileText,
  ArrowDownToLine,
  ChartColumn,
  Sparkles,
  ArrowUpDown,
  ArrowRight,
} from "lucide-react";
import {
  Panel,
  Item,
  request,
  bytes,
  date,
  outputName,
  values,
  latest,
} from "@/lib/workspace";

export function Table({
  data,
  sort,
}: {
  data: Item;
  sort?: (s: string) => void;
}) {
  return (
    <div className="table">
      <table>
        <thead>
          <tr>
            {data.columns.map((x: string, i: number) => (
              <th key={i}>
                {sort ? (
                  <button className="link" onClick={() => sort(x)}>
                    {x}
                    <ArrowUpDown size={13} />
                  </button>
                ) : (
                  x
                )}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {data.rows.map((r: any[], i: number) => (
            <tr key={i}>
              {r.map((v, j) => (
                <td key={j}>
                  {typeof v === "number" ? +v.toPrecision(6) : (v ?? "—")}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
export function Upload(p: Panel & { imports: Item[] }) {
  const [id, pick] = useState(""),
    [preview, set] = useState<Item>(),
    [page, move] = useState(0),
    [sort, order] = useState(""),
    [desc, reverse] = useState(false),
    [q, search] = useState("");
  const [busy, setBusy] = useState(false),
    [drag, hover] = useState(false),
    [notice, say] = useState("");
  const path = "storage/" + p.task.id,
    selected = p.files.find((f) => f.id === id);
  function choose(fid: string) {
    pick(fid);
    move(0);
    order("");
    search("");
    set(undefined);
  }
  useEffect(() => {
    let active = true;
    if (selected && /\.(csv|tsv|xlsx)$/i.test(selected.name)) {
      const timer = setTimeout(
        () =>
          request(
            path +
              "/" +
              id +
              "/preview?" +
              new URLSearchParams({
                sort,
                page: String(page),
                desc: String(desc),
                q,
              }),
          )
            .then((d) => active && set(d))
            .catch(p.showError),
        200,
      );
      return () => {
        active = false;
        clearTimeout(timer);
      };
    }
  }, [path, page, id, q, sort, desc, selected?.name]);
  const [progress, progressTo] = useState(0);
  async function send(batch: File[]) {
    if (!batch.length || busy || !p.canEdit) return;
    setBusy(true);
    const ids: string[] = [];
    let duplicates = 0;
    try {
      for (const file of batch) {
        const start = path + "/transfers";
        const session = await request(start, {
          name: file.name,
          size: file.size,
        });
        const url = start + "/" + session.id;
        const size = session.chunk_size;
        for (let offset = 0; offset < file.size; offset += size) {
          progressTo(offset / file.size);
          say(
            (offset < session.received
              ? "Checking saved chunks · "
              : "Uploading · ") +
              file.name +
              " (" +
              (ids.length + 1) +
              "/" +
              batch.length +
              ")",
          );
          const chunk = file.slice(offset, offset + size);
          const hash = Array.from(
            new Uint8Array(
              await crypto.subtle.digest("SHA-256", await chunk.arrayBuffer()),
            ),
          )
            .map((x) => x.toString(16).padStart(2, "0"))
            .join("");
          if (offset < session.received) {
            if (session.chunks[offset / size] !== hash)
              throw new Error(
                "File differs from the partial upload. Discard it or choose the original file.",
              );
          } else {
            const data = new FormData();
            data.append("file", chunk);
            const result = await request(url + "/chunk?offset=" + offset, data);
            if (result.sha !== hash)
              throw new Error(
                "Chunk verification failed. Discard this transfer and retry.",
              );
          }
        }
        progressTo(1);
        say("Validating " + file.name + "…");
        const result = await request(url + "/finish", {});
        ids.push(result.id);
        if (result.duplicate) duplicates++;
      }
      say(
        ids.length +
          (ids.length === 1 ? " file checked" : " files checked") +
          (duplicates ? " · " + duplicates + " duplicates reused" : ""),
      );
    } catch (error: any) {
      say(error.message);
      p.showError(error);
    } finally {
      await p.refresh();
      if (ids.length) {
        choose(ids[0]);
        p.change({
          selected: Array.from(new Set(ids)),
          card: undefined,
          previous: undefined,
        });
      }
      setBusy(false);
    }
  }
  return (
    <>
      {p.canEdit && (
        <>
          <label
            className={"drop " + (drag ? "active" : "")}
            onDragOver={(e) => {
              e.preventDefault();
              hover(true);
            }}
            onDragLeave={() => hover(false)}
            onDrop={(e) => {
              e.preventDefault();
              hover(false);
              send(Array.from(e.dataTransfer.files));
            }}
          >
            <UploadCloud size={31} />
            <strong>{busy ? "Uploading…" : "Drop files here or browse"}</strong>
            <span>FASTA or FASTQ · plain or gzip · up to 20 GB</span>
            <small>CSV, TSV, XLSX, PNG, JPEG or PDF · up to 32 MiB</small>
            <small>
              Reselect the same files to resume an interrupted transfer.
            </small>
            <input
              type="file"
              hidden
              disabled={busy}
              multiple
              accept=".fa,.fna,.faa,.fasta,.fastq,.fq,.gz,.csv,.tsv,.xlsx,.png,.jpg,.jpeg,.pdf"
              onChange={(e) => {
                if (e.target.files?.length) send(Array.from(e.target.files));
                e.target.value = "";
              }}
            />
          </label>
          {!!p.imports.length && (
            <details className="box">
              <summary>Approved imports</summary>
              {p.imports.map((f) => (
                <button
                  key={f.id}
                  onClick={() =>
                    p.act(path + "/import", { id: f.id }, "Import checked")
                  }
                >
                  {f.name}
                </button>
              ))}
            </details>
          )}
          {notice && (
            <div role="status">
              {notice}
              {busy && <progress value={progress} max={1} />}
            </div>
          )}
          {!busy &&
            p.transfers.map((x) => (
              <div key={x.id} className="box row between">
                <div>
                  {x.name}
                  <small>
                    Partial upload · {bytes(x.received)} of {bytes(x.size)}
                  </small>
                </div>
                <button
                  onClick={() =>
                    p.act(
                      path + "/transfers/" + x.id + "/discard",
                      {},
                      "Transfer discarded",
                    )
                  }
                >
                  Discard transfer
                </button>
              </div>
            ))}
        </>
      )}
      <div className="box">
        <div className="row between">
          <h3>Samples & files · {p.files.length}</h3>
          {!!p.files.length && (
            <button
              className="primary"
              disabled={busy || !p.flow.selected.length}
              onClick={() => p.go("Select Analysis")}
            >
              Select Analysis <ArrowRight />
            </button>
          )}
        </div>
        {!p.files.length && (
          <p>Upload one or more files to find compatible studies.</p>
        )}
        {p.files.map((f) => (
          <div
            className={"line row " + (f.id === id ? "chosen" : "")}
            key={f.id}
          >
            <input
              type="checkbox"
              aria-label={"Select " + f.name}
              checked={p.flow.selected.includes(f.id)}
              onChange={(e) =>
                p.change({
                  selected: e.target.checked
                    ? [...p.flow.selected, f.id]
                    : p.flow.selected.filter((x) => x !== f.id),
                  card: undefined,
                  previous: undefined,
                })
              }
            />
            <FileText />
            <button className="link grow" onClick={() => choose(f.id)}>
              {f.sample ? f.sample + " · " : ""}
              {f.name} · v{f.version}
            </button>
            <small>
              {f.inspection?.format} · {bytes(f.bytes)} · {date(f.created)}
            </small>
            <a aria-label="Download input" href={"/api/" + path + "/" + f.id}>
              <ArrowDownToLine />
            </a>
          </div>
        ))}
      </div>
      {selected && (
        <div className="box stack">
          <h3>
            {selected.name} · v{selected.version}
          </h3>
          <small>
            {selected.origin} · SHA-256 {selected.sha}
          </small>
          {selected.inspection?.records && (
            <div className="metrics">
              {[
                ["Records", selected.inspection.records],
                ["Shortest", selected.inspection.minimum],
                ["Longest", selected.inspection.maximum],
              ].map(([label, n]) => (
                <div key={label} className="box">
                  <div>
                    <small>{label}</small>
                    <b>{n.toLocaleString()}</b>
                  </div>
                </div>
              ))}
            </div>
          )}
          {p.canEdit && (
            <form
              key={selected.id}
              className="row"
              onSubmit={(e) => {
                e.preventDefault();
                p.act(
                  "samples/" + p.task.id + "/" + selected.id,
                  values(e.currentTarget),
                  "Sample saved",
                );
              }}
            >
              <label className="grow">
                Sample label
                <input
                  name="sample"
                  maxLength={80}
                  defaultValue={selected.sample}
                />
              </label>
              <label className="grow">
                Group
                <input
                  name="cohort"
                  maxLength={80}
                  defaultValue={selected.cohort}
                />
              </label>
              <button>Save sample</button>
            </form>
          )}
          {preview && (
            <>
              <input
                placeholder="Filter rows"
                value={q}
                onChange={(e) => {
                  search(e.target.value);
                  move(0);
                }}
              />
              <Table
                data={preview}
                sort={(s) => {
                  reverse(sort === s && !desc);
                  order(s);
                  move(0);
                }}
              />
              <div className="row between">
                <button disabled={!page} onClick={() => move(page - 1)}>
                  Previous
                </button>
                {preview.total} rows · Page {page + 1}
                <button
                  disabled={(page + 1) * 25 >= preview.total}
                  onClick={() => move(page + 1)}
                >
                  Next
                </button>
              </div>
            </>
          )}
        </div>
      )}
    </>
  );
}

export function Outputs(p: Panel) {
  const focus = p.flow.focus;
  const outputs = focus
    ? p.outputs.filter((o) => o.body.run === focus)
    : p.outputs;
  return (
    <>
      <h3>Saved outputs · {outputs.length}</h3>
      {focus && (
        <div className="row between">
          <h3>Run #{focus}</h3>
          <button onClick={() => p.change({ focus: undefined })}>
            All results
          </button>
        </div>
      )}
      {!outputs.length && (
        <div className="box">
          <h3>No results yet</h3>
          <p>Choose a card and approve a plan to save results here.</p>
          <button onClick={() => p.go("Select Analysis")}>
            View analysis cards
          </button>
        </div>
      )}
      {[...outputs].reverse().map((o) => {
        const b = o.body;
        return (
          <div key={o.id} className="box stack">
            <div className="row between">
              <span className="tag">{b.card.area}</span>
              <small>{date(o.created)}</small>
            </div>
            <h3>{outputName(o)}</h3>
            <small>
              {b.run && "Run #" + b.run + " · "}
              {b.files?.length > 1
                ? b.files.length + " files"
                : b.file.name + " · input v" + b.file.version}{" "}
              · card v{b.card.version}
            </small>
            <Table data={b} />
            <p>{b.note}</p>
            <details>
              <summary>Provenance</summary>
              {(b.files || [b.file]).map((f: Item, i: number) => (
                <p key={f.id}>
                  S{i + 1} · {f.name} v{f.version} · SHA-256 {f.sha}
                </p>
              ))}
              <p>{b.card.software}</p>
              <p>
                {b.card.body.citation} · {b.card.body.doi}
              </p>
            </details>
            <div className="row">
              <a
                className="button"
                href={"/api/outputs/" + p.task.id + "/" + o.id}
              >
                CSV
              </a>
              {b.run && (
                <button
                  onClick={() => {
                    p.change({ focus: b.run });
                    p.go("Figures");
                  }}
                >
                  View figures
                </button>
              )}
              <button
                disabled={!p.canEdit}
                onClick={() => {
                  p.setEvidence(String(o.id));
                  p.go("Figures");
                }}
              >
                <ChartColumn /> Create figure
              </button>
              <button
                onClick={() => {
                  p.setEvidence(String(o.id));
                  p.openChat(
                    "Explain table #" + o.id + " and outline its limitations.",
                  );
                }}
              >
                <Sparkles /> Interpret
              </button>
            </div>
          </div>
        );
      })}
    </>
  );
}

function FigureEditor({ p, o, r }: { p: Panel; o: Item; r?: Item }) {
  const b = r?.body || {},
    [display, set] = useState(r),
    [busy, save] = useState(false);
  return (
    <div className="box stack">
      <h3>
        {r ? "Figure " + b.number : "Create figure"} · {outputName(o)}
      </h3>
      {display && (
        <>
          <img
            alt={display.body.caption || "Result chart"}
            src={
              "/api/figures/" +
              p.task.id +
              "/" +
              display.id +
              "/png?preview=true"
            }
          />
          <p>{display.body.caption}</p>
          <div className="row">
            <span className="tag">
              {display.body.collection} · v{display.version}
            </span>
            {["png", "svg", "pdf"].map((x) => (
              <a
                key={x}
                className="button"
                href={"/api/figures/" + p.task.id + "/" + display.id + "/" + x}
              >
                {x.toUpperCase()}
              </a>
            ))}
          </div>
        </>
      )}
      {p.canEdit && (
        <details open={!r}>
          <summary>
            {r ? "Edit labels and collection" : "Figure settings"}
          </summary>
          <form
            className="stack"
            onSubmit={async (e) => {
              e.preventDefault();
              save(true);
              const f = values(e.currentTarget);
              const x = await p.act(
                "figures/" + p.task.id,
                {
                  ...f,
                  key: r?.key || "",
                  base: r?.version || 0,
                  output: o.id,
                  dpi: +f.dpi,
                  height: +f.height,
                  width: +f.width,
                },
                "Figure saved",
              );
              save(false);
              if (x) {
                set(x);
                if (!r) p.setEvidence("");
              }
            }}
          >
            <div className="grid2">
              <label>
                Number
                <input
                  name="number"
                  required
                  defaultValue={
                    b.number || String(latest(p.records, "figure").length + 1)
                  }
                />
              </label>
              <label>
                Collection
                <select name="collection" defaultValue={b.collection || "all"}>
                  <option value="all">Library only</option>
                  <option value="manuscript">Manuscript</option>
                  <option value="supplementary">Supplementary</option>
                </select>
              </label>
              {["xlabel", "ylabel", "legend"].map((k, i) => (
                <label key={k}>
                  {["X label", "Y label", "Legend"][i]}
                  <input
                    name={k}
                    defaultValue={
                      b[k] ??
                      (i === 0
                        ? o.body.fields[0]
                        : i === 1
                          ? o.body.fields[1] || "Value"
                          : "")
                    }
                  />
                </label>
              ))}
              <label>
                Color
                <input
                  type="color"
                  name="color"
                  defaultValue={b.color || "#137d72"}
                />
              </label>
              {["width", "height"].map((k) => (
                <label key={k}>
                  {k} (in)
                  <input
                    type="number"
                    min={3}
                    max={12}
                    step=".1"
                    name={k}
                    defaultValue={b[k] || (k === "width" ? 7 : 4)}
                  />
                </label>
              ))}
              <label>
                Resolution (dpi)
                <select name="dpi" defaultValue={b.dpi || 300}>
                  <option>300</option>
                  <option>600</option>
                </select>
              </label>
            </div>
            <label>
              Caption
              <textarea name="caption" defaultValue={b.caption} />
            </label>
            <button disabled={busy} className="primary">
              Save figure
            </button>
          </form>
        </details>
      )}
    </div>
  );
}
export function Figures(p: Panel) {
  const [tab, pick] = useState("all"),
    list = latest(p.records, "figure")
      .filter(
        (r) =>
          (tab === "all" || r.body.collection === tab) &&
          (!p.flow.focus ||
            p.outputs.find((x) => x.id === r.body.output)?.body.run ===
              p.flow.focus),
      )
      .reverse();
  const o = p.outputs.find((x) => String(x.id) === p.evidence);
  return (
    <>
      <div className="row">
        {p.flow.focus && (
          <button onClick={() => p.change({ focus: undefined })}>
            Show all runs
          </button>
        )}
        {["all", "manuscript", "supplementary"].map((x) => (
          <button
            key={x}
            className={x === tab ? "selected" : ""}
            onClick={() => pick(x)}
          >
            {x}
          </button>
        ))}
      </div>
      {p.canEdit && (
        <label>
          New figure from saved evidence
          <select
            value={p.evidence}
            onChange={(e) => p.setEvidence(e.target.value)}
          >
            <option value="">Choose an output</option>
            {p.outputs.map((x) => (
              <option key={x.id} value={x.id}>
                {outputName(x)}
              </option>
            ))}
          </select>
        </label>
      )}
      {p.canEdit && o && <FigureEditor key={o.id} p={p} o={o} />}
      {list.map((r) => (
        <FigureEditor
          key={r.id}
          p={p}
          r={r}
          o={p.outputs.find((o) => o.id === r.body.output)!}
        />
      ))}
      {!list.length && <p>No figures in this collection.</p>}
    </>
  );
}
