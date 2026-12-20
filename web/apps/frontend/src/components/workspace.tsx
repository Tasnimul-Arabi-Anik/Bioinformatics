"use client";
import { useEffect, useRef, useState } from "react";
import {
  Archive,
  ArrowRight,
  ChevronDown,
  Folder,
  FolderPlus,
  FolderOpen,
  Settings2,
  LogOut,
  MessageCircle,
  MessageSquareText,
  MessagesSquare,
  ShieldCheck,
  X,
  Plus,
  ArrowLeft,
  Ellipsis,
  Check,
  ChevronRight,
} from "lucide-react";
import { Assistant, FeedbackForm } from "./chat";
import { Login, Brand, Admin, Settings } from "./account";
import { StudyLibrary, Jobs, Reports, Areas } from "./studies";
import { Upload, Figures, Outputs } from "./results";
import { Manuscript, Reviews, References, Package } from "./writing";
import {
  Action,
  Item,
  Panel,
  Flow,
  latest,
  request,
  bytes,
  date,
  values,
} from "@/lib/workspace";

const steps = [
  "Upload Data",
  "Select Analysis",
  "Select Card",
  "Run Analysis",
  "Outputs & Figures",
  "Manuscript",
];
const destinations: Record<string, string> = {
  "Data & Samples": "1",
  "Analysis Library": "3",
  "Running Jobs": "4",
  Results: "5",
  Figures: "figures",
  "Research Reports": "6",
  "Reviewer Comments": "review",
  References: "references",
};
const extra: Record<string, number> = {
  figures: 5,
  history: 5,
  references: 6,
  editor: 6,
};
const empty = { files: [], members: [], records: [], transfers: [], runs: [] };
const fresh: Flow = { selected: [], instructions: "" };
function navigate(location: string) {
  window.location.hash = location;
}
function route() {
  return window.location.hash.slice(1).split("/");
}
function TaskSettings({
  task,
  members,
  act,
}: {
  task: Item;
  members: Item[];
  act: Action;
}) {
  return (
    <details className="box">
      <summary>Task settings and sharing</summary>
      <form
        className="stack"
        onSubmit={(e) => {
          e.preventDefault();
          const f = values(e.currentTarget);
          act(
            "projects/" + task.id,
            { ...f, archived: !!f.archived },
            "Task updated",
          );
        }}
      >
        <div className="grid2">
          <label>
            Task name
            <input required name="title" defaultValue={task.title} />
          </label>
          <label>
            Folder
            <input name="folder" defaultValue={task.folder} />
          </label>
        </div>
        <div className="row">
          <label>
            <input
              type="checkbox"
              name="archived"
              defaultChecked={task.archived}
            />{" "}
            Archive task
          </label>
          <button>Update task</button>
        </div>
      </form>
      <h4>Share with a registered user</h4>
      <p>
        Members will see local chat, saved sections and run instructions.
        Sharing turns off original Codex sessions and hides their private
        replies.
      </p>
      <form
        className="row"
        onSubmit={async (e) => {
          e.preventDefault();
          const f = e.currentTarget;
          if (
            await act(
              "projects/" + task.id + "/share",
              values(f),
              "Access updated",
            )
          )
            f.reset();
        }}
      >
        <input
          type="email"
          required
          placeholder="Researcher email"
          name="email"
        />
        <select name="permission">
          <option value="commenter">Comment only</option>
          <option value="editor">Editor</option>
        </select>
        <button>Share</button>
      </form>
      {members.map((m) => (
        <div className="line row between" key={m.email}>
          {m.email} · {m.permission}
          <button
            onClick={() =>
              act(
                "projects/" + task.id + "/share",
                { email: m.email, permission: "remove" },
                "Access removed",
              )
            }
          >
            Remove
          </button>
        </div>
      ))}
    </details>
  );
}

