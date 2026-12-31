#!/usr/bin/env python3
"""Translate the observed Yugabyte secondary-index DDL in a PostgreSQL plain dump."""

import re
import sys


LSM_INDEX = re.compile(
    rb'^CREATE (?:UNIQUE )?INDEX \S+ ON keycloak\.\S+ USING lsm '
    rb'\(([A-Za-z_][A-Za-z_0-9]*|"[^"]+") HASH(?=[,)])'
)
COPY_START = re.compile(rb"^COPY keycloak\..* FROM stdin;$")


def convert(source, output):
    in_copy = False
    complete = False
    index_count = 0
    for line in source:
        statement = line.rstrip(b"\n")
        if in_copy:
            if statement == b"\\.":
                in_copy = False
        elif COPY_START.match(statement):
            in_copy = True
        elif b" USING lsm " in line:
            match = LSM_INDEX.match(line)
            if not match or not statement.endswith(b";"):
                raise ValueError("Unsupported Yugabyte index definition")
            prefix = match[0].replace(b" USING lsm ", b" USING btree ", 1)
            line = prefix.removesuffix(b" HASH") + line[match.end():]
            if b" HASH" in line:
                raise ValueError("More than one Yugabyte hash index column")
            index_count += 1
        elif b" HASH" in line and (b"PRIMARY KEY" in line or b"UNIQUE" in line):
            raise ValueError("Unsupported Yugabyte key constraint")
        elif b" SPLIT INTO " in line or b" TABLEGROUP " in line:
            raise ValueError("Unsupported Yugabyte storage clause")
        elif statement == b"-- PostgreSQL database dump complete":
            complete = True
        output.write(line)

    if in_copy or not complete:
        raise ValueError("Source dump did not reach its completion marker")
    return index_count


if __name__ == "__main__":
    try:
        count = convert(sys.stdin.buffer, sys.stdout.buffer)
    except ValueError as error:
        sys.exit(str(error))
    print(f"Translated {count} Yugabyte indexes", file=sys.stderr)
