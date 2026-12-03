"""Control Group Consortium — Flask front end.

Every page is rendered on the server from the SQL files in database/queries/.
Filters are plain GET forms and exports are CSV downloads, so the site needs
no JavaScript.

Run from the project root:
    flask --app app/app.py run
"""

import csv
import io
from datetime import date, datetime, timedelta

from flask import Flask, Response, abort, render_template, request, url_for

from db import close_db, run_query, scalar

app = Flask(__name__)
app.teardown_appcontext(close_db)

# Defaults sit inside the sample data (events run 2026-04-01 to 2026-06-30),
# so every page shows data the first time it is opened.
DEFAULTS = {
    "start": date(2026, 4, 1),
    "end": date(2026, 6, 30),
    "at": datetime(2026, 6, 15, 14, 0),
    "review": date(2026, 6, 15),
}

FILTER_LABELS = {
    "start": "From",
    "end": "To",
    "at": "At time",
    "review": "Review date",
}

NAV = [
    ("overview", "Overview"),
    ("resources", "Resources"),
    ("research", "Research"),
    ("staff", "Staff & Access"),
    ("finance", "Costs & Funding"),
]


# --------------------------------------------------------------------------
# Filters
# --------------------------------------------------------------------------

def parse_filters(fields):
    """Read the page's filter fields from the query string.
    Invalid values fall back to the defaults and add a message for the page."""
    values, errors = {}, []
    for name in fields:
        raw = request.args.get(name, "").strip()
        default = DEFAULTS[name]
        if not raw:
            values[name] = default
            continue
        try:
            if name == "at":
                values[name] = datetime.fromisoformat(raw)
            else:
                values[name] = date.fromisoformat(raw)
        except ValueError:
            values[name] = default
            errors.append(f"“{raw}” is not a valid value for “{FILTER_LABELS[name]}”; the default was used.")

    if "start" in values and "end" in values and values["start"] > values["end"]:
        errors.append("“From” was after “To”, so the default period was used.")
        values["start"], values["end"] = DEFAULTS["start"], DEFAULTS["end"]
    return values, errors


def sql_params(f):
    """Turn filter values into the ISO-8601 strings the SQL files expect.
    'To' is inclusive on screen, so the SQL end bound is the next midnight."""
    p = {}
    if "start" in f:
        p["start"] = f"{f['start'].isoformat()}T00:00:00"
    if "end" in f:
        p["end"] = f"{(f['end'] + timedelta(days=1)).isoformat()}T00:00:00"
    if "at" in f:
        p["at"] = f["at"].strftime("%Y-%m-%dT%H:%M:%S")
    elif "review" in f:
        p["at"] = f"{f['review'].isoformat()}T00:00:00"
    elif "end" in f:
        p["at"] = p["end"]
    return p


def form_values(f):
    """Values to put back into the <input> elements."""
    out = {}
    for name, value in f.items():
        out[name] = value.strftime("%Y-%m-%dT%H:%M") if name == "at" else value.isoformat()
    return out


# --------------------------------------------------------------------------
# Table definitions
# --------------------------------------------------------------------------

def col(key, label, kind="text", **opts):
    """kind: text, int, num, money, pct, datetime, badge, days, bar."""
    return {"key": key, "label": label, "kind": kind, **opts}


def section(key, title, query, columns, rows, note="", empty="No records in this period."):
    # Bars scaled to the column maximum need that maximum up front.
    for c in columns:
        if c["kind"] == "bar" and c.get("scale") == "max":
            c["max"] = max((r[c["key"]] or 0 for r in rows), default=0) or 1
    return {
        "key": key, "title": title, "query": query, "columns": columns,
        "rows": rows, "note": note, "empty": empty,
    }


def total(rows, key):
    return sum((r.get(key) or 0) for r in rows)


# --------------------------------------------------------------------------
# Page builders: each returns stats and sections for its template
# --------------------------------------------------------------------------

ACTIVE_PROJECTS_SQL = """
SELECT COUNT(DISTINCT x.projectId)
FROM event e JOIN experiment x ON x.experimentId = e.experimentId
WHERE e.eventType = 'experiment' AND e.eventStatus <> 'cancelled'
  AND e.startAt >= :start AND e.startAt < :end
"""

SCHEDULED_EVENTS_SQL = """
SELECT COUNT(*) FROM event
WHERE eventStatus <> 'cancelled' AND startAt >= :start AND startAt < :end
"""


