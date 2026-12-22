-- VBF's Boxing Scoring Index: points = first-place value of the event's tier x share for the place.
-- Values are copied from the workbook "Boxing Scoring Index.xlsx". To change one, update these tables;
-- the site and its explanation page read them directly.
-- No foreign keys to the results tables: a data load replaces those and must not clear these.
CREATE TABLE boxing.scoring_tiers (
  tier text PRIMARY KEY, position smallint NOT NULL UNIQUE, kind text NOT NULL CHECK (kind IN ('International','Domestic')),
  covers text NOT NULL, first_points integer NOT NULL CHECK (first_points >= 0)
);
CREATE TABLE boxing.scoring_places (
  kind text NOT NULL CHECK (kind IN ('International','Domestic')), place smallint NOT NULL, share numeric(4,2) NOT NULL CHECK (share BETWEEN 0 AND 1),
  PRIMARY KEY (kind, place)
);
-- An event with several age groups can have a different tier for each.
CREATE TABLE boxing.competition_tiers (
  competition_id integer NOT NULL, age_group text NOT NULL, tier text NOT NULL REFERENCES boxing.scoring_tiers,
  PRIMARY KEY (competition_id, age_group)
);

INSERT INTO boxing.scoring_tiers (tier, position, kind, covers, first_points) VALUES
  ('Elite_OG', 1, 'International', 'Olympic Games', 220000),
  ('Elite_WCH', 2, 'International', 'World Championships (World Boxing; IBA 2023)', 200000),
  ('Elite_CG', 3, 'International', 'Asian Games, Commonwealth Games', 105000),
  ('Elite_CC', 4, 'International', 'Asian Elite Championships', 105000),
  ('Elite_OQ', 5, 'International', 'Olympic qualification events', 50000),
  ('Elite_WCF', 6, 'International', 'World Boxing Cup Finals', 40000),
  ('Elite_WCUP', 7, 'International', 'World Boxing Cup stages', 20000),
  ('Elite_INT', 8, 'International', 'Other international tournaments (Strandja, Boxam, Bocskai, Feliks Stamm, Thailand Open, Usti GP)', 7000),
  ('Elite_DUAL', 9, 'International', 'Dual matches (no placings)', 0),
  ('U23_CC', 10, 'International', 'Asian U22 / U23 Championships', 30000),
  ('U23_INT', 11, 'International', 'U22 / U23 international tournaments', 8000),
  ('Youth_WCH', 12, 'International', 'U19 World Championships (World Boxing; IBA Youth Worlds)', 70000),
  ('Youth_YOG', 13, 'International', 'Youth Olympic Games', 60000),
  ('Youth_CC', 14, 'International', 'Asian U19 / Youth Championships', 20000),
  ('Youth_INT', 15, 'International', 'U19 international tournaments (Futures Cup, Boxam Youth)', 8000),
  ('Junior_WCH', 16, 'International', 'U17 World Championships', 50000),
  ('Junior_CC', 17, 'International', 'Asian U17 / Junior Championships, Asian Youth Games', 10000),
  ('Junior_INT', 18, 'International', 'U17 international tournaments', 5000),
  ('SubJunior_CC', 19, 'International', 'Asian U15 / Schools Championships', 5000),
  ('SubJunior_INT', 20, 'International', 'U15 international tournaments', 2500),
  ('Elite_NC', 21, 'Domestic', 'Elite National Championships', 5000),
  ('Elite_NG', 22, 'Domestic', 'National Games', 5000),
  ('Elite_ST', 23, 'Domestic', 'BFI Elite Cup, selection tournaments', 4000),
  ('Elite_KIUG', 24, 'Domestic', 'Khelo India University Games', 4000),
  ('Youth_KIYG', 25, 'Domestic', 'Khelo India Youth Games', 4000),
  ('Youth_NC', 26, 'Domestic', 'Youth (U19) National Championships', 2500),
  ('Youth_SG', 27, 'Domestic', 'National School Games U19', 1000),
  ('Junior_NC', 28, 'Domestic', 'Junior (U17) National Championships', 1250),
  ('SubJunior_NC', 29, 'Domestic', 'Sub-junior (U15) National Championships', 625);

