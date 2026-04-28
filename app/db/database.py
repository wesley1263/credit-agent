from pathlib import Path

import aiosqlite

from app.schemas.models import CreditAnalysis, RunStatus

DB_PATH = Path(__file__).parent.parent.parent / "creditagent.db"


async def init_db() -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS runs (
                run_id      TEXT PRIMARY KEY,
                query       TEXT NOT NULL DEFAULT '',
                status      TEXT NOT NULL,
                created_at  TEXT NOT NULL,
                result_json TEXT,
                error       TEXT
            )
        """)
        await db.commit()


async def upsert_run(run: RunStatus) -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """
            INSERT INTO runs (run_id, query, status, created_at, result_json, error)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(run_id) DO UPDATE SET
                status      = excluded.status,
                result_json = excluded.result_json,
                error       = excluded.error
            """,
            (
                run.run_id,
                run.query,
                run.status,
                run.created_at.isoformat(),
                run.result.model_dump_json() if run.result else None,
                run.error,
            ),
        )
        await db.commit()


def _row_to_run_status(row: dict) -> RunStatus:
    result = None
    if row["result_json"]:
        result = CreditAnalysis.model_validate_json(row["result_json"])
    return RunStatus(
        run_id=row["run_id"],
        query=row["query"],
        status=row["status"],
        created_at=row["created_at"],
        result=result,
        error=row["error"],
    )


async def fetch_run(run_id: str) -> RunStatus | None:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM runs WHERE run_id = ?", (run_id,)
        ) as cur:
            row = await cur.fetchone()
            return _row_to_run_status(dict(row)) if row else None


async def fetch_all_runs(limit: int = 100) -> list[RunStatus]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM runs ORDER BY created_at DESC LIMIT ?", (limit,)
        ) as cur:
            rows = await cur.fetchall()
            return [_row_to_run_status(dict(r)) for r in rows]
