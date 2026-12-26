-- Boxing results. Everything lives in schema "boxing", which the Supabase API does not expose.
CREATE SCHEMA boxing;

CREATE TABLE boxing.competitions (
  competition_id   integer PRIMARY KEY,
  code             text NOT NULL UNIQUE,
  name             text NOT NULL,
  scope            text NOT NULL CHECK (scope IN ('national','international')),
  age_level        text NOT NULL,
  gender           text NOT NULL,
  month            text NOT NULL,                 -- YYYY-MM
  date_from        date,
  date_to          date,
  coverage         text NOT NULL CHECK (coverage IN ('complete','partial','medals only')),
  bouts_loaded     integer NOT NULL,
  india_bouts      integer NOT NULL,
  source_url       text
);

CREATE TABLE boxing.athletes (
  athlete_id       integer PRIMARY KEY,
  display_name     text NOT NULL,
  name_key         text NOT NULL,
  gender           char(1) CHECK (gender IN ('M','F')),
  nation           text,
  is_indian        boolean NOT NULL,
  date_of_birth    date,                          -- never readable by the website
  dob_source       text,
  home_team        text,
  teams            text,
  n_events         integer NOT NULL,
  is_provisional   boolean NOT NULL,
  identity_basis   text NOT NULL,                 -- how sure we are that the records are one person
  identity_status  text,                          -- 'unsure': kept separate until someone confirms
  may_be_same_as   text,                          -- comma-separated ids of the boxers they might be
  born_from        smallint,                      -- never readable by the website
  born_to          smallint,
  first_seen       date,
  last_seen        date
);

CREATE TABLE boxing.athlete_aliases (
  athlete_id       integer NOT NULL REFERENCES boxing.athletes,
  alias            text NOT NULL,
  team             text,
  competition_id   integer NOT NULL REFERENCES boxing.competitions
);
CREATE INDEX ON boxing.athlete_aliases (athlete_id);
CREATE INDEX ON boxing.athlete_aliases (competition_id);

-- Names that look alike and were deliberately not joined.
CREATE TABLE boxing.athletes_kept_apart (
  athlete_id       integer NOT NULL REFERENCES boxing.athletes,
  other_athlete_id integer NOT NULL REFERENCES boxing.athletes,
  name             text,
  other_name       text,
  is_indian        boolean,
  name_confidence  numeric,
  reason           text,
  record           text,
  other_record     text
);
CREATE INDEX ON boxing.athletes_kept_apart (athlete_id);
CREATE INDEX ON boxing.athletes_kept_apart (other_athlete_id);

CREATE TABLE boxing.bouts (
  bout_id          integer PRIMARY KEY,
  competition_id   integer NOT NULL REFERENCES boxing.competitions,
  gender           char(1) NOT NULL CHECK (gender IN ('M','F')),
  age_group        text NOT NULL,
  weight_class     text NOT NULL,
  weight_kg        numeric,
  is_plus          boolean NOT NULL,
  weight_label     text,
  bout_no          text,
  bout_date        date,
  round            text CHECK (round IN ('R64','R32','R16','QF','SF','F')),
  round_source     text,
  red_athlete_id   integer REFERENCES boxing.athletes,
  red_name         text,
  red_team         text,
  blue_athlete_id  integer REFERENCES boxing.athletes,
  blue_name        text,
  blue_team        text,
  winner           char(1) CHECK (winner IN ('R','B')),
  method           text,                          -- WP points, RSC, RSC-I, KO, WO walkover, DSQ, ABD, NC
  score_red        smallint,                      -- judges' votes
  score_blue       smallint,
  stop_round       smallint,
  stop_time        text,
  j1_red smallint, j2_red smallint, j3_red smallint, j4_red smallint, j5_red smallint,
  j1_blue smallint, j2_blue smallint, j3_blue smallint, j4_blue smallint, j5_blue smallint,
  involves_india   boolean NOT NULL,
  verification     text NOT NULL,
  qa_flag          text,
  decided_by       text,
  coverage         text NOT NULL CHECK (coverage IN ('complete','partial'))
);
CREATE INDEX ON boxing.bouts (competition_id);
CREATE INDEX ON boxing.bouts (red_athlete_id);
CREATE INDEX ON boxing.bouts (blue_athlete_id);

CREATE TABLE boxing.placings (
  competition_id   integer NOT NULL REFERENCES boxing.competitions,
  athlete_id       integer REFERENCES boxing.athletes,
  name             text,
  team             text,
  gender           char(1),
  age_group        text,
  weight_class     text,
  place            smallint NOT NULL,             -- 1, 2, 3, 5, 9, 17, 33
  source           text NOT NULL,
  coverage         text NOT NULL
);
CREATE INDEX ON boxing.placings (athlete_id);
CREATE INDEX ON boxing.placings (competition_id);

CREATE TABLE boxing.data_quality_issues (
  issue_id         integer PRIMARY KEY,
  severity         text NOT NULL,
  competition_id   integer REFERENCES boxing.competitions,
  message          text NOT NULL
);
CREATE INDEX ON boxing.data_quality_issues (competition_id);