INSERT INTO boxing.scoring_places (kind, place, share) VALUES
  ('International', 1, 1),
  ('International', 2, 0.65),
  ('International', 3, 0.4),
  ('International', 5, 0.2),
  ('International', 9, 0.1),
  ('Domestic', 1, 1),
  ('Domestic', 2, 0.65),
  ('Domestic', 3, 0.4),
  ('Domestic', 5, 0.2);

INSERT INTO boxing.competition_tiers (competition_id, age_group, tier) VALUES
  (1, 'Junior U17', 'Junior_NC'), (2, 'Elite', 'Elite_NC'), (3, 'Elite', 'Elite_NC'),
  (4, 'U22/U23', 'U23_CC'), (5, 'Youth U19', 'Youth_KIYG'), (6, 'Youth U19', 'Youth_KIYG'),
  (7, 'Elite', 'Elite_INT'), (8, 'Elite', 'Elite_WCH'), (9, 'Elite', 'U23_INT'),
  (9, 'Junior U17', 'Junior_INT'), (9, 'Sub-junior U15', 'SubJunior_INT'), (9, 'U22/U23', 'U23_INT'),
  (9, 'Youth U19', 'Youth_INT'), (10, 'Elite', 'Elite_INT'), (11, 'Elite', 'Elite_WCH'),
  (12, 'Elite', 'Elite_INT'), (13, 'Youth U19', 'Youth_SG'), (14, 'Youth U19', 'Youth_SG'),
  (15, 'Junior U17', 'Junior_NC'), (16, 'Youth U19', 'Youth_NC'), (17, 'Youth U19', 'Youth_NC'),
  (18, 'Elite', 'Elite_CG'), (19, 'Junior U17', 'Junior_CC'), (20, 'Youth U19', 'Youth_CC'),
  (21, 'Elite', 'Elite_INT'), (22, 'Elite', 'Elite_NC'), (23, 'Elite', 'Elite_NG'),
  (24, 'Junior U17', 'Junior_WCH'), (25, 'Elite', 'Elite_NC'), (26, 'Elite', 'Elite_INT'),
  (27, 'Elite', 'Elite_INT'), (28, 'Elite', 'Elite_INT'), (29, 'Sub-junior U15', 'SubJunior_NC'),
  (30, 'Sub-junior U15', 'SubJunior_NC'), (31, 'Elite', 'Elite_OQ'), (32, 'U22/U23', 'U23_CC'),
  (33, 'Youth U19', 'Youth_CC'), (34, 'Elite', 'Elite_INT'), (35, 'Elite', 'Elite_OQ'),
  (36, 'Elite', 'Elite_OG'), (37, 'Junior U17', 'Junior_CC'), (38, 'Sub-junior U15', 'SubJunior_CC'),
  (39, 'Elite', 'Elite_INT'), (40, 'Elite', 'Youth_INT'), (40, 'Junior U17', 'Junior_INT'),
  (40, 'Sub-junior U15', 'SubJunior_INT'), (40, 'Youth U19', 'Youth_INT'), (41, 'Youth U19', 'Youth_WCH'),
  (42, 'Youth U19', 'Youth_WCH'), (43, 'Elite', 'Elite_CC'), (44, 'Elite', 'Elite_WCF'),
  (45, 'Elite', 'Elite_NC'), (46, 'Elite', 'Elite_NG'), (47, 'Elite', 'Elite_NG'),
  (48, 'Elite', 'Elite_INT'), (49, 'Elite', 'Elite_INT'), (50, 'Elite', 'Elite_INT'),
  (51, 'Elite', 'Elite_NC'), (52, 'Elite', 'Elite_WCUP'), (53, 'Junior U17', 'Junior_CC'),
  (53, 'Sub-junior U15', 'SubJunior_CC'), (54, 'Youth U19', 'Youth_NC'), (55, 'Youth U19', 'Youth_NC'),
  (56, 'Elite', 'Elite_WCUP'), (57, 'Youth U19', 'Youth_KIYG'), (58, 'Youth U19', 'Youth_KIYG'),
  (59, 'Elite', 'Elite_INT'), (60, 'Elite', 'Elite_ST'), (61, 'Junior U17', 'Junior_NC'),
  (62, 'Junior U17', 'Junior_NC'), (63, 'Elite', 'Elite_WCUP'), (64, 'Youth U19', 'Youth_CC'),
  (65, 'U22/U23', 'U23_CC'), (66, 'Sub-junior U15', 'SubJunior_NC'), (67, 'Sub-junior U15', 'SubJunior_NC'),
  (68, 'Elite', 'Elite_WCH'), (69, 'Junior U17', 'Junior_CC'), (70, 'Elite', 'Youth_INT'),
  (70, 'Junior U17', 'Junior_INT'), (70, 'Sub-junior U15', 'SubJunior_INT'), (70, 'Youth U19', 'Youth_INT'),
  (71, 'Elite', 'Elite_ST'), (72, 'Elite', 'Elite_ST'), (73, 'Elite', 'Elite_DUAL'),
  (74, 'Elite', 'Elite_WCF'), (75, 'Elite', 'Elite_KIUG'), (76, 'Elite', 'Elite_KIUG'),
  (77, 'Elite', 'Elite_NC'), (78, 'Elite', 'Elite_NC'), (79, 'Elite', 'Elite_INT'),
  (80, 'Elite', 'Elite_INT'), (81, 'Elite', 'Elite_CC'), (82, 'Elite', 'Elite_INT'),
  (83, 'Youth U19', 'Youth_INT'), (84, 'Elite', 'Elite_WCUP'), (85, 'Sub-junior U15', 'SubJunior_CC'),
  (86, 'Junior U17', 'Junior_CC'), (87, 'Elite', 'Elite_INT'), (88, 'Elite', 'Elite_INT'),
  (89, 'Elite', 'Elite_WCUP'), (90, 'Youth U19', 'Youth_CC'), (91, 'U22/U23', 'U23_CC'),
  (92, 'Elite', 'Elite_CG'), (93, 'Elite', 'Elite_CG'), (94, 'Youth U19', 'Youth_WCH'),
  (95, 'Elite', 'Elite_WCF'), (96, 'Youth U19', 'Youth_YOG');