function TaskList({ data, all }: { data: Item; all: boolean }) {
  const [filter, set] = useState("");
  const [group, choose] = useState("All tasks");
  const tasks = data.tasks
    .filter((t: Item) =>
      all
        ? (t.title + " " + t.folder)
            .toLowerCase()
            .includes(filter.toLowerCase()) &&
          (group === "All tasks" ||
            (group === "Archived"
              ? t.archived
              : !t.archived &&
                (group === "My tasks") === (t.permission === "owner")))
        : !t.archived,
    )
    .slice(0, all ? undefined : 4);
  return (
    <>
      {all && (
        <div className="row between">
          <input
            className="grow"
            type="search"
            aria-label="Search tasks"
            placeholder="Search by task or folder"
            value={filter}
            onChange={(e) => set(e.target.value)}
          />
          <select
            aria-label="Task filter"
            value={group}
            onChange={(e) => choose(e.target.value)}
          >
            {["All tasks", "My tasks", "Shared with me", "Archived"].map(
              (x) => (
                <option key={x}>{x}</option>
              ),
            )}
          </select>
        </div>
      )}
      {(tasks.length > 0 || all) && (
        <section className="taskList box">
          <div className="row between">
            <h3>{all ? "Tasks · " + tasks.length : "Recent tasks"}</h3>
            {!all && (
              <button className="link" onClick={() => navigate("explore")}>
                View all <ArrowRight />
              </button>
            )}
          </div>
          {tasks.map((t: Item) => {
            const n =
              data.stats.find((x: Item) => x.task === t.id)?.outputs || 0;
            return (
              <button
                className="line plain"
                key={t.id}
                onClick={() => navigate("task/" + t.id)}
              >
                {t.archived ? <Archive /> : <Folder />}
                <div className="grow">
                  <strong>{t.title}</strong>
                  <small>
                    {t.folder ? t.folder + " · " : ""}
                    {t.archived
                      ? "Archived"
                      : t.permission === "owner"
                        ? "My task"
                        : "Shared with me"}{" "}
                    · {date(t.updated)}
                  </small>
                </div>
                <span className={n ? "tag" : "muted"}>
                  {n ? n + " output" + (n === 1 ? "" : "s") : "In progress"}
                </span>
                <ChevronRight />
              </button>
            );
          })}
          {!tasks.length && (
            <p>No matching tasks. Try another search or create a task.</p>
          )}
        </section>
      )}
    </>
  );
}

function Home({ data, explore }: { data: Item; explore: boolean }) {
  const create = data.user.role !== "reviewer";
  return (
    <main className="home stack">
      {explore ? (
        <div className="row between">
          <h1>Explore Tasks</h1>
          {create && (
            <button className="primary" onClick={() => navigate("create")}>
              <Plus /> Create Task
            </button>
          )}
        </div>
      ) : (
        <>
          <div className="hero">
            <small className="eyebrow">Bioinformatics workspace</small>
            <h1>What would you like to do?</h1>
          </div>
          <div className="choices">
            {create && (
              <button onClick={() => navigate("create")}>
                <FolderPlus />
                <strong>Create Task</strong>
                <span>Upload files and start an analysis.</span>
                <ArrowRight />
              </button>
            )}
            <button onClick={() => navigate("explore")}>
              <FolderOpen />
              <strong>Explore Tasks</strong>
              <span>Resume work, view results or add reviewer comments.</span>
              <ArrowRight />
            </button>
          </div>
        </>
      )}
      <TaskList key={String(explore)} data={data} all={explore} />
    </main>
  );
}

function CreateTask({ act }: { act: Action }) {
  const [busy, set] = useState(false);
  return (
    <main className="narrow stack">
      <button className="link" onClick={() => navigate("")}>
        <ArrowLeft /> Home
      </button>
      <form
        className="box stack"
        onSubmit={async (e) => {
          e.preventDefault();
          set(true);
          const result = await act("projects", values(e.currentTarget));
          if (result) navigate("task/" + result.id + "/1");
          else set(false);
        }}
      >
        <h1>Create Task</h1>
        <p>Only you can access this task until you share it.</p>
        <label>
          Task name
          <input
            name="title"
            maxLength={140}
            required
            autoFocus
            placeholder="Give your study a name"
          />
        </label>
        <label>
          Folder (optional)
          <input name="folder" maxLength={64} />
        </label>
        <button disabled={busy} className="primary">
          Continue to upload <ArrowRight />
        </button>
      </form>
    </main>
  );
}