def build_resources(p):
    capacity = run_query("q01_resource_capacity", p)
    occupancy = run_query("q06_current_occupancy", p)
    workload = run_query("q03_maintenance_workload", p)
    occupied = len({r["resource"] for r in occupancy})
    stats = [
        ("Total resources", len(capacity), "int"),
        ("Occupied at selected time", occupied, "int"),
        ("Free at selected time", len(capacity) - occupied, "int"),
        ("Operations events", total(workload, "event_count"), "int"),
    ]
    sections = [
        section("occupancy", "Occupancy at Selected Time", "q06_current_occupancy", [
            col("resource", "Resource"),
            col("activity", "Activity", "badge"),
            col("startAt", "Start", "datetime"),
            col("endAt", "End", "datetime"),
            col("project", "Project"),
            col("assigned_staff", "Staff", "int"),
        ], occupancy, note="Resources in use at the “At time” value.",
            empty="No resource is in use at this time."),
        section("capacity", "Resource Capacity", "q01_resource_capacity", [
            col("resource", "Resource"),
            col("resource_kind", "Kind", "badge"),
            col("booked_hours", "Booked hours", "bar", scale="max", fmt="num"),
            col("blocked_hours", "Blocked hours", "num"),
            col("available_hours", "Available hours", "num"),
        ], capacity, note="Experiment hours booked vs. hours blocked by setup, maintenance and other operations."),
        section("maintenance", "Maintenance Workload", "q03_maintenance_workload", [
            col("activity", "Activity", "badge"),
            col("event_count", "Events", "int"),
            col("event_hours", "Event hours", "num"),
            col("resource_hours", "Resource hours", "bar", scale="max", fmt="num"),
            col("assigned_staff_hours", "Staff hours", "num"),
        ], workload),
    ]
    return stats, sections


def build_research(p):
    monthly = run_query("q02_monthly_activity", p)
    fairness = run_query("q05_request_fairness", p)
    collab = run_query("q11_collaboration", p)
    stats = [
        ("Active projects", scalar(ACTIVE_PROJECTS_SQL, p), "int"),
        ("Completed sessions", total(monthly, "completed_sessions"), "int"),
        ("Planned sessions", total(monthly, "planned_sessions"), "int"),
        ("Requesting institutions", len(fairness), "int"),
    ]
    sections = [
        section("monthly", "Monthly Activity", "q02_monthly_activity", [
            col("month", "Month", "month"),
            col("completed_sessions", "Completed", "int"),
            col("planned_sessions", "Planned", "int"),
            col("cancelled_sessions", "Cancelled", "int"),
            col("active_projects", "Projects", "int"),
        ], monthly),
        section("fairness", "Request Outcomes by Institution", "q05_request_fairness", [
            col("institution", "Institution"),
            col("requests", "Requests", "int"),
            col("accommodated", "Accommodated", "int"),
            col("rejected", "Rejected", "int"),
            col("pending", "Pending", "int"),
            col("accommodation_pct", "Accommodation rate", "bar", scale=100, fmt="pct", low=60),
        ], fairness, note="Based on the latest decision for each request; lowest rate first."),
        section("collab", "Cross-institution Collaboration", "q11_collaboration", [
            col("project", "Project"),
            col("researchers", "Researchers", "int"),
            col("institutions", "Institutions", "int"),
            col("paying_parties", "Paying parties", "int"),
            col("shared_amount", "Shared cost", "money"),
        ], collab, note="Projects whose members come from more than one institution."),
    ]
    return stats, sections


def build_staff(p):
    load = run_query("q04_staff_load", p)
    renewals = run_query("q10_qualification_renewals", p)
    access = run_query("q13_access_accountability", p)
    stats = [
        ("Staff members", len(load), "int"),
        ("Staff assignments", total(load, "assigned_events"), "int"),
        ("Renewals due in 60 days", len(renewals), "int"),
        ("Denied access attempts", total(access, "denied"), "int"),
    ]
    sections = [
        section("load", "Staff Workload", "q04_staff_load", [
            col("staff_member", "Staff member"),
            col("available_hours", "Available hours", "num"),
            col("assigned_events", "Assignments", "int"),
            col("assigned_hours", "Assigned hours", "num"),
            col("workload_pct", "Workload", "bar", scale="max", fmt="pct"),
        ], load, note="Assigned hours as a share of available hours."),
        section("renewals", "Qualification Renewals", "q10_qualification_renewals", [
            col("person", "Person"),
            col("qualification", "Qualification"),
            col("expires_at", "Expires", "date"),
            col("days_remaining", "Days left", "days"),
            col("required_resources", "Resources needing it", "int"),
        ], renewals, note="Qualifications expiring within 60 days of the review date, with no renewal on file.",
            empty="No qualifications expire within 60 days."),
        section("access", "Access Activity", "q13_access_accountability", [
            col("month", "Month", "month"),
            col("access_attempts", "Attempts", "int"),
            col("granted", "Granted", "int"),
            col("denied", "Denied", "int"),
            col("denial_pct", "Denial rate", "bar", scale=100, fmt="pct", high=20),
            col("distinct_people", "People", "int"),
        ], access),
    ]
    return stats, sections