-- One row per boxer per bout, from both corners.
-- "counted" is the rule for every total on the site: a contested bout with a winner,
-- at an event whose results are complete. Walkovers are never counted as wins.
CREATE VIEW boxing.v_corners WITH (security_invoker = true) AS
SELECT b.bout_id, b.competition_id, c.name AS competition, c.scope, c.month, b.coverage,
       b.bout_date, b.round, b.gender, b.age_group, b.weight_class, b.weight_kg, b.is_plus,
       s.side, s.athlete_id, s.name, s.team, s.opponent_id, s.opponent, s.opponent_team,
       CASE WHEN b.winner IS NULL THEN NULL WHEN b.winner = s.side THEN 'W' ELSE 'L' END AS result,
       b.method, s.votes_for, s.votes_against, b.stop_round,
       (b.coverage = 'complete' AND b.winner IS NOT NULL AND b.method IS DISTINCT FROM 'WO') AS counted
FROM boxing.bouts b
JOIN boxing.competitions c USING (competition_id)
CROSS JOIN LATERAL (VALUES
  ('R', b.red_athlete_id, b.red_name, b.red_team, b.blue_athlete_id, b.blue_name, b.blue_team, b.score_red, b.score_blue),
  ('B', b.blue_athlete_id, b.blue_name, b.blue_team, b.red_athlete_id, b.red_name, b.red_team, b.score_blue, b.score_red)
) AS s(side, athlete_id, name, team, opponent_id, opponent, opponent_team, votes_for, votes_against);

-- Per-boxer totals, rebuilt by every load.
CREATE MATERIALIZED VIEW boxing.athlete_summary AS
WITH fights AS (
  SELECT athlete_id,
         count(*) FILTER (WHERE counted) AS bouts,
         count(*) FILTER (WHERE counted AND result = 'W') AS wins,
         count(*) FILTER (WHERE counted AND scope = 'international') AS intl_bouts,
         count(*) FILTER (WHERE counted AND scope = 'international' AND result = 'W') AS intl_wins,
         count(*) FILTER (WHERE counted AND result = 'W' AND method IN ('RSC','RSC-I','KO','ABD')) AS stoppage_wins,
         count(*) FILTER (WHERE coverage = 'partial') AS partial_bouts
  FROM boxing.v_corners WHERE athlete_id IS NOT NULL GROUP BY athlete_id
), medals AS (
  SELECT p.athlete_id,
         count(*) FILTER (WHERE c.scope = 'international' AND place = 1) AS intl_gold,
         count(*) FILTER (WHERE c.scope = 'international' AND place = 2) AS intl_silver,
         count(*) FILTER (WHERE c.scope = 'international' AND place = 3) AS intl_bronze,
         count(*) FILTER (WHERE c.scope = 'national' AND place = 1) AS nat_gold,
         count(*) FILTER (WHERE c.scope = 'national' AND place = 2) AS nat_silver,
         count(*) FILTER (WHERE c.scope = 'national' AND place = 3) AS nat_bronze
  FROM boxing.placings p JOIN boxing.competitions c USING (competition_id)
  WHERE p.coverage <> 'partial' AND p.athlete_id IS NOT NULL GROUP BY p.athlete_id
), latest AS (
  SELECT DISTINCT ON (athlete_id) athlete_id, weight_class, age_group
  FROM (
    SELECT athlete_id, weight_class, age_group, month, bout_date FROM boxing.v_corners
    UNION ALL
    SELECT p.athlete_id, p.weight_class, p.age_group, c.month, c.date_to
    FROM boxing.placings p JOIN boxing.competitions c USING (competition_id)
  ) x WHERE athlete_id IS NOT NULL
  ORDER BY athlete_id, month DESC, bout_date DESC NULLS LAST, weight_class
)
SELECT a.athlete_id, l.weight_class, l.age_group,
       coalesce(f.bouts,0)::int AS bouts, coalesce(f.wins,0)::int AS wins,
       coalesce(f.intl_bouts,0)::int AS intl_bouts, coalesce(f.intl_wins,0)::int AS intl_wins,
       coalesce(f.stoppage_wins,0)::int AS stoppage_wins, coalesce(f.partial_bouts,0)::int AS partial_bouts,
       coalesce(m.intl_gold,0)::int AS intl_gold, coalesce(m.intl_silver,0)::int AS intl_silver, coalesce(m.intl_bronze,0)::int AS intl_bronze,
       coalesce(m.nat_gold,0)::int AS nat_gold, coalesce(m.nat_silver,0)::int AS nat_silver, coalesce(m.nat_bronze,0)::int AS nat_bronze
FROM boxing.athletes a
LEFT JOIN fights f USING (athlete_id)
LEFT JOIN medals m USING (athlete_id)
LEFT JOIN latest l USING (athlete_id);
CREATE UNIQUE INDEX ON boxing.athlete_summary (athlete_id);
