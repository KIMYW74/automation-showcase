-- 부산 자동화 쇼케이스 · Supabase 스키마
-- 사용할 Supabase 프로젝트의 SQL Editor에서 실행하세요.

-- 1) 제출/보고 테이블 (연락처 포함 - 비공개)
create table if not exists public.submissions (
  id          text primary key,
  created_at  timestamptz not null default now(),
  name        text not null,
  contact     text not null,
  title       text not null,
  description text not null default '',
  github_url  text not null default '',
  video_url   text not null default '',
  files       jsonb not null default '[]'::jsonb,
  consent     boolean not null default false,
  consent_at  timestamptz,
  via         text not null default '',
  kind        text not null default 'presentation',
  status      text not null default 'open'
);

-- 기존 테이블이 있을 때 컬럼 추가
alter table public.submissions add column if not exists kind   text not null default 'presentation';
alter table public.submissions add column if not exists status text not null default 'open';

-- 2) RLS: API 서버(서비스 키)만 접근. anon/authenticated 직접 접근 차단
alter table public.submissions enable row level security;
revoke all on public.submissions from anon, authenticated;

-- 3) 공개용 뷰: 개인정보(contact) 제외
create or replace view public.public_submissions as
select id, created_at, name, title, description, github_url, video_url, files, kind, status
from public.submissions;

grant select on public.public_submissions to anon, authenticated;

-- 4) 제출 파일 저장용 Storage 버킷 (비공개)
insert into storage.buckets (id, name, public)
values ('submissions', 'submissions', false)
on conflict (id) do nothing;

-- 확인
select count(*) as submissions from public.submissions;
