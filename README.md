# Control Group Consortium Database (Group 2)

The Control Group Consortium is a group of research institutions that share
facilities, equipment, technical staff and funding. This project is a SQLite
database for the consortium, plus a small website for looking at the data.

## Project layout
```
database/
  Group2_Schema.sql          schema (tables, constraints, indexes)
  Group2_Data.sql            sample data
  controlGroupConsortium.db  ready-built SQLite database
  queries/q01 … q13.sql      the 13 analysis queries
  queries/q14 … q17.sql      weekly trend queries behind the line charts
app/
  app.py                     Flask routes, filters, page definitions
  db.py                      read-only SQLite access; runs database/queries/*.sql
  charts.py                  line charts: works out SVG coordinates on the server
  templates/                 Jinja2 templates (base, macros, pages, 404)
  static/style.css           the whole stylesheet
```

## Run it

```bash
python3 -m venv .venv
source .venv/bin/activate          # All our group members use Mac, if you use Windows, then: .venv\Scripts\activate
pip install -r requirements.txt
flask --app app/app.py run
```

Then open <http://127.0.0.1:5000>.

## Pages

| Page | URL | Filters | Line chart | Tables |
|---|---|---|---|---|
| Overview | `/` | From, To, At time | q14 resource hours per week | (summary of q01, q04, q05, q06, q09, q10, q13) |
| Resources | `/resources` | From, To, At time | q14 resource hours per week | q06 occupancy, q01 capacity, q03 maintenance |
| Research | `/research` | From, To | q16 sessions per week | q02 monthly activity, q05 request fairness, q11 collaboration |
| Staff & Access | `/staff` | From, To, Review date | q17 access attempts per week | q04 staff load, q10 renewals, q13 access |
| Costs & Funding | `/finance` | From, To | q15 cumulative cost | q07 project costs, q08 funding, q09 billing, q12 adjustments |

## Some reminders 
- Filters are ordinary GET forms, so every view has a shareable URL,
  e.g. `/finance?start=2026-05-01&end=2026-05-31`.
- “To” is inclusive: the app passes the next midnight as the SQL `:end` bound.
- Defaults fall inside the sample data (2026-04-01 – 2026-06-30).
- **Sorting**: click any column header. The sort is a link
  (`?sort=<table>.<column>&dir=asc|desc`) handled in Python, and CSV exports
  follow it.
- Each page has one headline figure (the coloured card); the others are plain.
- **Export CSV** downloads every table on a page; the small **CSV** link on
  each table downloads only that table (`/<page>/export.csv?section=<key>`).
- The database is opened read-only (`mode=ro`); the site cannot change data.
- Fonts (Big Shoulders Display, Libre Caslon Text, Martian Mono) load from
  Google Fonts; offline, the page falls back to local fonts and still works.

## Group members

Iris, Haoquan, Qisheng and Yanhan. We hope you enjoy using our database and website!
