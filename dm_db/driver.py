from contextlib import contextmanager
from typing import Any, Iterable

import dmPython

from .config import DMConfig


class DMDriver:
    def __init__(self, config: DMConfig):
        self.config = config
        self._conn = None

    def connect(self):
        if self._conn is None:
            self._conn = dmPython.connect(
                user=self.config.user,
                password=self.config.password,
                server=self.config.host,
                port=self.config.port,
            )
            if self.config.schema:
                with self._conn.cursor() as cur:
                    cur.execute(f"SET SCHEMA {self.config.schema}")
        return self._conn

    def close(self) -> None:
        if self._conn is not None:
            self._conn.close()
            self._conn = None

    def __enter__(self) -> "DMDriver":
        self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        if self._conn is not None:
            if exc_type is None:
                self._conn.commit()
            else:
                self._conn.rollback()
        self.close()

    def execute(self, sql: str, params: tuple[Any, ...] | None = None) -> int:
        conn = self.connect()
        with conn.cursor() as cur:
            cur.execute(sql, params or ())
            return cur.rowcount

    def executemany(self, sql: str, data: Iterable[tuple[Any, ...]]) -> int:
        conn = self.connect()
        with conn.cursor() as cur:
            cur.executemany(sql, list(data))
            return cur.rowcount

    def query_all(self, sql: str, params: tuple[Any, ...] | None = None) -> list[dict[str, Any]]:
        conn = self.connect()
        with conn.cursor() as cur:
            cur.execute(sql, params or ())
            rows = cur.fetchall()
            columns = [desc[0] for desc in cur.description]
        return [dict(zip(columns, row)) for row in rows]

    def query_one(self, sql: str, params: tuple[Any, ...] | None = None) -> dict[str, Any] | None:
        conn = self.connect()
        with conn.cursor() as cur:
            cur.execute(sql, params or ())
            row = cur.fetchone()
            if row is None:
                return None
            columns = [desc[0] for desc in cur.description]
        return dict(zip(columns, row))

    @contextmanager
    def transaction(self):
        conn = self.connect()
        try:
            yield self
            conn.commit()
        except Exception:
            conn.rollback()
            raise
