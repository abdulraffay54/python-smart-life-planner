# Smart Life Planner

**Pakistan Trip Planner + Monthly Budget Manager** — one Python application with two front ends: a menu-driven terminal interface and a browser UI served by Flask. Both interfaces call the **same** models, validation, calculations, optimization, JSON persistence, and PDF generation code.

## 1. Problem and overview

Planning a trip and managing a monthly household budget involve the same core tasks: collect inputs, validate them, calculate totals, compare against a limit, handle edge cases, save confirmed records, and produce a readable report. Smart Life Planner centralizes those tasks in reusable Python services so the CLI and the browser can never disagree about a total or a feasibility status.

The two modules are:

- **Pakistan Trip Planner** — estimate trip cost, classify budget feasibility, generate a day-wise itinerary, calculate *dynamic* alternatives when over budget, safely edit a saved trip, and produce a PDF after confirmation.
- **Monthly Budget Manager** — create a monthly budget from a built-in budget type, manage categories and expenses, compute planned/actual totals, remaining balance, savings, and overspending, then produce a PDF after confirmation.

Destination costs are **illustrative estimates, not guaranteed current market prices**. They live in `data/destinations.json` and should be verified/updated before relying on a plan.

## 2. Features

- Input validation for budgets, traveller counts, days/nights, months, dates, emails, categories, and JSON records.
- Decimal-safe money handling: values are stored as decimal strings and displayed as `PKR 1,234.56`.
- Feasibility statuses: `Within Budget`, `Exactly Within Budget`, `Over Budget`.
- Optimization that recalculates every alternative with the emergency allowance included; no hardcoded recommendations.
- Draft/preview/confirm flow: estimates and edits never overwrite a confirmed record until confirmation is given.
- Atomic JSON writes (temporary file + `fsync` + `os.replace`) and validation-on-load; corrupted data is reported, never silently replaced.
- ReportLab PDFs with a developer footer and page number on **every** page, unique filenames, and JSON report history.
- Flask JSON API with consistent error codes and HTTP status mapping.
- pytest suite covering calculations, boundaries, persistence, API, CLI, and PDFs.

## 3. Quick start

Requires Python 3.10+.

```bash
python -m pip install -r requirements.txt
```

Launch the terminal interface:

```bash
python main.py
```

Launch the browser interface (default `http://127.0.0.1:5000`):

```bash
python main.py --web
# Optional overrides:
python main.py --web --host 127.0.0.1 --port 8080
```

Environment overrides for isolated data/report locations are available:
`SLP_DATA_DIR`, `SLP_CONFIG_DIR`, `SLP_REPORTS_DIR`.

Run the tests:

```bash
python -m pytest -q
```

## 4. Architecture — one application, two front ends

```text
CLI (cli/menu.py)                Browser (index.html + static/js/*)
      |                                        |
      +------------> SmartLifePlanner <--------+
                     (services/smart_life_planner.py)
                                |
        +-----------------------+------------------------+
        |                       |                        |
 TripPlanner /           MonthlyBudgetManager       ReportService
 TripCostCalculator         Budget + Expense          PDFReportGenerator
 TripFeasibilityChecker     (aggregation)
 TripOptimizer
 ItineraryGenerator
        |                       |                        |
        +-----------------------+------------------------+
                     utils/data_manager.py
            (validated JSON repositories, safe writes)
                                |
        data/*.json   config/*.json   reports/*.pdf
```

- `app.py` is the Flask app factory. Routes in `web/routes.py` are thin adapters: they parse JSON, call the facade, and return JSON or a PDF file. No business logic is duplicated in JavaScript.
- `main.py` chooses the interface. The web server never starts in CLI mode.
- `index.html` lives at the project root (as requested) and is served by Flask with `template_folder` set to the project root. Opening it via `file://` is not supported — use `python main.py --web`.
- `localStorage` stores only the last selected view. Trips, budgets, expenses, and reports are authoritative only in the Python/JSON layer.

## 5. Project structure

