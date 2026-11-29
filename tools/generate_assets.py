#!/usr/bin/env python3
"""Regenerate the README PNGs from one light-paper design system.

No third-party Python packages are required. SVG is rasterised with the local
Chrome/Edge installation, so the generated files stay reproducible without a
build step or network access.
"""

from __future__ import annotations

import html
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
DEMO = ROOT / "index.html"

BG = "#F6F8FB"
SURFACE = "#FFFFFF"
INK = "#10243A"
MUTED = "#3F5063"
LINE = "#D9E2EA"
LINE_SOFT = "#EAF0F5"
ACCENT = "#0E7C72"
ACCENT_SOFT = "#E7F4F1"
OK = "#125737"
OK_SOFT = "#E9F5EE"
WARN = "#6D4200"
WARN_SOFT = "#FFF5E2"
BAD = "#8F1D16"
BAD_SOFT = "#FDECEA"
INFO = "#17446F"
INFO_SOFT = "#EAF2FB"
TERMINAL = "#10243A"
TERMINAL_TEXT = "#EAF2FB"

SANS = "Segoe UI, Arial, sans-serif"
MONO = "Cascadia Mono, Consolas, monospace"


def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def t(x, y, value, size=20, weight=400, fill=INK, anchor="start", mono=False, spacing=None):
    family = MONO if mono else SANS
    ls = f' letter-spacing="{spacing}"' if spacing is not None else ""
    return (
        f'<text x="{x}" y="{y}" fill="{fill}" font-family="{family}" '
        f'font-size="{size}" font-weight="{weight}" text-anchor="{anchor}"{ls}>'
        f"{esc(value)}</text>"
    )


def tb(x, y, lines, size=16, lh=25, weight=400, fill=MUTED, mono=False):
    family = MONO if mono else SANS
    spans = []
    for i, line in enumerate(lines):
        dy = 0 if i == 0 else lh
        spans.append(f'<tspan x="{x}" dy="{dy}">{esc(line)}</tspan>')
    return (
        f'<text fill="{fill}" font-family="{family}" font-size="{size}" '
        f'font-weight="{weight}">{"".join(spans)}</text>'
        .replace("<text ", f'<text x="{x}" y="{y}" ', 1)
    )


def rect(x, y, w, h, fill=SURFACE, stroke=None, sw=1, rx=12):
    border = f' stroke="{stroke}" stroke-width="{sw}"' if stroke else ""
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}"{border}/>'


def line(x1, y1, x2, y2, color=LINE, sw=1.5, dash=None):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    return (
        f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" '
        f'stroke="{color}" stroke-width="{sw}"{d}/>'
    )


def arrow(x1, y1, x2, y2, color=ACCENT, sw=2):
    return (
        f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" '
        f'stroke-width="{sw}" marker-end="url(#arrow)"/>'
    )


def pill(x, y, w, label, fill=ACCENT_SOFT, fg=ACCENT, border=ACCENT_SOFT, h=34):
    return (
        rect(x, y, w, h, fill, border, 1, 17)
        + t(x + w / 2, y + 23, label, 15, 600, fg, "middle")
    )


def card(x, y, w, h, title, lines=(), accent=False, title_size=20, body_size=16, lh=24):
    fill = SURFACE
    border = LINE
    out = rect(x, y, w, h, fill, border, 1, 12)
    if accent:
        out += rect(x, y, w, 4, ACCENT, None, 0, 2)
    out += t(x + 24, y + 40, title, title_size, 600, INK)
    if lines:
        out += tb(x + 24, y + 78, list(lines), body_size, lh, 400, MUTED)
    return out


def row_label(x, y, label, value, w=640, value_color=INK):
    out = t(x, y, label, 18, 400, MUTED)
    out += t(x + w, y, value, 18, 600, value_color, "end")
    out += line(x, y + 12, x + w, y + 12, LINE_SOFT, 1)
    return out


def svg_open(w, h):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
        f'viewBox="0 0 {w} {h}">'
        '<defs><marker id="arrow" markerWidth="10" markerHeight="8" refX="9" refY="4" '
        'orient="auto"><path d="M0,0 L10,4 L0,8 Z" fill="' + ACCENT + '"/></marker></defs>'
        f'<rect width="{w}" height="{h}" fill="{BG}"/>'
    )


