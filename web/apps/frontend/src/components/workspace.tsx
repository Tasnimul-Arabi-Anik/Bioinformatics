"use client";
import { useEffect, useRef, useState } from "react";
import {
  Activity,
  Archive,
  Bell,
  BookOpen,
  ChartNoAxesCombined,
  ListChecks,
  ArrowRight,
  Database,
  ClipboardList,
  CloudUpload,
  FilePenLine,
  Files,
  Folder,
  FolderPlus,
  HardDrive,
  Images,
  LayoutDashboard,
  LogOut,
  MessageCircle,
  MessagesSquare,
  PanelLeft,
  PanelRight,
  Plus,
  Settings2,
  ShieldCheck,
  Users,
  X,
} from "lucide-react";
import { Assistant, FeedbackForm } from "./chat";
import { Login, Brand, Admin, Settings } from "./account";
import { StudyLibrary, Jobs, Reports, Steps } from "./studies";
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

const nav: [string, typeof Folder][] = [
  ["Dashboard", LayoutDashboard],
  ["My Projects", Folder],
  ["Shared Projects", Users],
  ["Data & Samples", CloudUpload],
  ["Analysis Library", ChartNoAxesCombined],
  ["Running Jobs", ListChecks],
  ["Results", Files],
  ["Figures", Images],
  ["Research Reports", FilePenLine],
  ["References", BookOpen],
  ["Reviewer Comments", MessagesSquare],
  ["AI Assistant", MessageCircle],
  ["Settings", Settings2],
  ["Administration", ShieldCheck],
];
const common = [
  "Dashboard",
  "My Projects",
  "Shared Projects",
  "AI Assistant",
  "Analysis Library",
  "Settings",
  "Administration",
];
const empty = { files: [], members: [], records: [], transfers: [], runs: [] };
const fresh: Flow = { selected: [], instructions: "" };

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
      <summary>Project settings and sharing</summary>
      <form
        className="stack"
        onSubmit={(e) => {
          e.preventDefault();
          const f = values(e.currentTarget);
          act(
            "projects/" + task.id,
            { ...f, archived: !!f.archived },
            "Project updated",
          );
        }}
      >
        <div className="grid2">
          <label>
            Project name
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
            Archive project
          </label>
          <button>Update project</button>
        </div>
      </form>
      <h4>Share with a registered user</h4>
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

