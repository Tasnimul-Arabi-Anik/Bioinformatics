import { ConnectionSettings } from "./chat";
import { useState } from "react";
import { Dna, ArrowRight, LockKeyhole, KeyRound } from "lucide-react";
import { Item, Action, request, values, bytes } from "@/lib/workspace";

export function Brand() {
  return (
    <div className="brand">
      <span>
        <Dna size={24} />
      </span>
      BioResearch
    </div>
  );
}

export function Login({ done }: { done: () => void }) {
  const [join, toggle] = useState(false),
    [error, fail] = useState(""),
    [busy, set] = useState(false);
  return (
    <main className="login">
      <div className="signin">
        <div className="art">
          <Brand />
          <svg viewBox="0 0 400 485" aria-hidden="true">
            {Array.from({ length: 44 }, (_, i) => {
              let y = i * 10 + 18,
                x = 192 + 118 * Math.sin(i / 5.4),
                a = 390 - x;
              return (
                <g key={i}>
                  <line
                    x1={x}
                    y1={y}
                    x2={a}
                    y2={y + 22}
                    stroke="#9eebd5"
                    opacity=".4"
                  />
                  <circle
                    cx={x}
                    cy={y}
                    r={4 + Math.cos(i / 5.4) * 2}
                    fill="#9df2cc"
                  />
                  <circle
                    cx={a}
                    cy={y + 22}
                    r={4 - Math.cos(i / 5.4) * 2}
                    fill="#edfff6"
                  />
                </g>
              );
            })}
          </svg>
          <small>
            <LockKeyhole size={15} /> Private research workspace
          </small>
        </div>
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            set(true);
            fail("");
            try {
              await request(
                join ? "auth/register" : "auth/login",
                values(e.currentTarget),
              );
              done();
            } catch (e: any) {
              fail(e.message);
            } finally {
              set(false);
            }
          }}
        >
          <div className="mobile">
            <Brand />
          </div>
          <p className="eyebrow">Research workspace</p>
          <h1>{join ? "Accept invitation" : "Welcome back"}</h1>
          <p>
            {join
              ? "Use the invitation provided by your administrator."
              : "Sign in to manage samples, analyses and results."}
          </p>
          {join && (
            <>
              <label>
                Invitation code
                <input name="invitation" required autoComplete="off" />
              </label>
              <label>
                Display name
                <input required name="name" />
              </label>
            </>
          )}
          <label>
            Email address
            <input
              type="email"
              name="email"
              required
              autoComplete="username"
              placeholder="name@institution.org"
            />
          </label>
          <label>
            Password
            <input
              type="password"
              name="password"
              required
              minLength={12}
              maxLength={256}
              placeholder="At least 12 characters"
              autoComplete={join ? "new-password" : "current-password"}
            />
          </label>
          {error && <p role="alert">{error}</p>}
          <button className="primary" disabled={busy}>
            {join ? "Create account" : "Sign in"}
            <ArrowRight />
          </button>
          <button
            type="button"
            className="link"
            onClick={() => {
              fail("");
              toggle(!join);
            }}
          >
            {join ? "Back to sign in" : "I have an invitation code"}
          </button>
        </form>
      </div>
    </main>
  );
}

export function Feedback({ act, areas }: { act: Action; areas: string[] }) {
  return (
    <form
      className="box stack"
      onSubmit={async (e) => {
        e.preventDefault();
        const f = e.currentTarget;
        if (
          await act("chat/feedback/submit", values(f), "Submitted for review")
        )
          f.reset();
      }}
    >
      <h3>Suggest guidance</h3>
      <p>
        Only this note is shared with administrators. Leave out private study
        details.
      </p>
      <div className="row">
        <select name="category">
          {[
            "Writing",
            "Statistics",
            "Figures",
            "References",
            "Review",
            "Corrections",
          ].map((x) => (
            <option key={x}>{x}</option>
          ))}
        </select>
        <select name="area">
          {["All", ...areas].map((x) => (
            <option key={x}>{x}</option>
          ))}
        </select>
      </div>
      <textarea
        required
        maxLength={2000}
        name="text"
        placeholder="Describe a correction or preference…"
      />
      <button>Submit for approval</button>
    </form>
  );
}

