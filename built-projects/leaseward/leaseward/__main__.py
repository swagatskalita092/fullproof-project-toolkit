"""Setup from the command line: `python -m leaseward --help`."""

from __future__ import annotations

import argparse
import sys

from . import auditlog, identity, tenancy


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m leaseward")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init", help="create the tables, keeping existing data")
    user = commands.add_parser("create-user", help="create a user, or give one a new token")
    user.add_argument("tenant")
    user.add_argument("user")
    user.add_argument("--role", choices=identity.ROLES, default="member")
    check = commands.add_parser("verify", help="check one tenant's audit log")
    check.add_argument("tenant")
    args = parser.parse_args(argv)

    if args.command == "init":
        tenancy.init_schema()
        print("tables ready")
    elif args.command == "create-user":
        print(identity.create_user(args.tenant, args.user, args.role))
        print("Save this token now, it cannot be shown again.", file=sys.stderr)
    else:
        report = auditlog.verify(args.tenant)
        print(f"{'intact' if report.intact else 'NOT INTACT: ' + str(report.reason)} "
              f"({report.records} records, {report.unanchored} not anchored)")
        return 0 if report.intact else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