def frame(w, h, title, subtitle, index, filename, body):
    out = svg_open(w, h)
    out += t(80, 74, "SMART LIFE PLANNER", 15, 700, ACCENT, spacing="2")
    out += t(1520, 74, index, 15, 600, MUTED, "end")
    out += t(80, 126, title, 42, 600, INK)
    out += t(80, 162, subtitle, 21, 400, MUTED)
    out += line(80, 190, 1520, 190, LINE, 1)
    out += body
    out += line(80, 944, 1520, 944, LINE, 1)
    out += t(80, 978, "Smart Life Planner · documentation graphic", 14, 400, MUTED)
    out += t(1520, 978, filename, 14, 400, MUTED, "end")
    return out + "</svg>"


# ---------------------------------------------------------------------------
# 00-banner.png
# ---------------------------------------------------------------------------

def banner():
    out = svg_open(1600, 620)
    out += t(80, 76, "SMART LIFE PLANNER", 16, 700, ACCENT, spacing="2")
    out += t(1520, 76, "00 / 10", 15, 600, MUTED, "end")
    out += t(80, 158, "Smart Life Planner", 62, 600, INK)
    out += tb(80, 210, ["Pakistan Trip Planner +", "Monthly Budget Manager"], 24, 34, 500, INK)
    out += t(80, 322, "One Python service layer. Two front ends.", 21, 400, MUTED)
    out += t(80, 356, "Reports are generated only after confirmation.", 19, 400, MUTED)
    out += pill(80, 408, 180, "Trip planner")
    out += pill(274, 408, 200, "Budget manager")
    out += pill(488, 408, 270, "PDF after confirmation")

    out += rect(820, 108, 700, 430, SURFACE, LINE, 1, 14)
    out += t(852, 148, "One application", 19, 600, INK)
    out += card(850, 170, 310, 66, "CLI", (), title_size=18)
    out += card(1180, 170, 310, 66, "Browser UI", (), title_size=18)
    out += arrow(1005, 236, 1005, 262)
    out += arrow(1335, 236, 1335, 262)
    out += card(1020, 266, 300, 68, "SmartLifePlanner", (), accent=True, title_size=18)
    out += arrow(1170, 334, 945, 372)
    out += arrow(1170, 334, 1170, 372)
    out += arrow(1170, 334, 1395, 372)
    out += card(850, 376, 190, 66, "Trip services", (), title_size=16)
    out += card(1075, 376, 190, 66, "Budget manager", (), title_size=16)
    out += card(1300, 376, 190, 66, "Report service", (), title_size=16)
    out += arrow(945, 442, 945, 470)
    out += arrow(1170, 442, 1170, 470)
    out += arrow(1395, 442, 1395, 470)
    out += rect(850, 474, 640, 42, ACCENT_SOFT, None, 0, 8)
    out += t(1170, 501, "Validated JSON records · PDF reports", 17, 600, ACCENT, "middle")
    out += line(80, 576, 1520, 576, LINE, 1)
    out += t(80, 604, "Illustrative costs · Decimal money · confirmation gates", 14, 400, MUTED)
    return out + "</svg>"


# ---------------------------------------------------------------------------
# 01-project-structure.png
# ---------------------------------------------------------------------------

def project_structure():
    body = ""
    cards = [
        (80, 226, 335, 220, "Entry points", [
            "main.py — CLI or --web",
            "app.py — Flask factory",
            "index.html — standalone demo",
        ]),
        (435, 226, 335, 220, "Models", [
            "destination.py", "trip.py", "budget.py", "expense.py",
            "developer.py · report.py",
        ]),
        (790, 226, 335, 220, "Services", [
            "smart_life_planner.py", "trip_calculator.py",
            "trip_optimizer.py", "budget_manager.py",
            "report_service.py",
        ]),
        (1145, 226, 375, 220, "Storage & config", [
            "data/*.json — records",
            "config/*.json — settings",
            "reports/*.pdf — generated",
            "utils/data_manager.py — safe writes",
        ]),
        (80, 476, 460, 220, "Front ends", [
            "cli/menu.py — terminal interface",
            "web/routes.py — JSON API",
            "static/js/*.js — vanilla controllers",
            "static/css/styles.css — responsive UI",
        ]),
        (565, 476, 460, 220, "Tests", [
            "calculations and boundaries",
            "persistence and CLI",
            "Flask API and PDFs",
            "tmp_path-isolated fixtures",
        ]),
        (1050, 476, 470, 220, "Documentation & demo", [
            "README.md — this guide",
            "docs/ — sample report pages",
            "assets/ — README graphics",
            "templates/index.html — Flask UI",
        ]),
    ]
    for x, y, w, h, title, lines in cards:
        body += card(x, y, w, h, title, lines, accent=(title in {"Services", "Tests"}))
    body += rect(80, 736, 1440, 90, ACCENT_SOFT, None, 0, 12)
    body += t(112, 770, "One shared facade", 19, 600, ACCENT)
    body += t(
        112, 804,
        "CLI and browser call the same Python services; no business math is duplicated in JavaScript.",
        19, 400, INK,
    )
    return frame(1600, 1000, "Repository structure",
                 "Entry points, shared Python layers, front ends, tests, and documentation",
                 "01 / 10", "assets/01-project-structure.png", body)


