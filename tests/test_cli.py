"""CLI input helpers, menu navigation, and entry-point tests."""

import builtins

import pytest

import main as entrypoint
from cli.input_helpers import (
    confirm,
    prompt_choice,
    prompt_integer,
    prompt_money,
    prompt_text,
    prompt_validated,
)
from cli.menu import CommandLineInterface
from utils.errors import ValidationError
from utils.validators import validate_month


def feed(monkeypatch, values):
    """Replace builtins.input with a scripted sequence of answers."""
    answers = iter(values)

    def fake_input(prompt=""):
        return next(answers)

    monkeypatch.setattr(builtins, "input", fake_input)


def test_prompt_text_requires_nonblank_value_and_trims_whitespace(monkeypatch):
    feed(monkeypatch, ["", "   ", "  Lahore  "])
    assert prompt_text("City") == "Lahore"


def test_prompt_text_allows_blank_when_requested(monkeypatch):
    feed(monkeypatch, ["  "])
    assert prompt_text("Optional", allow_blank=True) == ""


def test_prompt_text_exits_on_eof(monkeypatch):
    def eof_input(prompt=""):
        raise EOFError

    monkeypatch.setattr(builtins, "input", eof_input)
    with pytest.raises(SystemExit):
        prompt_text("City")


def test_prompt_integer_retries_until_valid(monkeypatch, capsys):
    feed(monkeypatch, ["abc", "0", "3"])
    assert prompt_integer("Travellers", min_value=1, max_value=5) == 3
    output = capsys.readouterr().out
    assert "valid number" in output or "at least" in output


def test_prompt_money_rejects_zero_and_accepts_decimal(monkeypatch):
    feed(monkeypatch, ["0", "-50", "1234.50"])
    assert str(prompt_money("Amount")) == "1234.50"


def test_prompt_money_allows_zero_when_requested(monkeypatch):
    feed(monkeypatch, ["0"])
    assert prompt_money("Amount", positive=False, allow_zero=True) == 0


def test_prompt_choice_accepts_number_and_exact_value(monkeypatch):
    feed(monkeypatch, ["2"])
    assert prompt_choice("Type", ["Budget", "Standard"]) == "Standard"
    feed(monkeypatch, ["Premium"])
    assert prompt_choice("Type", ["Budget", "Premium"]) == "Premium"


def test_prompt_choice_retries_on_invalid_answer(monkeypatch, capsys):
    feed(monkeypatch, ["9", "1"])
    assert prompt_choice("Type", ["Budget"]) == "Budget"
    assert "Invalid choice" in capsys.readouterr().out


def test_prompt_validated_retries_until_valid(monkeypatch):
    feed(monkeypatch, ["2026-1", "2026-11"])
    assert prompt_validated("Month", validate_month) == "2026-11"


@pytest.mark.parametrize(
    "answers,expected",
    [
        (["y"], True),
        (["NO"], False),
        ([""], False),
    ],
)
def test_confirm_answers(monkeypatch, answers, expected):
    feed(monkeypatch, answers)
    assert confirm("Proceed?") is expected


def test_confirm_blank_uses_default_true(monkeypatch):
    feed(monkeypatch, [""])
    assert confirm("Proceed?", default=True) is True


def test_main_menu_invalid_option_and_exit(planner, monkeypatch, capsys):
    feed(monkeypatch, ["9", "4", "5"])
    CommandLineInterface(planner).run()
    output = capsys.readouterr().out
    assert "Invalid menu option" in output
    assert "DEVELOPER INFORMATION" in output
    assert "Goodbye!" in output


def test_trip_submenu_invalid_option_and_back(planner, monkeypatch, capsys):
    feed(monkeypatch, ["1", "99", "8", "5"])
    CommandLineInterface(planner).run()
    output = capsys.readouterr().out
    assert "Invalid option. Choose 1-8." in output
    assert "Goodbye!" in output


