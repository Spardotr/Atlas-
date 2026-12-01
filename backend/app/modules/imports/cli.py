"""Command-line import for operators: python -m app.modules.imports.cli fichas.csv"""

from __future__ import annotations

import sys
from pathlib import Path

from app.config import Config
from app.container import build_container
from app.shared.clock import SystemClock
from app.shared.db import PooledDatabase
from app.shared.errors import ValidationFailed


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print("Uso: python -m app.modules.imports.cli archivo.csv", file=sys.stderr)
        return 2
    config = Config.from_env()
    db = PooledDatabase(config.database_url, min_size=1, max_size=1)
    try:
        services = build_container(config, db, SystemClock())
        result = services.imports.import_csv(None, Path(argv[0]).read_bytes())
    except ValidationFailed as error:
        print(error.message, file=sys.stderr)
        for detail in error.details or []:
            print(f"  línea {detail['line']} · {detail['field']}: {detail['message']}", file=sys.stderr)
        return 1
    finally:
        db.close()
    print(f"{result['total']} fichas: {result['created']} nuevas, {result['updated']} actualizadas, {result['unchanged']} sin cambios")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