function fromRun(r: Item): Flow {
  return {
    category: r.plan.category || r.plan.card.category,
    selected: r.plan.files.map((f: Item) => f.id),
    instructions: r.plan.instructions,
    card: r.card,
    focus: r.id,
    fields: r.plan.fields,
  };
}

function Task({
  data,
  lib,
  info,
  content,
  task,
  sub,
  act,
  refresh,
  tell,
}: {
  data: Item;
  lib: Item;
  info: Item;
  content: Item;
  task: Item;
  sub: string;
  act: Action;
  refresh: () => Promise<void>;
  tell: (v: any) => void;
}) {
  const id = task.id,
    user = data.user,
    runs: Item[] = content.runs;
  const last = runs[0],
    v = content.view;
  const savedStep =
    v?.step || (last ? (last.state === "completed" ? 5 : 4) : 1);
  const step =
    extra[sub] ||
    (Number(sub) >= 1 && Number(sub) <= 6 ? Number(sub) : savedStep);
  const personal = !id,
    review = sub === "review",
    manage = sub === "manage";
  const [flow, update] = useState<Flow>(() =>
    v
      ? {
          selected: v.selected.filter((k: string) =>
            content.files.some((f: Item) => f.id === k),
          ),
          instructions: v.instructions,
          category: v.category,
          fields: v.fields,
          card: v.card || undefined,
          focus: v.focus || undefined,
          review: v.review || undefined,
          previous: runs.find((r) => r.id === v.parent),
        }
      : last
        ? fromRun(last)
        : fresh,
  );
  const [area, chooseArea] = useState<string>(
    v?.profile || last?.plan.profile || lib.areas[1],
  );
  const [chosen, selectModel] = useState<string>(
    v?.model || last?.assistant_model || last?.plan.model || "",
  );
  const [evidence, setEvidence] = useState(""),
    [section, setSection] = useState("Results"),
    [draft, setDraft] = useState<Item | null>(null),
    [prompt, write] = useState(""),
    [chat, show] = useState(false);
  const privateSession =
    task.permission === "owner" &&
    !content.members.length &&
    !task.archived &&
    lib.connections.some((c: Item) => c.area === area && c.ready) &&
    (lib.areas.includes(flow.category) ||
      flow.category === "Comparative Genomics");
  const models: Item[] = lib.models.filter(
    (m: Item) =>
      personal || m.id === lib.model || (privateSession && m.id === "codex"),
  );
  const model =
    models.find((m) => m.id === chosen)?.id ||
    models.find(
      (m) => m.online && m.id === (privateSession ? "codex" : lib.model),
    )?.id ||
    lib.model;
  const focused = runs.find((r) => r.id === flow.focus);
  const canEdit =
    !!id &&
    user.role !== "reviewer" &&
    task.permission !== "commenter" &&
    !task.archived;
  const outputs = latest(content.records, "output");
  const inlineChat =
    !!id && !review && !manage && !task.archived && [4, 6].includes(step);
  const queued = useRef(Promise.resolve());
  const flushView = useRef<() => void>(() => {});
  const view = JSON.stringify({
    step,
    profile: area,
    model,
    category: flow.category || "",
    fields: flow.fields || [],
    selected: flow.selected,
    card: flow.card,
    focus: flow.focus,
    parent: flow.previous?.id,
    review: flow.review,
    instructions: flow.instructions,
  });
  useEffect(() => {
    if (!id || review || manage) return;
    let pending = true;
    const save = () => {
      if (!pending) return;
      pending = false;
      queued.current = queued.current
        .then(() => request("projects/" + id + "/view", JSON.parse(view)))
        .catch(tell);
    };
    flushView.current = save;
    const timer = setTimeout(save, 250);
    window.addEventListener("pagehide", save);
    return () => {
      clearTimeout(timer);
      window.removeEventListener("pagehide", save);
    };
  }, [id, view, review, manage]);
  useEffect(() => {
    const flush = () => flushView.current();
    window.addEventListener("hashchange", flush);
    return () => {
      window.removeEventListener("hashchange", flush);
      flush();
    };
  }, []);
  useEffect(() => {
    const center = () =>
      document
        .querySelector(".steps [aria-current]")
        ?.scrollIntoView({ block: "nearest", inline: "center" });
    window.addEventListener("resize", center);
    return () => window.removeEventListener("resize", center);
  }, []);
  useEffect(() => {
    if (id && !sub) history.replaceState(null, "", "#task/" + id + "/" + step);
    show(false);
    window.scrollTo(0, 0);
    document
      .querySelector(".steps [aria-current]")
      ?.scrollIntoView({ block: "nearest", inline: "center" });
  }, [sub, id]);
  function choose(a: string) {
    chooseArea(a);
    write("");
    setEvidence("");
    setDraft(null);
  }
  function change(patch: Partial<Flow>) {
    if ("selected" in patch && !patch.previous) {
      patch = {
        focus: undefined,
        review: undefined,
        category: undefined,
        fields: [],
        instructions: "",
        ...patch,
      };
      setEvidence("");
      setDraft(null);
      selectModel("");
    }
    if (patch.focus && patch.focus !== flow.focus) {
      const r = runs.find((r) => r.id === patch.focus);
      if (r) {
        choose(r.plan.profile);
        selectModel(r.assistant_model || r.plan.model);
        update({ ...fromRun(r), ...patch });
        return;
      }
    }
    update((old) => ({ ...old, ...patch }));
  }
  function go(v: string) {
    if (v === "Administration") {
      navigate("admin");
      return;
    }
    let target = destinations[v] || String(steps.indexOf(v) + 1);
    if (target === "3" && !flow.category && v !== "Analysis Library")
      target = "2";
    navigate("task/" + id + "/" + target);
  }
  const p: Panel = {
    flow,
    change,
    resetFlow: () => update(fresh),
    model,
    selectModel,
    models,
    refresh,
    choose,
    lib,
    runs,
    transfers: content.transfers,
    newProject: () => navigate("create"),
    task,
    user,
    area,
    records: content.records,
    files: content.files,
    sections: lib.sections,
    canEdit,
    act,
    go,
    showError: tell,
    outputs,
    refs: latest(content.records, "reference"),
    evidence,
    setEvidence,
    section,
    setSection,
    draft: draft?.model === "codex" && !privateSession ? null : draft,
    setDraft,
    openChat: (q) => {
      write(q);
      show(true);
      setTimeout(
        () =>
          document.querySelector<HTMLTextAreaElement>(".ask textarea")?.focus(),
        100,
      );
    },
  };
  const assistant = (
    <Assistant
      key={area + String(privateSession)}
      {...p}
      write={write}
      prompt={prompt}
      tab={step === 6 ? "Research Reports" : ""}
      hide={() => (personal ? navigate("") : show(false))}
      embedded={inlineChat}
    />
  );
  if (personal) return <main className="privateChat">{assistant}</main>;
  const available = [
    true,
    !!flow.selected.length,
    !!flow.category,
    !!focused,
    !!outputs.length || runs.some((r) => r.state !== "proposed"),
    !!outputs.length || !!content.records.length,
  ];
  const completed = [
    !!flow.selected.length,
    !!flow.category,
    !!flow.card,
    focused?.state === "completed",
    !!outputs.length,
    content.records.some((r: Item) => r.kind === "section"),
  ];
  const pathname = "task/" + id + "/";
  return (
    <main className="studio">
      <div className="row taskTitle">
        <button
          className="icon"
          title="Explore Tasks"
          aria-label="Explore Tasks"
          onClick={() => navigate("explore")}
        >
          <ArrowLeft />
        </button>
        <strong className="grow">{task.title}</strong>
        {task.archived && <span className="tag">Archived</span>}
        <button className="plain" onClick={() => go("Reviewer Comments")}>
          <MessagesSquare /> Reviewer Comments
        </button>
        {task.permission === "owner" && (
          <button
            className="icon"
            aria-label="Task settings"
            title="Task settings"
            onClick={() => navigate(pathname + "manage")}
          >
            <Ellipsis />
          </button>
        )}
      </div>
      <div className="steps" role="navigation" aria-label="Analysis steps">
        {steps.map((label, i) => (
          <button
            key={label}
            disabled={!available[i]}
            aria-current={
              !review && !manage && step === i + 1 ? "step" : undefined
            }
            onClick={() => go(label)}
          >
            <span>{i + 1}</span>
            {label}
            {completed[i] && <Check />}
          </button>
        ))}
      </div>
      <div className={"contentGrid" + (inlineChat ? " paired" : "")}>
        <section key={sub} className="stack stage">
          <div className="row between">
            <h1>
              {review
                ? "Reviewer Comments"
                : manage
                  ? "Task settings"
                  : steps[step - 1]}
            </h1>
            {review || manage ? (
              <button onClick={() => navigate(pathname + savedStep)}>
                Back to task
              </button>
            ) : step === 6 ? (
              <Package task={task} />
            ) : (
              step === 4 && (
                <button
                  className="link"
                  onClick={() => navigate(pathname + "history")}
                >
                  Run history
                </button>
              )
            )}
          </div>
          {manage ? (
            task.permission === "owner" && (
              <TaskSettings task={task} act={act} members={content.members} />
            )
          ) : review ? (
            <Reviews {...p} />
          ) : step === 1 ? (
            <Upload {...p} imports={info.imports || []} />
          ) : step === 2 ? (
            <Areas {...p} />
          ) : step === 3 ? (
            <StudyLibrary {...p} />
          ) : step === 4 ? (
            <Jobs {...p} />
          ) : step === 5 ? (
            <>
              <div className="subtabs">
                {[
                  ["5", "Outputs"],
                  ["figures", "Figures"],
                  ["history", "Run History"],
                ].map(([s, label]) => (
                  <button
                    key={s}
                    className={sub === s ? "selected" : ""}
                    onClick={() => navigate(pathname + s)}
                  >
                    {label}
                  </button>
                ))}
              </div>
              {sub === "figures" ? (
                <Figures {...p} />
              ) : sub === "history" ? (
                <Jobs {...p} history />
              ) : (
                <Outputs {...p} />
              )}
              {!!outputs.length && (
                <button
                  className="primary next"
                  onClick={() => go("Manuscript")}
                >
                  Continue to manuscript <ArrowRight />
                </button>
              )}
            </>
          ) : (
            <>
              <div className="subtabs">
                <button
                  className={sub === "references" ? "" : "selected"}
                  onClick={() => go("Manuscript")}
                >
                  Draft & edit
                </button>
                <button
                  className={sub === "references" ? "selected" : ""}
                  onClick={() => go("References")}
                >
                  References
                </button>
              </div>
              {sub === "references" ? (
                <References {...p} />
              ) : (
                <>
                  <Reports {...p} />
                  <h2>Section editor</h2>
                  <Manuscript {...p} />
                </>
              )}
            </>
          )}
        </section>
        {inlineChat
          ? assistant
          : chat && <div className="sideChat">{assistant}</div>}
      </div>
    </main>
  );
}