```text
main.py                 Entry point (CLI by default, --web for browser UI)
app.py                  Flask application factory
index.html              Root-level browser UI entry page
config/
  app_settings.json     Currency, limits, emergency %, web host/port, budget types
  developer.json        Public developer profile used in PDF footers
data/
  destinations.json     Sample destination catalogue with illustrative costs
  *.example.json        Empty templates for trips/budgets/reports/destinations
  trips.json            Runtime confirmed trips (created on first use; gitignored)
  budgets.json          Runtime budgets and expenses (created on first use; gitignored)
  reports.json          Runtime report metadata (created on first use; gitignored)
models/
  destination.py        Validated destination catalogue record
  trip.py               TripInputs, CostBreakdown, confirmed Trip
  expense.py            Expense record
  budget.py             Budget, Category, summary/aggregation logic
  developer.py          Public developer profile
  report.py             Generated report metadata
services/
  smart_life_planner.py Facade shared by CLI and web
  trip_planner.py       Estimates, confirmed saves, preview/confirm edits
  trip_calculator.py    Single cost-calculation engine
  feasibility_checker.py Budget classification, per-person cost, shortage
  trip_optimizer.py     Dynamic alternatives and deterministic ranking
  itinerary.py          Destination-aware day-wise itinerary
  budget_manager.py     Budget/category/expense operations
  report_generator.py   Abstract ReportGenerator interface
  report_service.py     Confirmation gates, unique paths, report history
pdf/pdf_generator.py    ReportLab implementation with footer on every page
web/routes.py           JSON API controllers
web/errors.py           Exception -> JSON error mapping
cli/input_helpers.py    Safe terminal input loops and formatting
cli/menu.py             Main menu and both module submenus
static/css/styles.css   Responsive styling
static/js/*.js          API client and view controllers (vanilla JS)
tests/                  pytest modules and isolated fixtures
docs/                   Sample PDF screenshots for this README
requirements.txt        pytest, reportlab, Flask
```

## 6. Data design and persistence

All persistent records are JSON. `JsonFileStore` creates missing files with safe defaults, writes via a unique temporary file with `fsync` and `os.replace`, and validates records on load. Invalid JSON or invalid records raise a clear `DataCorruptionError`; the original file is not overwritten.

Illustrative record shapes:

```jsonc
// data/destinations.json
{
  "schema_version": 1,
  "cost_disclaimer": "Illustrative estimates only...",
  "destinations": [{
    "id": "murree", "name": "Murree", "region": "Punjab",
    "category": "Mountains",
    "transportation_cost_per_person": "2500.00",
    "accommodation_cost_per_room_per_night": "6000.00",
    "food_cost_per_person_per_day": "1200.00",
    "activities_cost_per_trip": "3000.00",
    "miscellaneous_cost_per_trip": "1000.00",
    "room_capacity": 4,
    "travel_options": { "Budget": {
      "transport": {"Public": "0.90", "Shared": "1.00", "Private": "1.30"},
      "accommodation": {"Hostel": "0.80", "Guesthouse": "1.00", "Hotel": "1.25"}
    }},
    "sample_activities": ["Mall Road", "Patriata viewpoint"],
    "itinerary_notes": "Illustrative suggestions only..."
  }]
}
```

```jsonc
// data/trips.json — one confirmed record
{
  "schema_version": 1,
  "trips": [{
    "id": "trip_<uuid>", "revision": 1, "status": "confirmed",
    "created_at": "2026-11-27T12:00:00Z", "updated_at": "2026-11-27T12:00:00Z",
    "inputs": {
      "budget": "50000.00", "travellers": 4, "destination_id": "murree",
      "departure_city": "Lahore", "days": 3, "nights": 2,
      "travel_category": "Standard",
      "transportation_preference": "Shared",
      "accommodation_preference": "Guesthouse",
      "destination_type": "Mountains"
    },
    "costs": {
      "transportation": "9500.00", "required_rooms": 1,
      "accommodation": "12000.00", "food": "14400.00",
      "activities": "3000.00", "miscellaneous": "1000.00",
      "pre_emergency_subtotal": "39900.00",
      "emergency_allowance": "3990.00", "total": "43890.00"
    },
    "feasibility": {
      "status": "Within Budget", "cost_per_person": "10972.50",
      "remaining_budget": "6110.00", "shortage": "0.00"
    },
    "itinerary": [{"day": 1, "title": "...", "items": ["..."]}]
  }]
}
```