export function Workspace() {
  const [flow, setFlow] = useState<Flow>(fresh);
  const change = (patch: Partial<Flow>) =>
    setFlow((old) => ({ ...old, ...patch }));
  const [data, setData] = useState<Item | null>(),
    [lib, library] = useState<Item>(),
    [info, admin] = useState<Item>({}),
    [content, update] = useState<Item>(empty);
  const [id, pick] = useState(""),
    [tab, select] = useState("Dashboard"),
    [area, profile] = useState("Metagenomics"),
    [section, setSection] = useState("Results"),
    [evidence, setEvidence] = useState("");
  const [draft, setDraft] = useState<Item | null>(null),
    [prompt, write] = useState(""),
    [assistant, show] = useState(true),
    [navOpen, toggle] = useState(true),
    [modal, create] = useState(false),
    [events, bell] = useState(false);
  const [feedback, feedbackOpen] = useState(false);
  const [notice, say] = useState(""),
    [failed, fail] = useState(""),
    [filter, search] = useState("");
  const requested = useRef(""),
    seq = useRef(0),
    timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  function tell(msg: any) {
    say(msg?.message || String(msg));
    if (timer.current) clearTimeout(timer.current);
    timer.current = setTimeout(() => say(""), 6000);
  }
  function expire() {
    seq.current++;
    setFlow(fresh);
    feedbackOpen(false);
    requested.current = "";
    setData(null);
    library(undefined);
    admin({});
    update(empty);
    pick("");
    select("Dashboard");
    create(false);
    write("");
    setDraft(null);
    setEvidence("");
    bell(false);
    say("");
    search("");
  }
  useEffect(() => {
    window.addEventListener("expired", expire);
    document.documentElement.dataset.size =
      localStorage.getItem("bio-text-size") || "normal";
    load(true);
    return () => window.removeEventListener("expired", expire);
  }, []);
  async function load(initial = false, wanted?: string) {
    if (wanted !== undefined) requested.current = wanted;
    const n = ++seq.current;
    try {
      const d = await request("projects");
      const next =
        d.tasks.find((t: Item) => t.id === requested.current) ||
        d.tasks.find((t: Item) => !t.archived) ||
        d.tasks[0];
      const [l, c, a] = await Promise.all([
        request("library"),
        next ? request("projects/" + next.id) : empty,
        d.user.role === "administrator" ? request("admin") : {},
      ]);
      if (n !== seq.current) return;
      if (initial) {
        show(d.user.preferences.assistant !== false && innerWidth >= 1100);
        toggle(innerWidth >= 800);
      }
      if (next?.id !== id) {
        setFlow(fresh);
        setEvidence("");
        setDraft(null);
        write("");
        setSection("Results");
      }
      requested.current = next?.id || "";
      pick(requested.current);
      setData(d);
      library(l);
      admin(a);
      update(c);
      fail("");
    } catch (e: any) {
      if (n === seq.current) {
        if (initial) fail(e.message);
        else tell(e);
      }
    }
  }
  const act: Action = async (path, body, msg) => {
    try {
      const result = await request(path, body);
      await load(false, path === "projects" ? result.id : undefined);
      if (msg) tell(msg);
      return result ?? true;
    } catch (e) {
      tell(e);
      return null;
    }
  };
  const pending = content.runs.some(
    (r: Item) =>
      ["queued", "running"].includes(r.state) ||
      ["queued", "running"].includes(r.assistant_state),
  );
  useEffect(() => {
    if (!pending || !id) return;
    let active = true;
    const timer = setInterval(async () => {
      try {
        const rows = await request("runs/" + id);
        if (!active) return;
        if (
          rows.some(
            (r: Item) =>
              r.state === "completed" &&
              !content.runs.some(
                (old: Item) => old.id === r.id && old.state === "completed",
              ),
          )
        )
          await load();
        else update((old) => ({ ...old, runs: rows }));
      } catch (e) {
        if (active) tell(e);
      }
    }, 2000);
    return () => {
      active = false;
      clearInterval(timer);
    };
  }, [id, pending, content.runs]);
  if (data === null) return <Login done={() => load(true)} />;
  if (!data || !lib)
    return (
      <main className="login">
        <div>
          <Brand />
          <p>{failed || "Opening workspace…"}</p>
          {failed && <button onClick={() => load(true)}>Retry</button>}
        </div>
      </main>
    );
  const { user, tasks, stats } = data,
    task = tasks.find((t: Item) => t.id === id) || {},
    owned = task.permission === "owner",
    canEdit =
      !!id &&
      user.role !== "reviewer" &&
      task.permission !== "commenter" &&
      !task.archived;
  const records = content.records as Item[],
    refs = latest(records, "reference"),
    outputs = latest(records, "output");
  function go(v: string) {
    if (
      [
        "Administration",
        "Running Jobs",
        "Results",
        "Research Reports",
        "Figures",
      ].includes(v)
    )
      load();
    select(v);
    search("");
    bell(false);
    if (innerWidth < 800) toggle(false);
    if (v === "AI Assistant") show(true);
    else if (innerWidth < 1100) show(false);
  }
  function switchTask(v: string) {
    if (v !== id) load(false, v);
  }
  function choose(a: string) {
    profile(a);
    write("");
  }
  const p: Panel = {
    flow,
    change,
    resetFlow: () => setFlow(fresh),
    refresh: () => load(),
    choose,
    lib,
    runs: content.runs,
    transfers: content.transfers,
    newProject: () => create(true),
    task,
    user,
    area,
    records,
    files: content.files,
    sections: lib.sections,
    canEdit,
    act,
    go,
    showError: tell,
    outputs,
    refs,
    evidence,
    setEvidence,
    section,
    setSection,
    draft,
    setDraft,
    openChat: (q) => {
      write(q);
      show(true);
    },
  };
  const active = tasks.filter((t: Item) => !t.archived);
  const list = (
    tab === "Dashboard"
      ? active.slice(0, 5)
      : tasks.filter(
          (t: Item) => (tab === "My Projects") === (t.permission === "owner"),
        )
  ).filter((t: Item) =>
    (t.title + " " + t.folder).toLowerCase().includes(filter.toLowerCase()),
  );
  const newButton = user.role !== "reviewer" && (
    <button className="primary" onClick={() => create(true)}>
      <Plus /> New Analysis
    </button>
  );
  const eventList = (
    <div className="box">
      <h3>
        <Activity /> Recent activity
      </h3>
      {data.events.slice(0, 8).map((e: Item) => (
        <div key={e.id} className="line row">
          <span className="dot" />
          <div className="grow">
            {e.action}
            <small>
              {e.name} · {tasks.find((t: Item) => t.id === e.task)?.title}
            </small>
          </div>
          <small>{date(e.created)}</small>
        </div>
      ))}
      {!data.events.length && <p>Changes to your projects will appear here.</p>}
    </div>
  );
  const taskList = (
    <>
      {tab === "Dashboard" && (
        <div className="startStudy">
          <div className="row between">
            <div>
              <small className="eyebrow">Analysis workspace</small>
              <h2>{id ? "Continue your study" : "Start with your data"}</h2>
            </div>
            <Database size={30} />
          </div>
          <p>
            {id
              ? task.title +
                " · " +
                content.files.length +
                " input files · " +
                content.runs.length +
                " plans and runs"
              : "Upload sequence files or tables, choose a study, and review the plan before it runs."}
          </p>
          <div className="row">
            {!id ? (
              newButton
            ) : (
              <button className="primary" onClick={() => go("Data & Samples")}>
                <CloudUpload /> Add data
              </button>
            )}
            <button onClick={() => go("Analysis Library")}>
              Browse analyses <ArrowRight />
            </button>
            {!!content.runs.length && (
              <button onClick={() => go("Running Jobs")}>View runs</button>
            )}
          </div>
        </div>
      )}
      {tab === "Dashboard" ? (
        <div className="metrics">
          {[
            [active.length, "Active projects", ClipboardList],
            [
              tasks.filter((t: Item) => t.permission !== "owner").length,
              "Shared projects",
              Users,
            ],
            [
              stats.reduce((n: number, s: Item) => n + s.outputs, 0),
              "Saved results",
              ChartNoAxesCombined,
            ],
          ].map(([n, label, Icon]: any) => (
            <div className="box" key={label}>
              <Icon />
              <div>
                <strong>{n}</strong>
                <small>{label}</small>
              </div>
            </div>
          ))}
        </div>
      ) : (
        <input
          placeholder="Search projects and folders"
          value={filter}
          onChange={(e) => search(e.target.value)}
        />
      )}
      <div className="box tasks">
        <div className="row between">
          <h3>{tab === "Dashboard" ? "Recent projects" : tab}</h3>
          {tab === "Dashboard" ? (
            <button className="link" onClick={() => go("My Projects")}>
              View all
            </button>
          ) : (
            tab === "My Projects" && newButton
          )}
        </div>
        {list.map((t: Item) => {
          const n = stats.find((x: Item) => x.task === t.id)?.outputs || 0;
          return (
            <button
              key={t.id}
              className={"line plain " + (id === t.id ? "chosen" : "")}
              onClick={() => {
                switchTask(t.id);
                if (tab === "Dashboard")
                  go(
                    t.permission === "owner"
                      ? "My Projects"
                      : "Shared Projects",
                  );
              }}
            >
              {t.archived ? <Archive /> : <Folder />}
              <div className="grow">
                <strong>{t.title}</strong>
                <small>
                  {t.folder || "Unfiled"} ·{" "}
                  {t.archived ? "Archived" : t.permission} · {date(t.updated)}
                </small>
              </div>
              <div className="progress">
                <small>
                  {n} saved result{n === 1 ? "" : "s"}
                </small>
              </div>
            </button>
          );
        })}
        {!list.length && (
          <div className="empty">
            <FolderPlus size={30} />
            <h3>
              {tab === "Shared Projects"
                ? "No shared projects"
                : "No projects here yet"}
            </h3>
            <p>
              {tab === "Shared Projects"
                ? "Projects shared with your account appear here."
                : "Start a private project to upload samples and choose an analysis."}
            </p>
          </div>
        )}
      </div>
      {tab === "Dashboard"
        ? eventList
        : owned &&
          tab === "My Projects" && (
            <TaskSettings task={task} act={act} members={content.members} />
          )}
    </>
  );
  return (
    <div
      className={
        "shell " +
        (tab === "AI Assistant" ? "fullchat " : "") +
        (navOpen ? "navopen " : "") +
        (assistant ? "chatopen" : "")
      }
    >
      <header>
        <button
          className="icon"
          aria-label="Toggle navigation"
          onClick={() => toggle(!navOpen)}
        >
          <PanelLeft />
        </button>
        <Brand />
        <select
          aria-label="Current project"
          value={id}
          onChange={(e) => switchTask(e.target.value)}
        >
          {!id && <option value="">Choose project</option>}
          {tasks.map((t: Item) => (
            <option key={t.id} value={t.id}>
              {t.title}
            </option>
          ))}
        </select>
        <div className="spacer" />
        <button className="plain storage" onClick={() => go("Settings")}>
          <HardDrive />
          <div>
            <small>
              {bytes(data.used)} / {bytes(user.quota)}
            </small>
            <progress value={data.used} max={user.quota || 1} />
          </div>
        </button>
        <button
          className="icon"
          onClick={() => bell(!events)}
          aria-label="Notifications"
        >
          <Bell />
        </button>
        <button
          className="avatar"
          aria-label="Account"
          onClick={() => go("Settings")}
        >
          {user.name[0].toUpperCase()}
        </button>
        <button
          className="icon"
          aria-label="Toggle assistant"
          onClick={() => {
            if (tab === "AI Assistant") go("Dashboard");
            show(!assistant);
          }}
        >
          <PanelRight />
        </button>
      </header>
      {events && <div className="events">{eventList}</div>}
      {navOpen && (
        <>
          <div className="shade" onClick={() => toggle(false)} />
          <nav>
            {newButton}
            {nav.map(([name, Icon], i) =>
              name === "Administration" &&
              user.role !== "administrator" ? null : (
                <div key={name}>
                  {[0, 3, 7, 12].includes(i) && (
                    <small className="navLabel">
                      {
                        (
                          {
                            0: "Workspace",
                            3: "Research",
                            7: "Research outputs",
                            12: "Account",
                          } as Item
                        )[i]
                      }
                    </small>
                  )}
                  <button
                    className={name === tab ? "selected" : ""}
                    onClick={() => go(name)}
                  >
                    <Icon />
                    {name}
                    {name === "Running Jobs" && pending && (
                      <span className="dot" />
                    )}
                  </button>
                </div>
              ),
            )}
            <button onClick={() => feedbackOpen(true)}>
              <MessagesSquare /> Feedback
            </button>
            <button
              className="exit"
              onClick={async () => {
                await request("auth/logout", {});
                expire();
              }}
            >
              <LogOut /> Sign out
            </button>
          </nav>
        </>
      )}
      <main className="center" key={tab + id}>
        <div className="inner" key={id + "-" + tab}>
          <div className="row between heading">
            <div>
              <small className="eyebrow">{task.title || "Workspace"}</small>
              <h1>{tab}</h1>
            </div>
            {id &&
              [
                "Results",
                "Figures",
                "Research Reports",
                "Reviewer Comments",
                "References",
              ].includes(tab) && <Package task={task} />}
          </div>
          {["Data & Samples", "Analysis Library", "Running Jobs"].includes(
            tab,
          ) && <Steps p={p} tab={tab} />}
          {task.archived && (
            <div className="warn">
              This project is archived. Restore it in My Projects to edit.
            </div>
          )}
          {!id && !common.includes(tab) ? (
            <div className="box empty">
              <h3>Select a project to continue</h3>
              {newButton}
            </div>
          ) : ["Dashboard", "My Projects", "Shared Projects"].includes(tab) ? (
            taskList
          ) : tab === "Settings" ? (
            <Settings user={user} act={act} lib={lib} used={data.used} />
          ) : tab === "Administration" ? (
            <Admin info={info} act={act} areas={lib.areas} />
          ) : tab === "Data & Samples" ? (
            <Upload {...p} imports={info.imports || []} />
          ) : tab === "Analysis Library" ? (
            <StudyLibrary {...p} />
          ) : tab === "Running Jobs" ? (
            <Jobs {...p} />
          ) : tab === "Results" ? (
            <Outputs {...p} />
          ) : tab === "Figures" ? (
            <Figures {...p} />
          ) : tab === "Research Reports" ? (
            <>
              {" "}
              <Reports {...p} /> <h2>Report editor</h2>
              <Manuscript {...p} />
            </>
          ) : tab === "References" ? (
            <References {...p} />
          ) : tab === "Reviewer Comments" ? (
            <Reviews {...p} />
          ) : null}
        </div>
      </main>
      {(assistant || tab === "AI Assistant") && (
        <Assistant
          key={id + area}
          {...p}
          lib={lib}
          tab={tab}
          choose={choose}
          write={write}
          prompt={prompt}
          hide={() => {
            if (tab === "AI Assistant") go("Dashboard");
            show(false);
          }}
        />
      )}
      {feedback && (
        <FeedbackForm close={() => feedbackOpen(false)} notify={tell} />
      )}
      {notice && (
        <button className="toast" role="alert" onClick={() => say("")}>
          {notice} <X />
        </button>
      )}
      {modal && (
        <div
          className="overlay"
          onKeyDown={(e) => {
            if (e.key === "Escape") create(false);
          }}
        >
          <form
            className="box stack"
            onSubmit={async (e) => {
              e.preventDefault();
              if (
                await act(
                  "projects",
                  values(e.currentTarget),
                  "Private project created",
                )
              ) {
                create(false);
                go("Data & Samples");
              }
            }}
          >
            <div className="row between">
              <h2>New analysis</h2>
              <button
                type="button"
                className="icon"
                aria-label="Cancel"
                onClick={() => create(false)}
              >
                <X />
              </button>
            </div>
            {canEdit && (
              <button
                type="button"
                onClick={() => {
                  create(false);
                  setFlow(fresh);
                  go("Data & Samples");
                }}
              >
                Use current project · {task.title}
              </button>
            )}
            <label>
              Project name
              <input
                name="title"
                maxLength={140}
                required
                autoFocus
                placeholder="Study title"
              />
            </label>
            <label>
              Folder (optional)
              <input name="folder" maxLength={64} />
            </label>
            <p>Only you can access this project until you share it.</p>
            <button className="primary">Create project</button>
          </form>
        </div>
      )}
    </div>
  );
}
