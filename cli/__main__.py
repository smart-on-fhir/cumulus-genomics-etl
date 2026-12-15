"""Dispatch local ETL commands with ``python -m cli``."""

import argparse

from cli import (  # pylint: disable=only-importing-modules-is-allowed
    __version__,
    combined_cli,
    header_cli,
    variant_cli,
)
from shared import rich_cli


def main(argv: list[str] | None = None):
    parser = argparse.ArgumentParser(description="Run local genomics ETL.")
    parser.add_argument(
        "--version",
        action="version",
        version=f"cumulus-genomics-etl {__version__}",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    etl = commands.add_parser(
        "combined",
        add_help=False,
        help="Parse headers, hydrate samples, parse variants, and upload to Athena.",
    )
    headers = commands.add_parser(
        "headers", add_help=False, help="Parse headers and hydrate samples."
    )
    variants = commands.add_parser("variants", add_help=False, help="Parse variants.")
    for command in (etl, headers, variants):
        command.add_argument(
            "--log-level",
            choices=rich_cli.LOG_LEVELS,
            default="INFO",
            help="Rich CLI log level (default: INFO).",
        )
    args, command_args = parser.parse_known_args(argv)
    rich_cli.set_log_level(args.log_level)
    command_args = ["--log-level", args.log_level, *command_args]

    match args.command:
        case "headers":
            return header_cli.main(command_args)
        case "variants":
            return variant_cli.main(command_args)
        case "combined":
            return combined_cli.main(command_args)


if __name__ == "__main__":
    main()