def build_finance(p):
    costs = run_query("q07_project_costs", p)
    funding = run_query("q08_funding_exposure", p)
    billing = run_query("q09_billing_status", p)
    adjustments = run_query("q12_adjustment_review", p)
    for r in funding:
        used = (r["spent_amount"] or 0) + (r["forecast_amount"] or 0)
        r["used_pct"] = round(100.0 * used / r["budget"], 2) if r["budget"] else 0
    stats = [
        ("Realized cost", total(costs, "realized_amount"), "money"),
        ("Forecast cost", total(costs, "forecast_amount"), "money"),
        ("Remaining funding", total(funding, "remaining_amount"), "money"),
        ("Outstanding invoices", total(billing, "outstanding_amount"), "money"),
    ]
    sections = [
        section("costs", "Project Costs", "q07_project_costs", [
            col("project", "Project"),
            col("title", "Title"),
            col("gross_amount", "Gross", "money"),
            col("adjustment_amount", "Adjustments", "money", signed=True),
            col("realized_amount", "Realized", "money"),
            col("forecast_amount", "Forecast", "money"),
        ], costs, note="Realized = finalized charges plus adjustments; forecast = latest estimates for planned events."),
        section("funding", "Funding Status", "q08_funding_exposure", [
            col("funding_source", "Funding source"),
            col("payer", "Payer"),
            col("budget", "Budget", "money"),
            col("spent_amount", "Spent", "money"),
            col("forecast_amount", "Forecast", "money"),
            col("remaining_amount", "Remaining", "money"),
            col("used_pct", "Committed", "bar", scale=100, fmt="pct", high=80),
        ], funding, note="Committed = spent + forecast as a share of budget."),
        section("billing", "Billing Status", "q09_billing_status", [
            col("billing_month", "Month", "month"),
            col("invoices", "Invoices", "int"),
            col("paid_amount", "Paid", "money"),
            col("outstanding_amount", "Outstanding", "money"),
            col("invoiced_amount", "Invoiced", "money"),
        ], billing),
        section("adjustments", "Billing Adjustments", "q12_adjustment_review", [
            col("reason", "Reason"),
            col("authorized_by", "Authorized by"),
            col("adjustments", "Count", "int"),
            col("affected_charges", "Charges", "int"),
            col("credit_amount", "Credits", "money"),
            col("fee_amount", "Fees", "money"),
        ], adjustments),
    ]
    return stats, sections


PAGES = {
    "resources": {
        "title": "Resources",
        "lede": "Capacity, current occupancy and operational workload across shared facilities and equipment.",
        "filters": ["start", "end", "at"],
        "build": build_resources,
    },
    "research": {
        "title": "Research",
        "lede": "Experiment activity, how fairly requests are accommodated, and collaboration between institutions.",
        "filters": ["start", "end"],
        "build": build_research,
    },
    "staff": {
        "title": "Staff & Access",
        "lede": "Staff workload, qualifications that need renewing, and access control outcomes.",
        "filters": ["start", "end", "review"],
        "build": build_staff,
    },
    "finance": {
        "title": "Costs & Funding",
        "lede": "Project costs, funding exposure, invoicing and billing adjustments.",
        "filters": ["start", "end"],
        "build": build_finance,
    },
}


# --------------------------------------------------------------------------
# Template filters
# --------------------------------------------------------------------------

@app.template_filter("fmt")
def fmt(value, kind="text", signed=False):
    if value is None or value == "":
        return "—"
    if kind == "int":
        return f"{int(value):,}"
    if kind == "num":
        return f"{value:,.1f}" if isinstance(value, float) else f"{value:,}"
    if kind == "money":
        sign = "+" if signed and value > 0 else ("−" if value < 0 else "")
        return f"{sign}${abs(value):,.0f}"
    if kind == "pct":
        return f"{value:.1f}%"
    if kind == "datetime":
        try:
            return datetime.fromisoformat(value).strftime("%b %d, %H:%M")
        except ValueError:
            return value
    if kind == "date":
        try:
            return datetime.fromisoformat(value).strftime("%b %d, %Y")
        except ValueError:
            return value
    if kind == "month":
        try:
            return datetime.strptime(value, "%Y-%m").strftime("%b %Y")
        except ValueError:
            return value
    if kind == "badge":
        return str(value).replace("_", " ")
    return value


@app.template_filter("width")
def width(value, maximum):
    """Bar width as a percentage, clamped to 0–100."""
    if not value or not maximum:
        return 0
    return max(0, min(100, round(100.0 * value / maximum, 1)))


@app.context_processor
def inject_nav():
    return {"nav": NAV}


# --------------------------------------------------------------------------
# Routes
# --------------------------------------------------------------------------

