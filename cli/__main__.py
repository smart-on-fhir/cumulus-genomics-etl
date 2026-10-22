"""Dispatch local ETL commands with ``python -m cli``."""

import argparse


def main(argv: list[str] | None = None):
    parser = argparse.ArgumentParser(description="Run local genomics ETL.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser(
        "headers", add_help=False, help="Parse headers and hydrate samples."
    )
    commands.add_parser("variants", add_help=False, help="Parse variants.")
    args, command_args = parser.parse_known_args(argv)

    if args.command == "headers":
        from cli import header_cli

        return header_cli.main(command_args)

    from cli import variant_cli

    return variant_cli.main(command_args)


if __name__ == "__main__":
    main()
