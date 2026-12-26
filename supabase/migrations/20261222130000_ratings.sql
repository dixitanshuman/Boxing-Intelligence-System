-- Strength ratings: Elo over every counted bout, oldest first, so beating a strong boxer is worth
-- more than beating a weak one. Checked on data it had not seen: see README, "Scouting".
--
-- Start: 1500 for elite, 50 less per younger age group, 200 more for a debut at an international event.
-- Step: 80, three times that for a first bout and falling with experience. Split points decisions
-- move a rating 30% less; RSC and KO move it 15% more.
CREATE FUNCTION boxing.compute_ratings()
RETURNS TABLE (athlete_id integer, rating real, rating_year_ago real, rated_bouts integer)
LANGUAGE plpgsql STABLE SET search_path = '' AS $$
DECLARE
  r double precision[]; n integer[]; past double precision[]; top integer; b record;
  year_ago date; taken boolean := false; start double precision; rr double precision; rb double precision; nr integer; nb integer;
  expected double precision; won integer; weight double precision;
BEGIN
  SELECT max(a.athlete_id) INTO top FROM boxing.athletes a;
  IF top IS NULL THEN RETURN; END IF;
  r := array_fill(NULL::double precision, ARRAY[top]); n := array_fill(0, ARRAY[top]); past := r;
  SELECT max(bout_date) - 365 INTO year_ago FROM boxing.bouts;
  FOR b IN
    SELECT x.red_athlete_id AS red, x.blue_athlete_id AS blue, x.winner, x.method, x.score_red, x.score_blue, x.age_group, c.scope,
           coalesce(x.bout_date, (c.month || '-15')::date) AS on_date
    FROM boxing.bouts x JOIN boxing.competitions c USING (competition_id)
    WHERE x.coverage = 'complete' AND x.winner IS NOT NULL AND x.method IS DISTINCT FROM 'WO'
      AND x.red_athlete_id IS NOT NULL AND x.blue_athlete_id IS NOT NULL
    ORDER BY on_date, coalesce(array_position(ARRAY['R64','R32','R16','QF','SF','F'], x.round), 1), x.bout_id
  LOOP
    IF NOT taken AND b.on_date > year_ago THEN past := r; taken := true; END IF;
    start := 1500 - 50 * (5 - array_position(ARRAY['Sub-junior U15','Junior U17','Youth U19','U22/U23','Elite'], b.age_group))
             + CASE WHEN b.scope = 'international' THEN 200 ELSE 0 END;
    rr := coalesce(r[b.red], start); rb := coalesce(r[b.blue], start); nr := n[b.red]; nb := n[b.blue];
    expected := 1 / (1 + power(10::double precision, (rb - rr) / 400));
    won := CASE WHEN b.winner = 'R' THEN 1 ELSE 0 END;
    weight := CASE WHEN b.method IN ('RSC','KO') THEN 1.15
                   WHEN b.method = 'WP' AND least(b.score_red, b.score_blue) > 0 THEN 0.7 ELSE 1 END;
    r[b.red] := rr + 80 * (1 + 2.0 / (1 + nr)) * weight * (won - expected);
    r[b.blue] := rb - 80 * (1 + 2.0 / (1 + nb)) * weight * (won - expected);
    n[b.red] := nr + 1; n[b.blue] := nb + 1;
  END LOOP;
  RETURN QUERY SELECT i, r[i]::real, past[i]::real, n[i] FROM generate_series(1, top) i WHERE n[i] > 0;
END $$;
REVOKE ALL ON FUNCTION boxing.compute_ratings() FROM PUBLIC;

CREATE MATERIALIZED VIEW boxing.athlete_rating AS SELECT * FROM boxing.compute_ratings();
CREATE UNIQUE INDEX ON boxing.athlete_rating (athlete_id);

-- Finish points: what a boxer has won, by the level of the event.
CREATE VIEW boxing.v_finish_points WITH (security_invoker = true) AS
SELECT p.athlete_id, c.competition_id, c.month, c.scope, p.age_group, p.place,
       CASE WHEN c.scope = 'international' THEN CASE p.place WHEN 1 THEN 6 WHEN 2 THEN 5 WHEN 3 THEN 4 WHEN 5 THEN 1 ELSE 0 END
            ELSE CASE p.place WHEN 1 THEN 4 WHEN 2 THEN 3 WHEN 3 THEN 2 WHEN 5 THEN 1 ELSE 0 END END AS points
FROM boxing.placings p JOIN boxing.competitions c USING (competition_id)
WHERE p.coverage <> 'partial' AND p.athlete_id IS NOT NULL;

GRANT SELECT ON boxing.athlete_rating, boxing.v_finish_points TO webapp_site;

-- Every load writes one row to ops.load_runs last, so ratings are rebuilt in the same transaction.
CREATE FUNCTION ops.refresh_ratings() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
BEGIN
  REFRESH MATERIALIZED VIEW boxing.athlete_rating;
  RETURN NULL;
END $$;
REVOKE ALL ON FUNCTION ops.refresh_ratings() FROM PUBLIC;
CREATE TRIGGER refresh_ratings AFTER INSERT ON ops.load_runs FOR EACH STATEMENT EXECUTE FUNCTION ops.refresh_ratings();