CREATE VIEW boxing.v_index_points WITH (security_invoker = true) AS
SELECT p.athlete_id, p.competition_id, c.month, c.scope, p.age_group, p.place, t.tier,
       round(t.first_points * coalesce(s.share, 0))::int AS points
FROM boxing.placings p
JOIN boxing.competitions c USING (competition_id)
LEFT JOIN boxing.competition_tiers ct ON ct.competition_id = p.competition_id AND ct.age_group = p.age_group
LEFT JOIN boxing.scoring_tiers t USING (tier)
LEFT JOIN boxing.scoring_places s ON s.kind = t.kind AND s.place = p.place
WHERE p.coverage <> 'partial' AND p.athlete_id IS NOT NULL;

COMMENT ON VIEW boxing.v_finish_points IS 'Replaced by boxing.v_index_points; no longer used by the site.';

ALTER TABLE boxing.scoring_tiers ENABLE ROW LEVEL SECURITY;
ALTER TABLE boxing.scoring_places ENABLE ROW LEVEL SECURITY;
ALTER TABLE boxing.competition_tiers ENABLE ROW LEVEL SECURITY;
CREATE POLICY site_reads ON boxing.scoring_tiers FOR SELECT TO webapp_site USING (true);
CREATE POLICY site_reads ON boxing.scoring_places FOR SELECT TO webapp_site USING (true);
CREATE POLICY site_reads ON boxing.competition_tiers FOR SELECT TO webapp_site USING (true);
GRANT SELECT ON boxing.scoring_tiers, boxing.scoring_places, boxing.competition_tiers, boxing.v_index_points TO webapp_site;
