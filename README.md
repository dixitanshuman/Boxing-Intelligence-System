# Boxing results cleaning

Turns the raw Indian boxing results database and its result books (PDF) into checked tables. The source folder is only read, never changed.

```
pip install -r requirements.txt          # also needs pdftotext (poppler)
python -m cleaning.run      --source "<Boxing Data>" --out cleaned --cache sheet-text --decisions identity_decisions.csv
python -m cleaning.validate --data cleaned --source "<Boxing Data>" --cache sheet-text --decisions identity_decisions.csv
python -m cleaning.scoring  --workbook "Boxing Scoring Index.xlsx" --data cleaned
python -m cleaning.workbook --data cleaned --out boxing_results_cleaned.xlsx
python -m cleaning.review   --data cleaned --out boxers_to_confirm.xlsx
python -m cleaning.collect  --data cleaned --decisions identity_decisions.csv --out for-manager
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
- **Decisions by a person** go in `identity_decisions.csv` (`--decisions` in run and validate). `same` joins the records. `different` keeps them as separate boxers, marked `unsure` in
  `identity_status`, with the possible match in `may_be_same_as`. The file holds names, so it is not in the repository.
- **Weight:** records are joined only if the change of weight class is one real boxers make. The limits come from boxers known by full name and team, by age
  group and time between events. When a name fits several boxers, the closest weight counts in favour.
- **How sure is a boxer?** See `identity_basis` in athletes. "one-word name, different teams" is the weakest.
- **Finish:** the official medal list comes first, then the official standings, then the bracket. `source` in placings says which.
- **Rounds** are worked back from the final. They stay empty for round-robin groups, Olympic qualifiers, and books with missing days.
- **Finals marked `official medal table`** in `verification` have a winner and score but no judges' cards, because the book has none.
- **2023 National Games (Goa)** is left out: its scan cannot be read. The 2025 Khelo India women's finals come from a published report.
- `pipeline/` is the original parser. The cleaning step reuses its weight-class reader.
