"""Dispatch local ETL commands with ``python -m cli``."""

import argparse

from cli import header_cli, variant_cli
from shared import rich_cli


def main(argv: list[str] | None = None):
    parser = argparse.ArgumentParser(description="Run local genomics ETL.")
    commands = parser.add_subparsers(dest="command", required=True)
    headers = commands.add_parser(
        "headers", add_help=False, help="Parse headers and hydrate samples."
    )
    variants = commands.add_parser("variants", add_help=False, help="Parse variants.")
    for command in (headers, variants):
        command.add_argument(
            "--log-level",
            choices=rich_cli.LOG_LEVELS,
            default="INFO",
            help="Rich CLI log level (default: INFO).",
        )
    args, command_args = parser.parse_known_args(argv)
    rich_cli.set_log_level(args.log_level)
    command_args = ["--log-level", args.log_level, *command_args]

    if args.command == "headers":
        return header_cli.main(command_args)
    elif args.command == "variants":
        return variant_cli.main(command_args)
    else:
        rich_cli.error(f"Unknown command: {args.command}")


if __name__ == "__main__":
    main()