def test_budget_submenu_invalid_option_and_back(planner, monkeypatch, capsys):
    feed(monkeypatch, ["2", "99", "14", "5"])
    CommandLineInterface(planner).run()
    output = capsys.readouterr().out
    assert "Invalid option. Choose 1-14." in output
    assert "Goodbye!" in output


def test_reports_menu_empty_state_and_back(planner, monkeypatch, capsys):
    feed(monkeypatch, ["3", "2", "5"])
    CommandLineInterface(planner).run()
    output = capsys.readouterr().out
    assert "No reports generated yet." in output
    assert "Goodbye!" in output


def test_cli_errors_are_displayed_without_crashing(planner, monkeypatch, capsys):
    def broken_developer():
        raise ValidationError("developer config missing")

    monkeypatch.setattr(planner, "developer", broken_developer)
    feed(monkeypatch, ["4", "5"])
    CommandLineInterface(planner).run()
    assert "Error: developer config missing" in capsys.readouterr().out


def test_main_cli_does_not_start_web_server(monkeypatch):
    started = []

    class FakeCLI:
        def __init__(self, planner):
            started.append("cli")

        def run(self):
            started.append("run")

    def unexpected_app(*args, **kwargs):
        raise AssertionError("Web server must not start in CLI mode")

    monkeypatch.setattr(entrypoint, "CommandLineInterface", FakeCLI)
    monkeypatch.setattr(entrypoint, "create_app", unexpected_app)
    assert entrypoint.main([]) == 0
    assert started == ["cli", "run"]


def test_main_web_mode_uses_configured_host_and_port(planner, monkeypatch):
    calls = []

    class FakeApp:
        def run(self, **kwargs):
            calls.append(kwargs)

    def fake_create_app(planner_arg):
        calls.append(("app", planner_arg))
        return FakeApp()

    monkeypatch.setattr(entrypoint, "SmartLifePlanner", type("FakePlanner", (), {"from_environment": staticmethod(lambda: planner)}))
    monkeypatch.setattr(entrypoint, "create_app", fake_create_app)
    assert entrypoint.main(["--web"]) == 0
    assert calls[-1] == {
        "host": "127.0.0.1",
        "port": 5000,
        "debug": False,
        "use_reloader": False,
    }


def test_main_web_mode_honours_cli_overrides(planner, monkeypatch):
    calls = []

    class FakeApp:
        def run(self, **kwargs):
            calls.append(kwargs)

    monkeypatch.setattr(entrypoint, "SmartLifePlanner", type("FakePlanner", (), {"from_environment": staticmethod(lambda: planner)}))
    monkeypatch.setattr(entrypoint, "create_app", lambda planner_arg: FakeApp())
    assert entrypoint.main(["--web", "--host", "localhost", "--port", "8080"]) == 0
    assert calls[0]["host"] == "localhost"
    assert calls[0]["port"] == 8080


def test_cli_budget_pdf_decline_keeps_budget_draft(planner, saved_budget, monkeypatch, capsys):
    feed(monkeypatch, ["2", "2", saved_budget["id"], "11", "n", "14", "5"])
    CommandLineInterface(planner).run()
    output = capsys.readouterr().out
    assert "Budget not confirmed; PDF not generated." in output
    assert planner.get_budget(saved_budget["id"])["status"] == "draft"
    assert planner.list_reports() == []


def test_cli_budget_delete_requires_confirmation(planner, saved_budget, monkeypatch, capsys):
    feed(monkeypatch, ["2", "2", saved_budget["id"], "13", "n", "14", "5"])
    CommandLineInterface(planner).run()
    assert "Budget deleted." not in capsys.readouterr().out
    assert planner.get_budget(saved_budget["id"]) is not None


def test_cli_report_path_is_absolute(planner, saved_trip, monkeypatch, capsys):
    report = planner.generate_trip_report(saved_trip["id"])
    expected = planner.report_download_path(report["id"])
    feed(monkeypatch, ["3", "1", report["id"], "n", "2", "5"])
    CommandLineInterface(planner).run()
    assert f"Report path: {expected}" in capsys.readouterr().out
