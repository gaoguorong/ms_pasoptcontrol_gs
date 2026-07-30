from typing import Any
import re

import pandas as pd

from .driver import DMDriver
from .mapping import MappingResult, apply_column_mapping


def _safe_identifier(name: str, prefix: str) -> str:
    txt = re.sub(r"[^0-9A-Za-z_]", "_", name)
    if not txt:
        txt = prefix
    if txt[0].isdigit():
        txt = f"{prefix}_{txt}"
    return txt.upper()


class DMCrud:
    def __init__(self, driver: DMDriver):
        self.driver = driver

    def create_table_from_dataframe(
        self,
        table_name: str,
        df: pd.DataFrame,
        primary_key: str | None = None,
        varchar_size: int = 500,
    ) -> dict[str, str]:
        safe_table = _safe_identifier(table_name, "T")
        col_map: dict[str, str] = {}
        ddl_cols: list[str] = []

        for idx, col in enumerate(df.columns, start=1):
            safe_col = _safe_identifier(str(col), f"C{idx:03d}")
            while safe_col in col_map.values():
                safe_col = f"{safe_col}_{idx}"
            col_map[str(col)] = safe_col
            ddl_cols.append(f"{safe_col} VARCHAR({varchar_size})")

        if primary_key and primary_key in col_map:
            ddl_cols.append(f"PRIMARY KEY ({col_map[primary_key]})")

        ddl = f"CREATE TABLE {safe_table} ({', '.join(ddl_cols)})"
        self.driver.execute(ddl)
        return col_map

    def drop_table_if_exists(self, table_name: str) -> None:
        safe_table = _safe_identifier(table_name, "T")
        try:
            self.driver.execute(f"DROP TABLE {safe_table}")
        except Exception:
            pass

    def insert_dataframe(
        self,
        table_name: str,
        df: pd.DataFrame,
        col_map: dict[str, str] | None = None,
    ) -> int:
        safe_table = _safe_identifier(table_name, "T")
        mapping = col_map or {str(c): _safe_identifier(str(c), "C") for c in df.columns}

        db_cols = [mapping[str(c)] for c in df.columns]
        placeholders = ", ".join(["?"] * len(db_cols))
        insert_sql = f"INSERT INTO {safe_table} ({', '.join(db_cols)}) VALUES ({placeholders})"
        records = [tuple("" if pd.isna(v) else str(v) for v in row) for row in df.itertuples(index=False, name=None)]
        return self.driver.executemany(insert_sql, records)

    @staticmethod
    def _quote_identifier(identifier: str) -> str:
        # 支持用户提供的中文/大小写/特殊字符列名
        return '"' + str(identifier).replace('"', '""') + '"'

    def insert_dataframe_to_existing_table(
        self,
        table_name: str,
        df: pd.DataFrame,
        column_mapping: dict[str, str],
        required_db_columns: list[str] | None = None,
    ) -> int:
        mapped: MappingResult = apply_column_mapping(
            df=df,
            column_mapping=column_mapping,
            required_db_columns=required_db_columns,
            keep_only_mapped=True,
        )

        quoted_table = self._quote_identifier(table_name)
        quoted_cols = [self._quote_identifier(col) for col in mapped.db_columns]
        placeholders = ", ".join(["?"] * len(quoted_cols))
        sql = f"INSERT INTO {quoted_table} ({', '.join(quoted_cols)}) VALUES ({placeholders})"

        records = [
            tuple("" if pd.isna(v) else str(v) for v in row)
            for row in mapped.dataframe.itertuples(index=False, name=None)
        ]
        return self.driver.executemany(sql, records)

    def update_column_where_equals_and_in(
        self,
        table_name: str,
        *,
        set_column: str,
        set_value: str | int,
        equals: dict[str, str],
        in_column: str,
        in_values: tuple[str, ...] | list[str],
    ) -> int:
        """
        UPDATE "table" SET "set_column"=? WHERE "k1"=? AND ... AND "in_column" IN (?,?,...)
        表名、列名均双引号，适用于达梦等已存在表（与 insert_dataframe_to_existing_table 一致）。
        """
        name_list = list(in_values)
        if not name_list:
            return 0
        qt = self._quote_identifier(table_name)
        q_set = self._quote_identifier(set_column)
        q_in = self._quote_identifier(in_column)
        eq_parts = [f"{self._quote_identifier(k)} = ?" for k in equals]
        ph = ", ".join(["?"] * len(name_list))
        where_sql = " AND ".join(eq_parts + [f"{q_in} IN ({ph})"])
        sql = f"UPDATE {qt} SET {q_set} = ? WHERE {where_sql}"
        params: list[Any] = [str(set_value), *[equals[k] for k in equals], *name_list]
        return self.driver.execute(sql, tuple(params))

    def read(
        self,
        table_name: str,
        limit: int = 100,
        where_sql: str | None = None,
        params: tuple[Any, ...] | None = None,
    ) -> list[dict[str, Any]]:
        safe_table = _safe_identifier(table_name, "T")
        sql = f"SELECT * FROM {safe_table}"
        if where_sql:
            sql += f" WHERE {where_sql}"
        sql += f" FETCH FIRST {limit} ROWS ONLY"
        return self.driver.query_all(sql, params)

    def update_by_pk(
        self,
        table_name: str,
        pk_col: str,
        pk_value: Any,
        updates: dict[str, Any],
    ) -> int:
        safe_table = _safe_identifier(table_name, "T")
        safe_pk = _safe_identifier(pk_col, "C")
        set_parts: list[str] = []
        values: list[Any] = []
        for col, val in updates.items():
            safe_col = _safe_identifier(col, "C")
            set_parts.append(f"{safe_col} = ?")
            values.append("" if val is None else str(val))
        values.append("" if pk_value is None else str(pk_value))
        sql = f"UPDATE {safe_table} SET {', '.join(set_parts)} WHERE {safe_pk} = ?"
        return self.driver.execute(sql, tuple(values))

    def delete_by_pk(self, table_name: str, pk_col: str, pk_value: Any) -> int:
        safe_table = _safe_identifier(table_name, "T")
        safe_pk = _safe_identifier(pk_col, "C")
        sql = f"DELETE FROM {safe_table} WHERE {safe_pk} = ?"
        return self.driver.execute(sql, ("" if pk_value is None else str(pk_value),))