```jsonc
// data/budgets.json — budget, categories, expenses
{
  "schema_version": 1,
  "budgets": [{
    "id": "budget_<uuid>", "month": "2026-11", "type": "Home & Kitchen",
    "available_amount": "120000.00", "status": "draft",
    "created_at": "...", "updated_at": "...",
    "categories": [{
      "id": "cat_<uuid>", "name": "Emergency savings",
      "normalized_name": "emergency savings",
      "planned_amount": "5000.00",
      "treat_as_savings": true, "active": true
    }],
    "expenses": [{
      "id": "expense_<uuid>", "category_id": "cat_<uuid>",
      "description": "Monthly transfer", "amount": "5000.00",
      "date": "2026-11-05"
    }]
  }]
}
```

```jsonc
// data/reports.json — metadata only; PDFs live in reports/
{
  "schema_version": 1,
  "reports": [{
    "id": "report_<uuid>", "type": "trip", "source_id": "trip_<uuid>",
    "filename": "trip_<id>_report_<uuid>_<timestamp>.pdf",
    "relative_path": "reports/trip_...pdf",
    "generated_at": "2026-11-27T12:00:00Z",
    "developer_snapshot": {
      "developer_name": "Abdul Rafay",
      "github_username": "abdulraffay54",
      "email": "raffyabdul54@gmail.com"
    },
    "summary": {"title": "Pakistan Trip Plan", "total": "43890.00"}
  }]
}
```

IDs use UUID hex with readable prefixes (`trip_`, `budget_`, `cat_`, `expense_`, `report_`). Duplicate IDs and duplicate category names (case/whitespace-insensitive) are rejected.

## 7. Calculation rules and assumptions

Money uses `decimal.Decimal` throughout; results are quantized to 2 decimal places with `ROUND_HALF_UP` and stored as strings.

### Trip

- `transportation = transportation_cost_per_person × preference_multiplier × travellers`
- `required_rooms = ceil(travellers / room_capacity)`
- `accommodation = room_cost × accommodation_multiplier × required_rooms × nights` (**zero nights = zero accommodation**)
- `food = food_cost_per_person_per_day × travellers × days`
- `pre_emergency_subtotal = transportation + accommodation + food + activities + miscellaneous`
- `emergency_allowance = pre_emergency_subtotal × configured_percent / 100` (default **10%**, configurable in `config/app_settings.json`)
- `total = pre_emergency_subtotal + emergency_allowance`
- `cost_per_person = total / travellers`
- `remaining_budget = max(budget - total, 0)`; `shortage = max(total - budget, 0)`

Supported limits (configurable): **1–50 travellers**, **1–30 days**, and **0 ≤ nights ≤ days**. Travel category and destination-specific transport/accommodation options supply the multipliers. All itinerary text is labelled illustrative; no live opening hours or prices are claimed.

### Monthly budget

- `planned_total = sum(category planned amounts)`
- `actual_total = sum(expense amounts)`
- `unallocated = available_amount - planned_total` (negative is flagged as over-allocated, not rejected)
- `remaining_cash = available_amount - actual_total`
- `explicit_savings = sum(expenses in categories marked as savings transfers)`
- `savings = min(explicit_savings + max(remaining_cash, 0), available_amount)` — positive unspent cash counts as savings; explicit transfers are counted once in actual outflow and once as savings, never as both an expense and a duplicate transfer. The result is capped at the available amount so the percentage cannot exceed 100%, while `remaining_cash` still reports any overspending accurately.
- `savings_percentage = savings / available_amount × 100` (maximum `100.00`)
- Category and overall overspending are flagged independently; actual spending may exceed allocations and is reported accurately.
- Deleting a category with expenses requires reassignment to another category or archiving it (keeps history but marks it inactive).

## 8. Optimization and safe modification

When a plan is over budget, `TripOptimizer` builds candidates from the **same cost engine**:

1. Reduce travellers (down to the configured minimum).
2. Reduce days and nights (including zero-night variants).
3. Switch destination (respecting the chosen destination type).
4. Change travel category, transportation, and accommodation preferences within that destination's options.