export function Settings({
  user,
  act,
  lib,
  used,
}: {
  user: Item;
  act: Action;
  lib: Item;
  used: number;
}) {
  return (
    <>
      <form
        className="box stack"
        onSubmit={(e) => {
          e.preventDefault();
          const f = values(e.currentTarget);
          act(
            "auth/preferences",
            { name: f.name, assistant: !!f.assistant, context: !!f.context },
            "Preferences saved",
          );
        }}
      >
        <h3>
          {user.email} · {user.role}
        </h3>
        <label>
          Text size on this device
          <select
            defaultValue={document.documentElement.dataset.size || "normal"}
            onChange={(e) => {
              document.documentElement.dataset.size = e.target.value;
              localStorage.setItem("bio-text-size", e.target.value);
            }}
          >
            <option value="normal">Standard · 17 px</option>
            <option value="large">Large · 18 px</option>
            <option value="larger">Extra large · 20 px</option>
          </select>
        </label>
        <label>
          Display name
          <input name="name" required defaultValue={user.name} />
        </label>
        <label>
          <input
            name="assistant"
            type="checkbox"
            defaultChecked={user.preferences.assistant !== false}
          />{" "}
          Ask for a plan review by default when running an analysis
        </label>
        <label>
          <input
            name="context"
            type="checkbox"
            defaultChecked={user.preferences.context !== false}
          />{" "}
          Include recent project chat and the open report section in local Qwen
          requests
        </label>
        <p>
          Task members can see local Qwen conversations. Private chat and Codex
          replies are restricted to you. Continuing a Codex task can send
          earlier session history to OpenAI with your approval.
        </p>
        <p>
          Uploads use {bytes(used)} of {bytes(user.quota)}. Archived projects
          still count.
        </p>
        <button>Save preferences</button>
      </form>
      <details className="box">
        <summary>
          <KeyRound /> Change password
        </summary>
        <form
          className="stack"
          onSubmit={async (e) => {
            e.preventDefault();
            if (await act("auth/password", values(e.currentTarget)))
              location.reload();
          }}
        >
          <label>
            Current password
            <input type="password" required name="current_password" />
          </label>
          <label>
            New password
            <input type="password" required minLength={12} name="password" />
          </label>
          <button>Change and sign out everywhere</button>
        </form>
      </details>
      <Feedback act={act} areas={lib.areas} />
      <div className="box">
        <h3>Published guidance</h3>
        {lib.guidance.length === 0 && <p>No approved notes yet.</p>}
        {lib.guidance.map((g: Item) => (
          <p key={g.id}>
            {g.area} · {g.body.category} v{g.version} — {g.body.text}
          </p>
        ))}
      </div>
    </>
  );
}

