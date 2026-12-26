-- The website signs people in with one shared password and reads through its own limited role.
CREATE SCHEMA webapp_auth;

-- Wrong passwords only, kept for a day, to slow down guessing.
CREATE TABLE webapp_auth.password_attempts (
  attempt_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  at         timestamptz NOT NULL DEFAULT now(),
  ip         text NOT NULL
);
CREATE INDEX ON webapp_auth.password_attempts (ip, at DESC);

-- Created without a password: it cannot sign in until an owner sets one.
CREATE ROLE webapp_site NOLOGIN;
ALTER ROLE webapp_site SET statement_timeout = '15s';
ALTER ROLE webapp_site SET default_transaction_read_only = off;

GRANT USAGE ON SCHEMA boxing, webapp_auth TO webapp_site;
GRANT SELECT ON boxing.competitions, boxing.athlete_aliases, boxing.athletes_kept_apart, boxing.bouts,
                boxing.placings, boxing.data_quality_issues, boxing.v_corners, boxing.athlete_summary TO webapp_site;
-- Birth data stays out of the website's reach: many boxers are under 18.
GRANT SELECT (athlete_id, display_name, name_key, gender, nation, is_indian, home_team, teams, n_events,
              is_provisional, identity_basis, identity_status, may_be_same_as, first_seen, last_seen) ON boxing.athletes TO webapp_site;
GRANT SELECT, INSERT, DELETE ON webapp_auth.password_attempts TO webapp_site;

-- Row-level security everywhere: Supabase's public API roles match no policy, so they read nothing.
DO $$
DECLARE t record;
BEGIN
  FOR t IN SELECT tablename FROM pg_tables WHERE schemaname = 'boxing' LOOP
    EXECUTE format('ALTER TABLE boxing.%I ENABLE ROW LEVEL SECURITY', t.tablename);
    EXECUTE format('CREATE POLICY site_reads ON boxing.%I FOR SELECT TO webapp_site USING (true)', t.tablename);
  END LOOP;
END $$;
ALTER TABLE webapp_auth.password_attempts ENABLE ROW LEVEL SECURITY;
CREATE POLICY site_attempts ON webapp_auth.password_attempts FOR ALL TO webapp_site USING (true) WITH CHECK (true);
