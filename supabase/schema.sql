-- KathaAI story storage. Run once in Supabase: SQL Editor -> New query -> paste -> Run.
-- The FastAPI backend talks to this table with the service-role (secret) key,
-- which bypasses Row Level Security. RLS is enabled with no policies, so the
-- public anon key cannot read or write children's stories.

create table if not exists public.stories (
  id            uuid primary key,
  title         text not null,
  language      text not null check (language in ('hi', 'kn')),
  age_group     text not null check (age_group in ('3-5', '6-8', '9-10')),
  theme         text not null,
  character     text not null,
  interests     text not null default '',
  reader_name   text not null default '',
  scene_index   integer not null default 1,
  is_complete   boolean not null default false,
  -- [{scene_index, text, choices:[{id,text}], chosen_choice_id, chosen_text}]
  scenes        jsonb not null default '[]'::jsonb,
  -- {questions:[{question, options[], answer_index}]}
  quiz          jsonb,
  quiz_answers  jsonb,
  quiz_score    integer,
  created_at    timestamptz not null default now(),
  updated_at    timestamptz not null default now()
);

create index if not exists stories_updated_at_idx on public.stories (updated_at desc);
create index if not exists stories_reader_idx on public.stories (lower(reader_name));

alter table public.stories enable row level security;