export function Admin({
  info,
  act,
  areas,
}: {
  info: Item;
  act: Action;
  areas: string[];
}) {
  const [code, set] = useState(""),
    [filter, select] = useState("pending");
  if (!info.users) return <p>Checking services…</p>;
  return (
    <>
      <div className="row">
        {Object.entries(info.health).map(([k, v]) => (
          <span key={k} className={v ? "tag" : "warn"}>
            {k} {v ? "online" : "unavailable"}
          </span>
        ))}
      </div>
      <form
        className="box stack"
        onSubmit={async (e) => {
          e.preventDefault();
          const r = await act("auth/invite", values(e.currentTarget));
          if (r) set(r.invitation);
        }}
      >
        <h3>Invite a collaborator</h3>
        <div className="row">
          <input
            placeholder="Email"
            aria-label="Invitation email"
            type="email"
            required
            name="email"
          />
          <select name="role">
            <option>researcher</option>
            <option>reviewer</option>
            <option>administrator</option>
          </select>
          <button className="primary">Create invitation</button>
        </div>
        {code && (
          <label>
            Single-use code · expires in seven days
            <input readOnly value={code} onFocus={(e) => e.target.select()} />
          </label>
        )}
      </form>
      <details className="box">
        <summary>Accounts and upload quotas ({info.users.length})</summary>
        {info.users.map((u: Item) => (
          <form
            className="line"
            key={u.id}
            onSubmit={(e) => {
              e.preventDefault();
              const f = values(e.currentTarget);
              act(
                "admin/users/" + u.id,
                { quota: Math.round(+f.quota * 1e9), suspended: !!f.suspended },
                "Account updated",
              );
            }}
          >
            <b>
              {u.name} · {u.role}
            </b>
            <p>
              {u.email} · {bytes(u.used)} uploaded
            </p>
            <div className="row">
              <label>
                Quota (GB)
                <input
                  type="number"
                  name="quota"
                  min="0"
                  step=".01"
                  defaultValue={u.quota / 1e9}
                />
              </label>
              <label>
                <input
                  type="checkbox"
                  name="suspended"
                  defaultChecked={u.suspended}
                />{" "}
                Suspended
              </label>
              <button>Update</button>
            </div>
          </form>
        ))}
      </details>
      <ConnectionSettings act={act} info={info} areas={areas} />
      <Feedback act={act} areas={areas} />
      <div className="box stack">
        <div className="row between">
          <h3>Cards and guidance</h3>
          <select value={filter} onChange={(e) => select(e.target.value)}>
            {["pending", "published", "retired"].map((x) => (
              <option key={x}>{x}</option>
            ))}
          </select>
        </div>
        {info.library
          .filter((x: Item) => x.status === filter)
          .map((x: Item) => {
            const b = x.body,
              url = "admin/library/" + x.id;
            return (
              <details key={x.id}>
                <summary>
                  {b.title || b.category} · {x.area} · v{x.version}
                </summary>
                <p>{b.question || b.text}</p>
                {b.engine && (
                  <small>
                    Fixed calculation · {b.engine} · {b.source}
                  </small>
                )}
                {b.guidance_note && <p>{b.guidance_note}</p>}
                {b.citation && (
                  <p>
                    {b.citation} · {b.doi}
                  </p>
                )}
                <div className="row">
                  {x.status !== "published" && (
                    <button
                      onClick={() =>
                        act(url, { action: "publish" }, "Published")
                      }
                    >
                      Publish
                    </button>
                  )}
                  {x.status !== "retired" && (
                    <button
                      onClick={() => act(url, { action: "retire" }, "Retired")}
                    >
                      Retire
                    </button>
                  )}
                </div>
                <form
                  className="stack line"
                  onSubmit={(e) => {
                    e.preventDefault();
                    const f = values(e.currentTarget);
                    act(
                      url,
                      { ...f, checked: !!f.checked, action: "revise" },
                      "Revision pending review",
                    );
                  }}
                >
                  {b.title && (
                    <>
                      <input name="title" defaultValue={b.title} />
                      <textarea
                        name="limitations"
                        defaultValue={b.limitations}
                      />
                      <label>
                        Publication registry
                        <select name="doi" defaultValue={b.doi}>
                          <option value="">Keep citation</option>
                          {info.publications.map((p: Item) => (
                            <option key={p.doi} value={p.doi}>
                              {p.manifest ? "✓ " : ""}
                              {p.title}
                            </option>
                          ))}
                        </select>
                      </label>
                      <label>
                        <input type="checkbox" name="checked" /> I verified the
                        new citation
                      </label>
                    </>
                  )}
                  <textarea name="text" defaultValue={b.question || b.text} />
                  <button>Save revision for review</button>
                </form>
              </details>
            );
          })}
        {!info.library.some((x: Item) => x.status === filter) && (
          <p>No {filter} items.</p>
        )}
      </div>
      <details className="box">
        <summary>Publication registry ({info.publications.length})</summary>
        {info.publications.map((p: Item) => (
          <p key={p.doi}>
            {p.title} · {p.doi} {p.manifest && " · Manifest matched"}
          </p>
        ))}
      </details>
      <details className="box">
        <summary>Inventory · read only</summary>
        <p>Database directories</p>
        {info.inventory.databases.join(", ")}
        <p>Registered environments · packages · Python</p>
        {info.inventory.tools.map((r: string[], i: number) => (
          <div key={i}>{r.join(" · ")}</div>
        ))}
      </details>
      <details className="box">
        <summary>Activity and access log</summary>
        {info.events.map((a: Item, i: number) => (
          <p key={i}>
            {a.name} · {a.action} · {new Date(a.created).toLocaleString()}
          </p>
        ))}
      </details>
    </>
  );
}
