"""Smart Life Planner entry point: CLI by default, local web UI with --web."""

import argparse

from app import create_app
from cli.menu import CommandLineInterface
from services.smart_life_planner import SmartLifePlanner


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Smart Life Planner")
    parser.add_argument("--web", action="store_true", help="Start the local browser interface")
    parser.add_argument("--host", default=None, help="Web host (default: from app_settings.json)")
    parser.add_argument("--port", type=int, default=None, help="Web port (default: from settings)")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    planner = SmartLifePlanner.from_environment()
    if not args.web:
        CommandLineInterface(planner).run()
        return 0

    settings = planner.settings.get("web", {})
    host = args.host or settings.get("host", "127.0.0.1")
    port = args.port or int(settings.get("port", 5000))
    print(f"Smart Life Planner web UI: http://{host}:{port}")
    create_app(planner).run(host=host, port=port, debug=False, use_reloader=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
