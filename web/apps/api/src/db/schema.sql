-- Bioinformatics web platform core metadata schema.
-- Project data, genomics inputs, outputs, logs, and generated manuscripts remain outside Git
-- under /mnt/storage/projects and are referenced here by server-generated paths.

CREATE TABLE users (
  id TEXT PRIMARY KEY,
  email TEXT UNIQUE,
  display_name TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  last_login_at TIMESTAMPTZ
);

CREATE TABLE organizations (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE memberships (
  id TEXT PRIMARY KEY,
  user_id TEXT NOT NULL REFERENCES users(id),
  organization_id TEXT NOT NULL REFERENCES organizations(id),
  role TEXT NOT NULL
);

CREATE TABLE projects (
  id TEXT PRIMARY KEY,
  organization_id TEXT REFERENCES organizations(id),
  owner_user_id TEXT NOT NULL REFERENCES users(id),
  slug TEXT NOT NULL,
  title TEXT NOT NULL,
  domain TEXT NOT NULL,
  storage_path TEXT NOT NULL,
  status TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE project_sections (
  id TEXT PRIMARY KEY,
  project_id TEXT NOT NULL REFERENCES projects(id),
  section_key TEXT NOT NULL,
  title TEXT NOT NULL,
  status TEXT NOT NULL,
  summary TEXT
);

CREATE TABLE threads (
  id TEXT PRIMARY KEY,
  project_id TEXT NOT NULL REFERENCES projects(id),
  section_key TEXT NOT NULL,
  title TEXT NOT NULL,
  created_by TEXT NOT NULL REFERENCES users(id),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE messages (
  id TEXT PRIMARY KEY,
  thread_id TEXT NOT NULL REFERENCES threads(id),
  role TEXT NOT NULL,
  content TEXT NOT NULL,
  model TEXT,
  context_pack_id TEXT,
  linked_artifact_ids JSONB NOT NULL DEFAULT '[]'::jsonb,
  linked_run_ids JSONB NOT NULL DEFAULT '[]'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE artifacts (
  id TEXT PRIMARY KEY,
  project_id TEXT NOT NULL REFERENCES projects(id),
  artifact_type TEXT NOT NULL,
  title TEXT NOT NULL,
  storage_path TEXT NOT NULL,
  mime_type TEXT,
  checksum TEXT,
  created_by TEXT REFERENCES users(id),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE input_files (
  id TEXT PRIMARY KEY,
  project_id TEXT NOT NULL REFERENCES projects(id),
  storage_path TEXT NOT NULL,
  original_filename TEXT NOT NULL,
  file_kind TEXT NOT NULL,
  checksum TEXT,
  size_bytes BIGINT NOT NULL,
  validation_status TEXT NOT NULL
);

CREATE TABLE pipeline_runs (
  id TEXT PRIMARY KEY,
  project_id TEXT NOT NULL REFERENCES projects(id),
  route TEXT NOT NULL,
  workspace TEXT NOT NULL,
  status TEXT NOT NULL,
  command_manifest_path TEXT,
  run_manifest_path TEXT,
  output_index_path TEXT,
  started_at TIMESTAMPTZ,
  finished_at TIMESTAMPTZ
);

CREATE TABLE figures (
  id TEXT PRIMARY KEY,
  project_id TEXT NOT NULL REFERENCES projects(id),
  figure_key TEXT NOT NULL,
  title TEXT NOT NULL,
  source_table_path TEXT NOT NULL,
  manifest_path TEXT NOT NULL,
  svg_path TEXT,
  pdf_path TEXT,
  png_path TEXT,
  caption_path TEXT
);

CREATE TABLE manuscript_sections (
  id TEXT PRIMARY KEY,
  project_id TEXT NOT NULL REFERENCES projects(id),
  section_key TEXT NOT NULL,
  title TEXT NOT NULL,
  markdown_path TEXT NOT NULL,
  status TEXT NOT NULL,
  last_generated_from TEXT
);

CREATE TABLE reference_records (
  id TEXT PRIMARY KEY,
  project_id TEXT NOT NULL REFERENCES projects(id),
  doi TEXT,
  pmid TEXT,
  title TEXT NOT NULL,
  citation_key TEXT,
  bibtex TEXT,
  notes TEXT
);

CREATE TABLE claim_audits (
  id TEXT PRIMARY KEY,
  project_id TEXT NOT NULL REFERENCES projects(id),
  manuscript_section_id TEXT REFERENCES manuscript_sections(id),
  claim_text TEXT NOT NULL,
  evidence_artifact_id TEXT REFERENCES artifacts(id),
  evidence_status TEXT NOT NULL,
  limitation TEXT
);

CREATE TABLE audit_events (
  id TEXT PRIMARY KEY,
  project_id TEXT NOT NULL REFERENCES projects(id),
  user_id TEXT REFERENCES users(id),
  event_type TEXT NOT NULL,
  payload_json JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