# ---------------------------------------------------------------------------
# 02-program-flow.png
# ---------------------------------------------------------------------------

def program_flow():
    body = ""
    body += card(140, 220, 560, 86, "CLI", ("cli/menu.py",), title_size=20, body_size=16)
    body += card(900, 220, 560, 86, "Browser", ("templates/index.html + static/js/*",), title_size=20, body_size=16)
    body += arrow(420, 306, 720, 340)
    body += arrow(1180, 306, 880, 340)
    body += card(650, 344, 300, 74, "SmartLifePlanner", (), accent=True, title_size=19)
    body += arrow(800, 418, 320, 456)
    body += arrow(800, 418, 800, 456)
    body += arrow(800, 418, 1280, 456)
    body += card(100, 460, 440, 118, "Trip services", (
        "calculator · feasibility · optimizer", "itinerary · safe edit preview",
    ))
    body += card(580, 460, 440, 118, "MonthlyBudgetManager", (
        "categories · expenses · summary", "confirmation gate",
    ))
    body += card(1060, 460, 440, 118, "ReportService", (
        "confirmation · unique paths", "metadata · failure cleanup",
    ))
    body += arrow(320, 578, 720, 620)
    body += arrow(800, 578, 800, 620)
    body += arrow(1280, 578, 880, 620)
    body += card(450, 624, 700, 78, "utils/data_manager.py",
                 ("validated JSON repositories · atomic writes",), title_size=19)
    body += arrow(800, 702, 800, 736)
    body += card(100, 740, 440, 90, "data/*.json", (), title_size=19)
    body += card(580, 740, 440, 90, "config/*.json", (), title_size=19)
    body += card(1060, 740, 440, 90, "reports/*.pdf", (), title_size=19)
    body += pill(560, 868, 480, "Validate → calculate → confirm → persist → report",
                 ACCENT_SOFT, ACCENT, ACCENT_SOFT, 38)
    return frame(1600, 1000, "One application, two front ends",
                 "CLI and browser share validation, calculations, persistence, and reporting",
                 "02 / 10", "assets/02-program-flow.png", body)


# ---------------------------------------------------------------------------
# 03-data-model.png
# ---------------------------------------------------------------------------

