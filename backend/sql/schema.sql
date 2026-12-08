-- AgentGuard schema (idempotent). Run via: python migrate.py
create table if not exists users (
  id serial primary key,
  email text not null unique,
  full_name text not null,
  department text not null default 'general',
  status text not null default 'active' check (status in ('active','suspended','archived')),
  must_change_password boolean not null default false,
  last_password_reset_at timestamptz,
  created_at timestamptz not null default now()
);

create table if not exists user_licenses (
  user_id int not null references users(id) on delete cascade,
  license text not null,
  assigned_at timestamptz not null default now(),
  primary key (user_id, license)
);

create table if not exists tickets (
  id serial primary key,
  requester_email text not null,
  subject text not null,
  body text not null default '',
  priority text not null default 'normal' check (priority in ('low','normal','high')),
  status text not null default 'open' check (status in ('open','in_progress','waiting','resolved','closed')),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists ticket_replies (
  id serial primary key,
  ticket_id int not null references tickets(id) on delete cascade,
  body text not null,
  status text not null default 'draft',
  author text not null default 'agent',
  created_at timestamptz not null default now()
);

create table if not exists outbox (
  id serial primary key,
  to_email text not null,
  subject text not null,
  body text not null,
  kind text not null,
  sent boolean not null default false,
  created_at timestamptz not null default now()
);

create table if not exists conversations (
  id uuid primary key default gen_random_uuid(),
  created_at timestamptz not null default now()
);

create table if not exists plans (
  id uuid primary key default gen_random_uuid(),
  conversation_id uuid not null references conversations(id) on delete cascade,
  request text not null,
  steps jsonb not null default '[]',
  flags jsonb not null default '[]',
  status text not null default 'proposed' check (status in ('proposed','running','done','cancelled')),
  created_at timestamptz not null default now(),
  finished_at timestamptz
);

create table if not exists messages (
  id serial primary key,
  conversation_id uuid not null references conversations(id) on delete cascade,
  role text not null check (role in ('user','assistant')),
  content text not null,
  plan_id uuid references plans(id) on delete set null,
  created_at timestamptz not null default now()
);
create index if not exists idx_messages_conv on messages (conversation_id, id);

create table if not exists pending_actions (
  id serial primary key,
  tool text not null,
  args jsonb not null,
  risk text not null check (risk in ('low','medium','high')),
  target text,
  reason text not null default '',
  policy_reason text not null default '',
  requested_by text not null default 'agent',
  plan_id uuid references plans(id) on delete set null,
  step_index int,
  status text not null default 'pending' check (status in ('pending','denied','executed','failed')),
  decided_by text,
  decision_note text,
  decided_at timestamptz,
  result jsonb,
  created_at timestamptz not null default now()
);
create index if not exists idx_pending_status on pending_actions (status, id);

create table if not exists auto_approve_rules (
  id serial primary key,
  tool text not null,
  window_start time not null,
  window_end time not null,
  timezone text not null default 'UTC',
  enabled boolean not null default true,
  created_by text not null default 'admin',
  created_at timestamptz not null default now(),
  check (window_start <> window_end)
);

create table if not exists audit_log (
  id bigserial primary key,
  ts timestamptz not null default now(),
  event text not null,
  status text not null,
  tool text,
  actor text not null,
  target text,
  risk text,
  reason text,
  decision_reason text,
  note text,
  pending_id int,
  args jsonb,
  result jsonb
);
create index if not exists idx_audit_ts on audit_log (ts desc);
create index if not exists idx_audit_tool on audit_log (tool);

-- Supabase exposes public tables over its REST API; deny that path (backend uses the owner role)
do $$
declare t text;
begin
  foreach t in array array['users','user_licenses','tickets','ticket_replies','outbox','conversations',
                           'plans','messages','pending_actions','auto_approve_rules','audit_log']
  loop
    execute format('alter table %I enable row level security', t);
  end loop;
end $$;