export function Workspace() {
  const [state, set] = useState<Item | null>(),
    [path, move] = useState<string[]>([]),
    [notice, say] = useState(""),
    [feedback, feedbackOpen] = useState(false),
    [menu, toggle] = useState(false),
    [error, fail] = useState("");
  const seq = useRef(0),
    timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  function tell(message: any) {
    say(message?.message || String(message));
    if (timer.current) clearTimeout(timer.current);
    timer.current = setTimeout(() => say(""), 6000);
  }
  function expire() {
    seq.current++;
    set(null);
    toggle(false);
    feedbackOpen(false);
    say("");
  }
  async function load() {
    const n = ++seq.current;
    const [page, key] = route(),
      id = page === "task" ? key : "";
    try {
      const data = await request("projects");
      const task = data.tasks.find((t: Item) => t.id === id);
      const [lib, info, content] = await Promise.all([
        request("library"),
        data.user.role === "administrator" ? request("admin") : {},
        task ? request("projects/" + id) : empty,
      ]);
      if (n !== seq.current) return;
      if (id && !task) {
        navigate("explore");
        tell("Task unavailable. Check your access.");
      }
      set({ data, lib, info, content, task: task || {}, id: id || "" });
      fail("");
      move(route());
    } catch (e: any) {
      if (n === seq.current) {
        fail(e.message);
        tell(e);
      }
    }
  }
  useEffect(() => {
    document.documentElement.dataset.size =
      localStorage.getItem("bio-text-size") || "normal";
    function sync() {
      toggle(false);
      move(route());
      window.scrollTo(0, 0);
      load();
    }
    window.addEventListener("hashchange", sync);
    window.addEventListener("expired", expire);
    load();
    return () => {
      window.removeEventListener("hashchange", sync);
      window.removeEventListener("expired", expire);
    };
  }, []);
  const pending = state?.content.runs.some((r: Item) =>
    [r.state, r.assistant_state].some((s) => ["queued", "running"].includes(s)),
  );
  useEffect(() => {
    if (!pending) return;
    const t = setInterval(load, 2400);
    return () => clearInterval(t);
  }, [pending]);
  const act: Action = async (path, body, msg) => {
    try {
      const result = await request(path, body);
      await load();
      if (msg) tell(msg);
      return result ?? true;
    } catch (e) {
      tell(e);
      return null;
    }
  };
  if (state === null) return <Login done={() => load()} />;
  if (!state)
    return (
      <main className="login">
        <div>
          <Brand />
          <p>{error || "Opening workspace…"}</p>
          {error && <button onClick={() => load()}>Retry</button>}
        </div>
      </main>
    );
  const { data, lib, info, task, content, id } = state,
    user = data.user;
  const [page, key, sub] = path;
  return (
    <div className="workspace">
      <div className="topbar">
        <div className="row">
          <button
            className="plain"
            onClick={() => navigate("")}
            aria-label="Home"
          >
            <Brand />
          </button>
          <div className="grow" />
          <button className="plain" onClick={() => feedbackOpen(true)}>
            <MessageSquareText /> Feedback
          </button>
          <button
            className="account"
            aria-label="Account"
            aria-expanded={menu}
            onClick={() => toggle(!menu)}
          >
            <span>{user.name[0].toUpperCase()}</span>
            <b>{user.name}</b>
            <ChevronDown />
          </button>
          {menu && (
            <>
              <button
                className="dismiss"
                aria-label="Close menu"
                onClick={() => toggle(false)}
              />
              <div
                className="profileMenu box stack"
                onClick={() => toggle(false)}
              >
                <small>
                  {user.email} · {bytes(data.used)} used
                </small>
                <button onClick={() => navigate("chat")}>
                  <MessageCircle /> Private chat
                </button>
                <button onClick={() => navigate("settings")}>
                  <Settings2 /> Settings
                </button>
                {user.role === "administrator" && (
                  <button onClick={() => navigate("admin")}>
                    <ShieldCheck /> Administration
                  </button>
                )}
                <button
                  onClick={async () => {
                    await request("auth/logout", {});
                    expire();
                    history.replaceState(null, "", window.location.pathname);
                  }}
                >
                  <LogOut /> Sign out
                </button>
              </div>
            </>
          )}
        </div>
      </div>
      {page === "task" || page === "chat" ? (
        (page === "chat" ? !id : !!task.id && key === id) ? (
          <Task
            key={id + user.id}
            data={data}
            task={task}
            content={content}
            lib={lib}
            info={info}
            sub={sub || ""}
            act={act}
            refresh={load}
            tell={tell}
          />
        ) : (
          <main className="narrow">
            <p>{error || "Opening task…"}</p>
          </main>
        )
      ) : page === "create" ? (
        <CreateTask act={act} />
      ) : page === "settings" || page === "admin" ? (
        <main className="inner">
          <h1>{page === "settings" ? "Settings" : "Administration"}</h1>
          {page === "admin" ? (
            user.role === "administrator" && (
              <Admin info={info} act={act} areas={lib.areas} />
            )
          ) : (
            <Settings user={user} act={act} lib={lib} used={data.used} />
          )}
        </main>
      ) : (
        <Home data={data} explore={page === "explore"} />
      )}
      {feedback && (
        <FeedbackForm close={() => feedbackOpen(false)} notify={tell} />
      )}
      {notice && (
        <button className="toast" role="alert" onClick={() => say("")}>
          {notice}
          <X />
        </button>
      )}
    </div>
  );
}