def data_model():
    body = ""
    body += t(80, 224, "TRIP RECORDS", 14, 700, ACCENT, spacing="1.5")
    body += t(570, 224, "BUDGET RECORDS", 14, 700, ACCENT, spacing="1.5")
    body += t(1060, 224, "REPORT RECORDS", 14, 700, ACCENT, spacing="1.5")

    trip = [
        (250, 250, 100, "Destination", ("id · name · region", "costs · room capacity")),
        (380, 250, 110, "TripInputs", ("budget · travellers", "destination · days / nights")),
        (520, 250, 110, "CostBreakdown", ("total PKR 43,890.00", "allowance PKR 3,990.00")),
        (660, 250, 110, "Feasibility", ("Within Budget", "per person 10,972.50")),
        (800, 250, 100, "Itinerary", ("day-wise suggestions", "illustrative only")),
    ]
    for y, x, h, title, lines in trip:
        body += card(x, y, 440, h, title, lines, title_size=18, body_size=15, lh=22)
    for y1, y2 in [(350, 380), (490, 520), (630, 660), (770, 800)]:
        body += arrow(300, y1, 300, y2)

    budget = [
        (250, 140, "Budget", ("2026-11 · Home & Kitchen", "available 120,000 · draft")),
        (420, 130, "Category", ("planned amount", "savings flag · active")),
        (580, 130, "Expense", ("category · description", "amount · date")),
        (740, 150, "Budget.summary()", ("planned 96,000 · actual 92,700",
                                        "savings 32,300 · 26.92%")),
    ]
    for y, h, title, lines in budget:
        body += card(570, y, 440, h, title, lines, title_size=18, body_size=15, lh=22)
    for y1, y2 in [(390, 420), (550, 580), (710, 740)]:
        body += arrow(790, y1, 790, y2)

    reports = [
        (250, 160, "ReportMetadata", ("id · type · source_id", "filename · generated_at")),
        (450, 140, "developer_snapshot", ("name · GitHub username", "email")),
        (630, 130, "summary", ("title · total", "source record values")),
        (800, 100, "reports/*.pdf", ("developer footer on every page",)),
    ]
    for y, h, title, lines in reports:
        body += card(1060, y, 460, h, title, lines, title_size=18, body_size=15, lh=22)
    for y1, y2 in [(410, 450), (590, 630), (760, 800)]:
        body += arrow(1290, y1, 1290, y2)

    body += pill(80, 922, 1440,
                 "UUID-prefixed IDs · duplicate IDs and duplicate category names are rejected",
                 ACCENT_SOFT, ACCENT, ACCENT_SOFT, 0)
    # The pill above is a full-width note; draw it as a quiet band instead.
    body = body.replace(
        pill(80, 922, 1440,
             "UUID-prefixed IDs · duplicate IDs and duplicate category names are rejected",
             ACCENT_SOFT, ACCENT, ACCENT_SOFT, 0),
        rect(80, 916, 1440, 24, ACCENT_SOFT, None, 0, 6)
        + t(1520, 933,
            "UUID-prefixed IDs · duplicate IDs and category names are rejected",
            13, 500, ACCENT, "end"),
    )
    return frame(1600, 1000, "Data model",
                 "Validated records for trips, budgets, expenses, and report metadata",
                 "03 / 10", "assets/03-data-model.png", body)


# ---------------------------------------------------------------------------
# 04-concepts-map.png
# ---------------------------------------------------------------------------

def concepts_map():
    body = ""
    center_x, center_y = 800, 500
    nodes = [
        (100, 220, 380, 116, "OOP · validated records",
         ("dataclasses · models", "parse, validate, serialize")),
        (610, 220, 380, 116, "Collections",
         ("Counter · defaultdict", "deque · NamedTuple")),
        (1120, 220, 380, 116, "Decimal money",
         ("string storage", "ROUND_HALF_UP to 2 places")),
        (100, 480, 380, 116, "Validation & exceptions",
         ("shared checks · domain rules", "DataCorruptionError")),
        (1120, 480, 380, 116, "Interfaces",
         ("CLI · Flask routes", "abstract ReportGenerator")),
        (100, 740, 380, 116, "Verification",
         ("pytest · 151 passing tests", "isolated tmp_path roots")),
        (610, 740, 380, 116, "PDF output",
         ("ReportLab · unique filenames", "footer on every page")),
    ]
    for x, y, w, h, title, lines in nodes:
        cx = x + w / 2
        cy = y + h / 2
        body += line(center_x, center_y, cx, cy, ACCENT_SOFT, 2)
        body += card(x, y, w, h, title, lines, title_size=18, body_size=15, lh=22)
    body += rect(610, 430, 380, 140, INK, None, 0, 14)
    body += t(800, 482, "Shared Python services", 24, 600, SURFACE, "middle")
    body += t(800, 520, "one source of truth for both front ends", 16, 400, "#B7C7D6", "middle")
    body += t(800, 906,
              "Functions, loops, comprehensions, type hints, file handling, and JSON serialization tie the modules together.",
              17, 400, MUTED, "middle")
    return frame(1600, 1000, "Python concepts in use",
                 "One service layer connects records, rules, interfaces, verification, and output",
                 "04 / 10", "assets/04-concepts-map.png", body)


# ---------------------------------------------------------------------------
# 05-validation-flow.png
# ---------------------------------------------------------------------------

