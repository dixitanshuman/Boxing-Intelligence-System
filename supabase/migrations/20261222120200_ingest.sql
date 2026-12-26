-- How a new build of the data gets in, without a database password on anyone's laptop.
--
-- The loader calls three functions over HTTPS with a one-time token. Rows land in staging;
-- boxing_ingest_commit checks them and swaps them in as one transaction, so a failed load
-- leaves the live tables exactly as they were.
--
-- The public API role can call the functions only while a load is open. An owner opens one with
--   select ops.open_ingest('<sha-256 of a random secret, hex>');
-- and a successful commit closes it again.
CREATE SCHEMA ops;
CREATE SCHEMA boxing_stage;

CREATE TABLE ops.ingest_tokens (
  token_sha256 text PRIMARY KEY CHECK (token_sha256 ~ '^[0-9a-f]{64}$'),
  issued_at    timestamptz NOT NULL DEFAULT now(),
  expires_at   timestamptz NOT NULL,
  used_at      timestamptz
);
CREATE TABLE ops.load_runs (
  run_id    bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  loaded_at timestamptz NOT NULL DEFAULT now(),
  counts    jsonb NOT NULL
);
ALTER TABLE ops.ingest_tokens ENABLE ROW LEVEL SECURITY;
ALTER TABLE ops.load_runs ENABLE ROW LEVEL SECURITY;
GRANT USAGE ON SCHEMA ops TO webapp_site;
GRANT SELECT ON ops.load_runs TO webapp_site;
CREATE POLICY site_reads ON ops.load_runs FOR SELECT TO webapp_site USING (true);

-- Parents before children: this is also the insert order.
CREATE FUNCTION ops.ingest_tables() RETURNS text[] LANGUAGE sql IMMUTABLE SET search_path = '' AS $$
  SELECT ARRAY['competitions','athletes','athlete_aliases','athletes_kept_apart','bouts','placings','data_quality_issues']
$$;

DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ops.ingest_tables() LOOP
    EXECUTE format('CREATE TABLE boxing_stage.%I (LIKE boxing.%I)', t, t);
    EXECUTE format('ALTER TABLE boxing_stage.%I ENABLE ROW LEVEL SECURITY', t);
  END LOOP;
END $$;

CREATE FUNCTION ops.check_ingest_token(p_token text) RETURNS void
LANGUAGE plpgsql SET search_path = '' AS $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM ops.ingest_tokens
                  WHERE token_sha256 = encode(sha256(convert_to(coalesce(p_token, ''), 'UTF8')), 'hex')
                    AND used_at IS NULL AND expires_at > now()) THEN
    RAISE EXCEPTION 'ingest token is missing, expired or already used' USING ERRCODE = '28000';
  END IF;
END $$;

CREATE FUNCTION public.boxing_ingest_begin(p_token text) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
DECLARE t text;
BEGIN
  PERFORM ops.check_ingest_token(p_token);
  FOREACH t IN ARRAY ops.ingest_tables() LOOP
    EXECUTE format('TRUNCATE boxing_stage.%I', t);
  END LOOP;
END $$;

CREATE FUNCTION public.boxing_ingest_rows(p_token text, p_table text, p_rows jsonb) RETURNS integer
LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' SET statement_timeout = '60s' AS $$
DECLARE n integer;
BEGIN
  PERFORM ops.check_ingest_token(p_token);
  IF NOT p_table = ANY (ops.ingest_tables()) THEN
    RAISE EXCEPTION 'unknown table %', p_table;
  END IF;
  EXECUTE format('INSERT INTO boxing_stage.%I SELECT * FROM jsonb_populate_recordset(null::boxing_stage.%I, $1)', p_table, p_table)
    USING p_rows;
  GET DIAGNOSTICS n = ROW_COUNT;
  RETURN n;
END $$;

CREATE FUNCTION public.boxing_ingest_commit(p_token text, p_expected jsonb) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' SET statement_timeout = '180s' AS $$
DECLARE t text; got bigint; counts jsonb := '{}'; n_bouts integer; n_wins integer;
BEGIN
  PERFORM ops.check_ingest_token(p_token);
  EXECUTE 'TRUNCATE ' || (SELECT string_agg(format('boxing.%I', x), ', ') FROM unnest(ops.ingest_tables()) x);
  FOREACH t IN ARRAY ops.ingest_tables() LOOP
    EXECUTE format('INSERT INTO boxing.%I SELECT * FROM boxing_stage.%I', t, t);
    GET DIAGNOSTICS got = ROW_COUNT;
    IF got = 0 OR got IS DISTINCT FROM (p_expected ->> t)::bigint THEN
      RAISE EXCEPTION 'load stopped, nothing changed: % has % rows, expected %', t, got, p_expected ->> t;
    END IF;
    counts := counts || jsonb_build_object(t, got);
    EXECUTE format('TRUNCATE boxing_stage.%I', t);
  END LOOP;

  -- A result checked by hand against the official medal table: India at the 2026 World Cup Finals.
  SELECT count(*), count(*) FILTER (WHERE result = 'W') INTO n_bouts, n_wins
    FROM boxing.v_corners WHERE competition = 'World Boxing Cup Finals Tashkent' AND team = 'IND';
  IF (n_bouts, n_wins) IS DISTINCT FROM (29, 12) THEN
    RAISE EXCEPTION 'load stopped, nothing changed: World Cup Finals 2026 gives % bouts and % wins, expected 29 and 12', n_bouts, n_wins;
  END IF;

  REFRESH MATERIALIZED VIEW boxing.athlete_summary;
  INSERT INTO ops.load_runs (counts) VALUES (counts);
  UPDATE ops.ingest_tokens SET used_at = now()
   WHERE token_sha256 = encode(sha256(convert_to(p_token, 'UTF8')), 'hex');
  REVOKE EXECUTE ON FUNCTION public.boxing_ingest_begin(text), public.boxing_ingest_rows(text, text, jsonb),
                             public.boxing_ingest_commit(text, jsonb) FROM anon;
  RETURN counts;
END $$;

CREATE FUNCTION ops.open_ingest(p_sha256 text, p_valid interval DEFAULT '6 hours') RETURNS timestamptz
LANGUAGE plpgsql SET search_path = '' AS $$
DECLARE until timestamptz;
BEGIN
  INSERT INTO ops.ingest_tokens (token_sha256, expires_at) VALUES (p_sha256, now() + p_valid) RETURNING expires_at INTO until;
  GRANT EXECUTE ON FUNCTION public.boxing_ingest_begin(text), public.boxing_ingest_rows(text, text, jsonb),
                            public.boxing_ingest_commit(text, jsonb) TO anon;
  NOTIFY pgrst, 'reload schema';
  RETURN until;
END $$;

REVOKE ALL ON FUNCTION ops.ingest_tables(), ops.open_ingest(text, interval), ops.check_ingest_token(text) FROM PUBLIC;
REVOKE ALL ON FUNCTION public.boxing_ingest_begin(text), public.boxing_ingest_rows(text, text, jsonb),
                       public.boxing_ingest_commit(text, jsonb) FROM PUBLIC, anon, authenticated;