@app.route("/")
def overview():
    filters, errors = parse_filters(["start", "end", "at"])
    p = sql_params(filters)

    monthly = run_query("q02_monthly_activity", p)
    capacity = run_query("q01_resource_capacity", p)
    occupancy = run_query("q06_current_occupancy", p)
    load = run_query("q04_staff_load", p)
    renewals = run_query("q10_qualification_renewals", p)
    access = run_query("q13_access_accountability", p)
    fairness = run_query("q05_request_fairness", p)
    billing = run_query("q09_billing_status", p)

    occupied = len({r["resource"] for r in occupancy})
    stats = [
        ("Active projects", scalar(ACTIVE_PROJECTS_SQL, p), "int"),
        ("Scheduled events", scalar(SCHEDULED_EVENTS_SQL, p), "int"),
        ("Free resources now", len(capacity) - occupied, "int"),
        ("Staff on assignment", sum(1 for r in load if r["assigned_events"]), "int"),
    ]

    # Stacked monthly bars: each month's sessions as a share of the busiest month.
    busiest = max((r["completed_sessions"] + r["planned_sessions"] + r["cancelled_sessions"]
                   for r in monthly), default=0) or 1
    for r in monthly:
        r["total"] = r["completed_sessions"] + r["planned_sessions"] + r["cancelled_sessions"]
        r["scale"] = 100.0 / busiest

    lowest = fairness[0] if fairness else None
    attention = [
        {
            "label": "Qualifications expiring within 60 days",
            "value": fmt(len(renewals), "int"),
            "href": url_for("page", name="staff", review=filters["at"].date().isoformat()),
            "warn": bool(renewals),
        },
        {
            "label": "Denied access attempts in period",
            "value": fmt(total(access, "denied"), "int"),
            "href": url_for("page", name="staff", start=form_values(filters)["start"], end=form_values(filters)["end"]),
            "warn": total(access, "denied") > 0,
        },
        {
            "label": "Outstanding invoice amount",
            "value": fmt(total(billing, "outstanding_amount"), "money"),
            "href": url_for("page", name="finance", start=form_values(filters)["start"], end=form_values(filters)["end"]),
            "warn": total(billing, "outstanding_amount") > 0,
        },
        {
            "label": f"Lowest request accommodation{' — ' + lowest['institution'] if lowest else ''}",
            "value": fmt(lowest["accommodation_pct"], "pct") if lowest else "—",
            "href": url_for("page", name="research", start=form_values(filters)["start"], end=form_values(filters)["end"]),
            "warn": bool(lowest and lowest["accommodation_pct"] < 60),
        },
    ]

    modules = [
        ("resources", "Resources", "Capacity, current occupancy and maintenance workload.", "01 · 03 · 06"),
        ("research", "Research", "Monthly activity, request outcomes and collaboration.", "02 · 05 · 11"),
        ("staff", "Staff & Access", "Staff workload, qualification renewals and access activity.", "04 · 10 · 13"),
        ("finance", "Costs & Funding", "Project costs, funding balances, invoices and adjustments.", "07 · 08 · 09 · 12"),
    ]

    return render_template(
        "index.html", active="overview", stats=stats, monthly=monthly,
        attention=attention, modules=modules, errors=errors,
        filters=form_values(filters), filter_fields=["start", "end", "at"],
        filter_labels=FILTER_LABELS,
    )


def build_page(name):
    page = PAGES.get(name)
    if page is None:
        abort(404)
    filters, errors = parse_filters(page["filters"])
    stats, sections = page["build"](sql_params(filters))
    return page, filters, errors, stats, sections


@app.route("/<name>")
def page(name):
    page, filters, errors, stats, sections = build_page(name)
    return render_template(
        "section_page.html", active=name, page=page, stats=stats,
        sections=sections, errors=errors, filters=form_values(filters),
        filter_fields=page["filters"], filter_labels=FILTER_LABELS,
    )


@app.route("/<name>/export.csv")
def export(name):
    """CSV of one section (?section=key) or of every section on the page."""
    page, filters, _errors, _stats, sections = build_page(name)
    wanted = request.args.get("section")
    if wanted:
        sections = [s for s in sections if s["key"] == wanted]
        if not sections:
            abort(404)

    buf = io.StringIO()
    writer = csv.writer(buf)
    for i, s in enumerate(sections):
        if len(sections) > 1:
            if i:
                writer.writerow([])
            writer.writerow([s["title"]])
        writer.writerow([c["label"] for c in s["columns"]])
        for r in s["rows"]:
            writer.writerow([r.get(c["key"]) for c in s["columns"]])

    period = "_".join(v for v in form_values(filters).values())
    filename = f"{name}{'_' + wanted if wanted else ''}_{period}.csv".replace(":", "")
    return Response(
        buf.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.errorhandler(404)
def not_found(_e):
    return render_template("404.html", active=None), 404


if __name__ == "__main__":
    app.run(debug=True)