def validation_flow():
    body = ""
    body += card(80, 220, 340, 100, "Input",
                 ("CLI prompt · browser form · JSON",), title_size=19)
    body += card(470, 220, 430, 100, "Shared checks",
                 ("budget · counts · dates · month · email", "category · JSON structure"), title_size=19)
    body += card(950, 220, 570, 100, "Domain rules",
                 ("1–50 travellers · 1–30 days · 0 ≤ nights ≤ days",
                  "duplicate IDs and category names"), title_size=19)
    body += arrow(420, 270, 470, 270)
    body += arrow(900, 270, 950, 270)

    body += pill(560, 348, 480, "PASS", OK_SOFT, OK, OK_SOFT)
    body += pill(1040, 348, 480, "FAIL", BAD_SOFT, BAD, BAD_SOFT)
    body += arrow(685, 320, 685, 348)
    body += arrow(1165, 320, 1165, 348)

    body += card(300, 410, 460, 112, "Calculation",
                 ("trip costs · budget summary", "optimization · itinerary"), title_size=19)
    body += card(840, 410, 460, 112, "Clear error",
                 ("CLI reprompt", "JSON VALIDATION_ERROR"), title_size=19)
    body += arrow(685, 382, 530, 410)
    body += arrow(1165, 382, 1070, 410)

    body += card(300, 570, 460, 112, "Confirmation gate",
                 ("draft / preview → confirm=True", "cancel leaves record unchanged"), title_size=19)
    body += card(840, 570, 460, 112, "Original record unchanged",
                 ("no write on cancel, refresh, or exit",), title_size=19)
    body += arrow(530, 522, 530, 570)
    body += arrow(1070, 522, 1070, 570)

    body += card(300, 730, 460, 112, "Persist and report",
                 ("atomic JSON write", "PDF only after confirmation"), title_size=19)
    body += card(840, 730, 460, 112, "Corrupt data reported",
                 ("bad JSON or records are never", "silently replaced"), title_size=19)
    body += arrow(530, 682, 530, 730)
    body += arrow(1070, 682, 1070, 730)

    body += pill(300, 884, 1000,
                 "Validation happens before calculation and again before every write",
                 INFO_SOFT, INFO, INFO_SOFT, 36)
    return frame(1600, 1000, "Validation before calculation",
                 "Shared checks, domain rules, and explicit confirmation protect every record",
                 "05 / 10", "assets/05-validation-flow.png", body)


# ---------------------------------------------------------------------------
# 06-sample-output.png
# ---------------------------------------------------------------------------

def sample_output():
    body = ""
    body += rect(80, 220, 700, 700, SURFACE, LINE, 1, 14)
    body += t(112, 270, "Trip estimate — Murree", 26, 600, INK)
    body += t(112, 306, "Budget 50,000 · 4 travellers · 3 days / 2 nights", 17, 400, MUTED)
    rows = [
        ("Transportation", "PKR 9,500.00"),
        ("Required rooms", "1"),
        ("Accommodation", "PKR 12,000.00"),
        ("Food", "PKR 14,400.00"),
        ("Activities", "PKR 3,000.00"),
        ("Miscellaneous", "PKR 1,000.00"),
        ("Pre-emergency subtotal", "PKR 39,900.00"),
        ("Emergency allowance (10%)", "PKR 3,990.00"),
    ]
    y = 356
    for label, value in rows:
        body += row_label(112, y, label, value, 636)
        y += 43
    body += rect(112, 702, 636, 70, ACCENT_SOFT, None, 0, 10)
    body += t(140, 735, "Total estimated cost", 20, 600, ACCENT)
    body += t(720, 735, "PKR 43,890.00", 24, 700, ACCENT, "end")
    body += t(112, 812, "Cost per person", 18, 400, MUTED)
    body += t(720, 812, "PKR 10,972.50", 18, 600, INK, "end")
    body += t(112, 850, "Remaining budget", 18, 400, MUTED)
    body += t(720, 850, "PKR 6,110.00", 18, 600, OK, "end")
    body += pill(112, 880, 200, "Within Budget", OK_SOFT, OK, OK_SOFT, 28)

    body += rect(820, 220, 700, 700, SURFACE, LINE, 1, 14)
    body += t(852, 270, "Monthly budget — 2026-11", 26, 600, INK)
    body += t(852, 306, "Home & Kitchen · available PKR 120,000.00", 17, 400, MUTED)
    rows2 = [
        ("Planned total", "PKR 96,000.00", ACCENT),
        ("Actual total", "PKR 92,700.00", INK),
        ("Unallocated", "PKR 24,000.00", INK),
        ("Remaining cash", "PKR 27,300.00", OK),
        ("Explicit savings + unspent cash", "PKR 32,300.00", OK),
        ("Savings percentage", "26.92%", OK),
    ]
    y = 368
    for label, value, color in rows2:
        body += row_label(852, y, label, value, 636, color)
        y += 48
    body += t(852, 690, "Spending against available amount", 16, 600, MUTED)
    body += rect(852, 710, 636, 18, LINE_SOFT, None, 0, 9)
    body += rect(852, 710, 509, 18, ACCENT, None, 0, 9)
    body += t(852, 750, "Planned 80.00%", 15, 500, ACCENT)
    body += rect(852, 770, 636, 18, LINE_SOFT, None, 0, 9)
    body += rect(852, 770, 491, 18, INFO, None, 0, 9)
    body += t(852, 810, "Actual 77.25%", 15, 500, INFO)
    body += pill(852, 856, 300, "Savings capped at available amount", ACCENT_SOFT, ACCENT, ACCENT_SOFT, 28)
    return frame(1600, 1000, "Real service calculations",
                 "The same PKR values produced by the Python services and mirrored in the demo",
                 "06 / 10", "assets/06-sample-output.png", body)