Every candidate is recalculated in full; only complete costs **including emergency allowance** at or below the budget are shown as feasible. Results are ranked deterministically by **lowest total cost first**, then preserved destination preference, fewer travellers lost, fewer days lost, fewer nights lost, higher remaining budget, and stable destination/option/candidate ID tie-breakers. The output also reports minimum required budget, additional budget needed, changed vs preserved fields, and the count of infeasible attempts. `maximum_feasible_travellers` is the best **traveller-only** reduction, never a preference swap that keeps the original traveller count. If nothing fits, the user is told the only path is to increase the budget.

Editing a saved trip produces a before/after preview with all changed fields and recalculated totals/feasibility. Only an explicit `confirm=True` writes a new revision; cancel, refresh, or exit leaves the original record untouched.

## 9. Workflows

### CLI

Main menu:

```text
1. Pakistan Trip Planner
2. Monthly Budget Manager
3. View Previous Reports
4. Developer Information
5. Exit
```

The trip submenu covers estimate, alternatives, list, view itinerary, modify, PDF, and delete. The budget submenu covers create/select budgets, add/update/delete or archive categories, add/update/delete expenses, view summary, confirm for reporting, generate PDF, list, and delete. Invalid menu options print a message and redisplay the menu; input helpers reprompt on invalid values.

Sample terminal output:

```text
============================================================
SMART LIFE PLANNER
============================================================
1. Pakistan Trip Planner
...
Select option: 1

TRIP ESTIMATE
Destination: Murree
Feasibility: Within Budget
Transportation: PKR 9,500.00
Required rooms: 1
Accommodation: PKR 12,000.00
Food: PKR 14,400.00
Activities: PKR 3,000.00
Miscellaneous: PKR 1,000.00
Emergency allowance: PKR 3,990.00
Total estimated cost: PKR 43,890.00
Cost per person: PKR 10,972.50
Remaining budget: PKR 6,110.00
Shortage: PKR 0.00
```

### Browser UI

Views: **Dashboard** (saved counts, current-month spending/balance, empty states), **Trip Planner** (form, estimate, alternatives, itinerary, saved trips, edit/preview/confirm, PDF, delete), **Budget Manager** (create/select budget, categories, expenses, summary, confirm, PDF, history), **Previous Reports** (metadata + working download links; missing files are labelled), and **Developer** (public profile from `config/developer.json`).

Controls show loading, success, validation, and error states; destructive actions require confirmation; requests are guarded against double submission. PKR formatting is consistent with the backend.

