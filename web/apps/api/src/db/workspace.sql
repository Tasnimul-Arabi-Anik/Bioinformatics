CREATE TABLE IF NOT EXISTS accounts (
 id text PRIMARY KEY, email text UNIQUE NOT NULL, name text NOT NULL,
 role text NOT NULL CHECK(role IN ('administrator','researcher','reviewer')),
 password text NOT NULL, suspended boolean NOT NULL DEFAULT false,
 quota bigint NOT NULL, preferences jsonb NOT NULL DEFAULT '{}',
 created timestamptz DEFAULT now()
);
CREATE TABLE IF NOT EXISTS invitations (
 digest text PRIMARY KEY, email text, role text NOT NULL, expires timestamptz NOT NULL,
 issuer text REFERENCES accounts, redeemed timestamptz
);
CREATE TABLE IF NOT EXISTS sessions (
 digest text PRIMARY KEY, person text REFERENCES accounts NOT NULL, expires timestamptz NOT NULL
);
CREATE TABLE IF NOT EXISTS tasks (
 id text PRIMARY KEY, owner text REFERENCES accounts NOT NULL, title text NOT NULL,
 archived boolean DEFAULT false, folder text DEFAULT '', updated timestamptz DEFAULT now()
);
CREATE TABLE IF NOT EXISTS collaborators (
 task text REFERENCES tasks, person text REFERENCES accounts,
 permission text CHECK(permission IN ('editor','commenter')), PRIMARY KEY(task,person)
);
CREATE TABLE IF NOT EXISTS activity (
 id bigserial PRIMARY KEY, actor text REFERENCES accounts, task text REFERENCES tasks,
 action text NOT NULL, created timestamptz DEFAULT now()
);
CREATE TABLE IF NOT EXISTS files (
 id text PRIMARY KEY, task text REFERENCES tasks, name text NOT NULL,
 version integer NOT NULL, bytes bigint NOT NULL, sha text NOT NULL, origin text NOT NULL,
 created timestamptz DEFAULT now(), UNIQUE(task,name,version), UNIQUE(task,sha)
);
CREATE TABLE IF NOT EXISTS library (
 id bigserial PRIMARY KEY, kind text NOT NULL, area text NOT NULL,
 key text NOT NULL, version integer NOT NULL, body jsonb NOT NULL,
 status text CHECK(status IN ('pending','published','retired')),
 author text REFERENCES accounts, created timestamptz DEFAULT now(),
 UNIQUE(kind,area,key,version)
);
-- Immutable revisions. Output IDs remain stable across later analyses.
CREATE TABLE IF NOT EXISTS records (
 id bigserial PRIMARY KEY, task text REFERENCES tasks NOT NULL,
 kind text CHECK(kind IN ('output','figure','section','reference','review','comment')),
 key text NOT NULL, version integer NOT NULL, author text REFERENCES accounts NOT NULL,
 body jsonb NOT NULL, created timestamptz DEFAULT now(), UNIQUE(task,kind,key,version)
);
CREATE INDEX IF NOT EXISTS records_by_task ON records(task,kind,id);
CREATE TABLE IF NOT EXISTS conversations (
 id bigserial PRIMARY KEY, task text REFERENCES tasks NOT NULL,
 author text REFERENCES accounts NOT NULL, area text NOT NULL, section text,
 evidence bigint REFERENCES records, question text NOT NULL, answer text,
 state text DEFAULT 'queued', created timestamptz DEFAULT now()
);
CREATE INDEX IF NOT EXISTS conversations_by_task ON conversations(task,area,id);

-- A null task denotes an author's private area-specific conversation.
ALTER TABLE conversations ALTER COLUMN task DROP NOT NULL;
ALTER TABLE conversations ADD COLUMN IF NOT EXISTS model text NOT NULL DEFAULT 'qwen3.6:27b-mtp-q4_K_M';
ALTER TABLE conversations ADD COLUMN IF NOT EXISTS session_guidance bigint REFERENCES library;
CREATE INDEX IF NOT EXISTS personal_messages ON conversations(author,area,id) WHERE task IS NULL;
CREATE TABLE IF NOT EXISTS session_links (
 area text PRIMARY KEY, thread uuid NOT NULL, guidance_key text UNIQUE NOT NULL
);
CREATE TABLE IF NOT EXISTS feedback (
 id bigserial PRIMARY KEY, person text NOT NULL REFERENCES accounts,
 message bigint REFERENCES conversations, area text, rating text NOT NULL,
 note text NOT NULL, created timestamptz DEFAULT now(), resolved boolean DEFAULT false,
 UNIQUE(person,message)
);

-- Existing files, reports and links keep their identifiers.
ALTER TABLE files ADD COLUMN IF NOT EXISTS sample text NOT NULL DEFAULT '';
ALTER TABLE files ADD COLUMN IF NOT EXISTS cohort text NOT NULL DEFAULT '';
ALTER TABLE files ADD COLUMN IF NOT EXISTS inspection jsonb NOT NULL DEFAULT '{}';
CREATE TABLE IF NOT EXISTS transfers (
 id text PRIMARY KEY, task text NOT NULL REFERENCES tasks, author text NOT NULL REFERENCES accounts,
 name text NOT NULL, size bigint NOT NULL, received bigint NOT NULL DEFAULT 0,
 chunks jsonb NOT NULL DEFAULT '[]', updated timestamptz NOT NULL DEFAULT now(),
 UNIQUE(task,author,name,size)
);
CREATE TABLE IF NOT EXISTS study_runs (
 id bigserial PRIMARY KEY, task text NOT NULL REFERENCES tasks,
 author text NOT NULL REFERENCES accounts, card bigint NOT NULL REFERENCES library,
 plan jsonb NOT NULL, parent bigint REFERENCES study_runs, review bigint REFERENCES records,
 state text NOT NULL DEFAULT 'proposed' CHECK(state IN
 ('proposed','queued','running','completed','failed','cancelled')),
 approved_by text REFERENCES accounts, approved timestamptz,
 stage integer NOT NULL DEFAULT 0, message text NOT NULL DEFAULT '',
 created timestamptz DEFAULT now(), started timestamptz, finished timestamptz,
 artifacts jsonb NOT NULL DEFAULT '{}', report jsonb NOT NULL DEFAULT '{}',
 assistant bigint REFERENCES conversations
);
CREATE INDEX IF NOT EXISTS studies_by_project ON study_runs(task,id DESC);
ALTER TABLE conversations ADD COLUMN IF NOT EXISTS approved_prompt jsonb;
ALTER TABLE conversations ADD COLUMN IF NOT EXISTS study bigint REFERENCES study_runs;

-- Workspace selections are personal even when the task is shared.
CREATE TABLE IF NOT EXISTS task_views (
 task text REFERENCES tasks, person text REFERENCES accounts,
 body jsonb NOT NULL, PRIMARY KEY(task,person)
);
ALTER TABLE conversations ADD COLUMN IF NOT EXISTS original_thread uuid;
ALTER TABLE conversations ADD COLUMN IF NOT EXISTS plan_id bigint REFERENCES study_runs;
ALTER TABLE conversations ADD COLUMN IF NOT EXISTS brief text NOT NULL DEFAULT '';