# ---------------------------------------------------------------------------
# 07-sample-session.png
# ---------------------------------------------------------------------------

def sample_session():
    body = ""
    body += rect(80, 220, 1440, 700, TERMINAL, None, 0, 14)
    body += rect(80, 220, 1440, 52, "#1B334D", None, 0, 14)
    body += t(112, 254, "Representative CLI session", 16, 600, "#B7C7D6")
    lines = [
        "============================================================",
        "SMART LIFE PLANNER",
        "============================================================",
        "1. Pakistan Trip Planner",
        "...",
        "Select option: 1",
        "",
        "TRIP ESTIMATE",
        "Destination: Murree",
        "Feasibility: Within Budget",
        "Transportation: PKR 9,500.00",
        "Required rooms: 1",
        "Accommodation: PKR 12,000.00",
        "Food: PKR 14,400.00",
        "Activities: PKR 3,000.00",
        "Miscellaneous: PKR 1,000.00",
        "Emergency allowance: PKR 3,990.00",
        "Total estimated cost: PKR 43,890.00",
        "Cost per person: PKR 10,972.50",
        "Remaining budget: PKR 6,110.00",
        "Shortage: PKR 0.00",
    ]
    body += tb(112, 312, lines, 19, 27, 400, TERMINAL_TEXT, mono=True)
    body += t(1488, 890, "terminal output", 14, 400, "#8FA4BA", "end")
    return frame(1600, 1000, "Representative CLI session",
                 "Shared services print one estimate with Decimal-safe PKR formatting",
                 "07 / 10", "assets/07-sample-session.png", body)


# ---------------------------------------------------------------------------
# 09-testing-summary.png
# ---------------------------------------------------------------------------

