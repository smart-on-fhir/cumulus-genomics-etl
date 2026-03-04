#!/usr/bin/env python3
import os
import sys

from templates import sql_templates

sql_out = "./sql/"


def main():
    # Check if exactly 2 arguments are provided (plus script name)
    if len(sys.argv) != 3:
        print("Error: Exactly 2 arguments required")
        print(f"Usage: {sys.argv[0]} <study_name> <s3_root>")
        print(f"Example: {sys.argv[0]} my_study s3://my-bucket/data")
        sys.exit(1)
    study_name = sys.argv[1]
    s3_root = sys.argv[2]

    print(f"Creating SQL files in {sql_out}")
    os.makedirs(sql_out, exist_ok=True)
    for name, template in sql_templates.items():
        with open(f"{sql_out}{name}.sql", "w") as out:
            out.write(template.format(study_name, s3_root))
    print("Done.")


if __name__ == "__main__":
    main()