## 10. API overview

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/health`, `/api/dashboard`, `/api/developer`, `/api/destinations`, `/api/budget-types`, `/api/config` | Metadata and configuration |
| POST | `/api/trips/estimate`, `/api/trips/optimize` | Non-persisting estimate and alternatives |
| GET / POST | `/api/trips`, `/api/trips/<id>` | List/create/read confirmed trips |
| POST | `/api/trips/<id>/preview-edit` | Preview draft changes |
| PUT | `/api/trips/<id>` | Confirm draft changes (`{"draft": {...}, "confirm": true}`) |
| DELETE | `/api/trips/<id>` | Delete trip |
| GET / POST / PUT / DELETE | `/api/budgets...` | Budget CRUD, categories, expenses, summary, confirm |
| GET | `/api/reports` | Report metadata and file availability |
| POST | `/api/reports/trip/<id>`, `/api/reports/budget/<id>` | Generate PDF after confirmation |
| GET | `/api/reports/<id>/download` | Download existing PDF |

Errors use a consistent JSON shape, e.g.
`{"error": {"code": "VALIDATION_ERROR", "message": "...", "details": {...}}}`
with appropriate 400/404/409/500 status codes.

## 11. Reports and PDF generation

PDFs are generated **only** after a trip or budget is confirmed. `ReportService` loads the public developer profile, assigns a unique report ID and filename, creates `reports/` if missing, builds the PDF, and stores metadata in `data/reports.json`. On failure the partial PDF is deleted and no metadata is saved.

Trip PDF includes heading/title, report ID and generation timestamp, destination, departure city, travellers, days/nights, preferences, full cost breakdown, total, cost per person, budget, remaining/shortage, feasibility, and the day-wise itinerary. Budget PDF includes month, type, available amount, category planned/actual/difference rows, totals, balance, savings and savings percentage, unallocated amount, and overspending categories. Every page shows the developer name, GitHub username, email, and `Page N` footer. Previously generated reports can be opened from the CLI or downloaded from the browser UI; they are never overwritten.

To view a generated report: open `reports/<filename>.pdf`, or click its link in **Previous Reports**.

### Sample report screenshots

First pages rendered from production PDF output with PyMuPDF (rendering is only used for these images; the app itself needs only ReportLab):

| Trip report | Budget report |
| --- | --- |
| ![Sample trip PDF first page](docs/sample-trip-report.png) | ![Sample budget PDF first page](docs/sample-budget-report.png) |

## 12. OOP and Python concepts

Classes with distinct responsibilities: `Destination`, `TripInputs`, `CostBreakdown`, `Trip`, `Expense`, `Category`, `Budget`, `DeveloperProfile`, `ReportMetadata`; `TripPlanner`, `TripCostCalculator`, `TripFeasibilityChecker`, `TripOptimizer`, `ItineraryGenerator`, `MonthlyBudgetManager`, `ReportService`; abstract `ReportGenerator` with concrete `PDFReportGenerator`; `SmartLifePlanner` facade; repository classes in `utils/data_manager.py`; `CommandLineInterface` and input helpers.

Meaningful `collections` usage: `Counter` for planned/actual category totals, `defaultdict` for grouping actual expenses by category, `deque` for bounded recent activity, and `NamedTuple` records (`CostBreakdown`, `RankingKey`). The code also demonstrates variables/types, conditions, loops, reusable functions, string formatting, comprehensions, file handling, and exception handling.

## 13. Tests

```bash
python -m pytest -q
```

Modules:

| Module | Coverage |
| --- | --- |
| `test_validators.py` | Invalid/valid budgets, counts, dates, months (including year `0000`), emails, categories, formatting |
| `test_trip_calculator.py` | Full formula, zero nights, room-capacity boundaries, multipliers, allowance configuration |
| `test_feasibility_checker.py` | Exact budget, ±1 PKR, insufficient budget, allowance flipping feasibility |
| `test_itinerary.py` | One-day/zero-night, multi-day, and `nights == days` final-night wording |
| `test_trip_planner.py` | Persistence, auto-destination, preview/cancel/confirm, repeated edits, deletion |
| `test_trip_optimizer.py` | Budget increase, all axes, affordability-first ranking, infeasible attempts, traveller-only maximum, no-solution |
| `test_budget_manager.py` | CRUD, duplicates, status gate, savings cap, overspending, category reassignment/archive |
| `test_data_manager.py` | Missing/empty/corrupt JSON, safe writes, duplicate IDs/months, deep trip/report validation |
| `test_api.py` | Health/index, estimate isolation, CRUD, direct-status rejection, confirmation gates, error mapping, PDF download |
| `test_cli.py` | Input retries, menus, PDF/decline and delete confirmation gates, absolute report paths, entry points |
| `test_pdf_generator.py` | PDF content, destination display name, PKR formatting, metadata validation, footers, unique filenames, failure handling |

Result of the most recent full run:

```text
151 passed
```

Tests use `tmp_path`-isolated roots and never touch real user data.

## 14. Developer configuration

Edit `config/developer.json` with your own public details:

```json
{
  "developer_name": "Your Name",
  "github_username": "your-github-username",
  "email": "you@example.com"
}
```

Values are trimmed and validated (username cannot contain spaces, email must be well formed). They appear in every PDF footer and in the browser **Developer** view. **Never put passwords, API keys, or private data in this file.** The committed values are examples from the assignment brief and should be verified/replaced by the submitting student.

## 15. Notes and limitations

- Destination costs and itineraries are explicitly illustrative; no live pricing, booking, or schedule integration exists.
- Runtime record files and generated PDFs are gitignored; only templates, sample destination data, and `reports/.gitkeep` are tracked.
- The app is designed for local use (`127.0.0.1` by default); do not expose the Flask server publicly without adding authentication and hardening.