def testing_summary():
    body = ""
    body += rect(80, 220, 420, 700, INK, None, 0, 14)
    body += t(300, 340, "151", 132, 700, SURFACE, "middle")
    body += t(300, 402, "passed", 40, 500, "#8EE0C9", "middle")
    body += line(140, 444, 440, 444, "#3C556D", 1)
    body += tb(140, 496, [
        "pytest · full suite",
        "tmp_path-isolated roots",
        "no real user data touched",
    ], 20, 40, 400, "#D3DEE9")
    body += rect(140, 660, 300, 12, "#2B4359", None, 0, 6)
    body += rect(140, 660, 300, 12, ACCENT, None, 0, 6)
    body += t(140, 704, "calculations · persistence · API · CLI · PDFs", 15, 400, "#AFC1D1")

    modules = [
        ("test_validators.py", "Budgets, counts, dates, months, emails"),
        ("test_trip_calculator.py", "Formula, zero nights, room boundaries"),
        ("test_feasibility_checker.py", "Exact budget, ±1 PKR, allowance"),
        ("test_itinerary.py", "One-day, zero-night, final-night wording"),
        ("test_trip_planner.py", "Persistence, preview/cancel/confirm"),
        ("test_trip_optimizer.py", "Ranking, infeasible attempts, no-solution"),
        ("test_budget_manager.py", "CRUD, savings cap, archive"),
        ("test_data_manager.py", "Corrupt JSON, safe writes, validation"),
        ("test_api.py", "Estimate isolation, gates, error mapping"),
        ("test_cli.py", "Input retries, menus, confirmations"),
        ("test_pdf_generator.py", "Content, footers, unique filenames"),
    ]
    x_positions = [540, 1060]
    for i, (name, coverage) in enumerate(modules):
        x = x_positions[i % 2]
        y = 220 + (i // 2) * 111
        body += card(x, y, 460, 98, name, (coverage,), title_size=17, body_size=14, lh=21)
    body += rect(1060, 886, 460, 34, ACCENT_SOFT, None, 0, 10)
    body += t(1290, 909, "Every module uses isolated test roots", 15, 600, ACCENT, "middle")
    return frame(1600, 1000, "Verification summary",
                 "151 passing tests across calculations, persistence, interfaces, and reports",
                 "09 / 10", "assets/09-testing-summary.png", body)


# ---------------------------------------------------------------------------
# Rasterising
# ---------------------------------------------------------------------------

def chrome_path() -> str:
    candidates = [
        os.environ.get("CHROME_PATH", ""),
        "C:/Program Files/Google/Chrome/Application/chrome.exe",
        "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
    ]
    for candidate in candidates:
        if candidate and Path(candidate).exists():
            return candidate
    found = shutil.which("chrome") or shutil.which("msedge")
    if found:
        return found
    raise SystemExit("No Chrome or Edge installation found; set CHROME_PATH.")


def rasterise(svg_text: str, width: int, height: int, out: Path) -> None:
    with tempfile.TemporaryDirectory(prefix="slp-assets-") as tmp:
        src = Path(tmp) / "image.svg"
        src.write_text(svg_text, encoding="utf-8")
        profile = Path(tmp) / "profile"
        cmd = [
            chrome_path(), "--headless", "--disable-gpu", "--no-first-run",
            "--hide-scrollbars", "--force-device-scale-factor=1",
            f"--user-data-dir={profile}",
            f"--window-size={width},{height}",
            "--virtual-time-budget=1500",
            f"--screenshot={out}",
            src.as_uri(),
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def capture_demo_preview(out: Path) -> None:
    source = DEMO.read_text(encoding="utf-8")
    scroll_script = (
        '<script>window.addEventListener("load", function () {'
        "window.scrollTo(0, 360);});</script>\n</body>"
    )
    with tempfile.TemporaryDirectory(prefix="slp-preview-") as tmp:
        page = Path(tmp) / "index.html"
        page.write_text(source.replace("</body>", scroll_script), encoding="utf-8")
        profile = Path(tmp) / "profile"
        cmd = [
            chrome_path(), "--headless", "--disable-gpu", "--no-first-run",
            "--hide-scrollbars", "--force-device-scale-factor=1",
            f"--user-data-dir={profile}",
            "--window-size=1600,1000",
            "--virtual-time-budget=2500",
            f"--screenshot={out}",
            page.as_uri(),
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def main() -> None:
    ASSETS.mkdir(parents=True, exist_ok=True)
    jobs = [
        ("00-banner.png", 1600, 620, banner),
        ("01-project-structure.png", 1600, 1000, project_structure),
        ("02-program-flow.png", 1600, 1000, program_flow),
        ("03-data-model.png", 1600, 1000, data_model),
        ("04-concepts-map.png", 1600, 1000, concepts_map),
        ("05-validation-flow.png", 1600, 1000, validation_flow),
        ("06-sample-output.png", 1600, 1000, sample_output),
        ("07-sample-session.png", 1600, 1000, sample_session),
        ("09-testing-summary.png", 1600, 1000, testing_summary),
    ]
    for name, width, height, builder in jobs:
        rasterise(builder(), width, height, ASSETS / name)
        print(f"generated {name}")
    capture_demo_preview(ASSETS / "08-demo-preview.png")
    print("generated 08-demo-preview.png")


if __name__ == "__main__":
    main()
