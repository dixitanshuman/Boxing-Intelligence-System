# Boxing results cleaning

Turns the raw Indian boxing results database and its result books (PDF) into checked tables. The source folder is only read, never changed.

```
pip install -r requirements.txt          # also needs pdftotext (poppler)
python -m cleaning.run      --source "<Boxing Data>" --out cleaned --cache sheet-text --decisions identity_decisions.csv
python -m cleaning.validate --data cleaned --source "<Boxing Data>" --cache sheet-text --decisions identity_decisions.csv
python -m cleaning.scoring  --workbook "Boxing Scoring Index.xlsx" --data cleaned
python -m cleaning.workbook --data cleaned --out boxing_results_cleaned.xlsx
python -m cleaning.review   --data cleaned --out boxers_to_confirm.xlsx
python -m pytest -q
```

## Tables

| File | One row per |
|---|---|
| competitions, bouts, athletes, placings | event, bout, boxer, and boxer's finish at an event |
| athlete_aliases | spelling of a boxer's name at an event |
| athlete_id_map | old athlete id and the id it has now (`split` = 1 when an old id held more than one boxer) |
| athlete_merges, athletes_kept_apart | records joined, and matching names not joined, with the reason |
| change_log | changed value: old, new, why |
| data_quality_issues | point the result books leave open |
| scoring_workbook_links | row of the scoring workbook, with the cleaned boxer id and finish |

## Rules

- **Partial events** have `coverage` = partial in competitions, bouts and placings, and their own sheets in the Excel file. Leave them out of totals and trends.
- **Same boxer:** two records are joined when their names match with more than 50% confidence. They stay apart when something rules it out:
  both at one event, birth years or age groups that cannot fit, weights too far apart, or several boxers who fit equally well.
- **Decisions by a person** go in `identity_decisions.csv` (`--decisions` in run and validate). Those records are kept as separate boxers, marked `unsure` in
  `identity_status`, with the possible match in `may_be_same_as`. The file holds names, so it is not in the repository.
- **Weight:** records are joined only if the change of weight class is one real boxers make. The limits come from boxers known by full name and team, by age
  group and time between events. When a name fits several boxers, the closest weight counts in favour.
- **How sure is a boxer?** See `identity_basis` in athletes. "one-word name, different teams" is the weakest.
- **Finish:** the official medal list comes first, then the official standings, then the bracket. `source` in placings says which.
- **Rounds** are worked back from the final. They stay empty for round-robin groups, Olympic qualifiers, and books with missing days.
- **Finals marked `official medal table`** in `verification` have a winner and score but no judges' cards, because the book has none.
- **2023 National Games (Goa)** is left out: its scan cannot be read. The 2025 Khelo India women's finals come from a published report.
- `pipeline/` is the original parser. The cleaning step reuses its weight-class reader.

# Database and website

| Folder | What it is |
|---|---|
| `supabase/migrations` | Tables, the per-boxer summary, the website's limited role, and the token-gated loading functions |
| `loader` | Checks the cleaned CSV files and loads them; the live tables change only if every check passes |
| `web` | The website (Next.js on Vercel, Mumbai region) |

**Reload the data:** an owner opens a load in the Supabase SQL editor with `select ops.open_ingest('<sha-256 of a random secret>')`, then runs
`python -m loader.load` (see its help). The load closes itself when it succeeds.

**Website settings (Vercel environment variables)**

| Name | Value |
|---|---|
| `DATABASE_URL` | transaction pooler connection for the `webapp_site` role |
| `SITE_PASSWORD_HASH` | output of `echo -n 'the password' \| npm run -s password` in `web` |
| `SESSION_SECRET` | at least 32 random characters; changing it signs everybody out |

Every page needs the site password. The website's role cannot read dates of birth. Never commit the result tables: they name boxers under 18.

**Run it locally:** `cd web && npm ci && npm run dev`, with the three variables set. Checks: `npm run typecheck && npm test && npm run build`.

## LA 2028 classes

`web/lib/la28.ts` holds the 14 Olympic classes, places and qualifier dates from the [qualification system](https://stillmed.olympics.com/media/Documents/Olympic-Games/LA28/BOX-LA28-Qualification-System.pdf) of 6 November 2026. Update it if a newer version is published.

## Talent ID and Leaderboards

`/leaderboards` ranks Indian boxers by total index points and opens each row to the competitions behind them. `/talent` (Talent ID, once called Scouting) ranks by the score below. Weight ranges, shared by both and the Boxers page, are in `web/lib/weight.ts`. Menu names follow BullsAi.

The Talent ID page ranks Indian boxers in every age group, elite included, who boxed in the last 24 months on file and have at least two rated bouts.

- **Strength rating:** an Elo rating over counted bouts in date order, in `supabase/migrations/*_ratings.sql`. It refreshes after each load. Bouts since January 2025: it picks the winner in 68%.
- **Points:** VBF's Boxing Scoring Index, first-place value of the event's tier times the share for the place. The values live in `boxing.scoring_tiers`, `boxing.scoring_places` and `boxing.competition_tiers`; change them there and the site and its explanation follow. Give every new event a tier.
- **Score:** the average of the two percentiles within age group and gender.
- **Evidence:** `python analysis/backtest_scouting.py --data <cleaned folder> --index <workbook>` rebuilds past lists and counts later international medals. After a reload, run it again and update `web/lib/backtest.ts`.
- **Explanations:** the site's (i) buttons open sections of `web/app/data/page.tsx`; topics are listed in `web/lib/topics.ts`.
- **Limits:** birth dates are mostly unknown, so maturity can look like talent. Selection for India explains part of the backtest link.
