from __future__ import annotations
from dataclasses import dataclass

import pandas as pd

class ColumnMappingError(ValueError):
    pass

@dataclass(frozen=True)
class MappingResult:
    dataframe: pd.DataFrame
    db_columns: list[str]

def apply_column_mapping(
    df: pd.DataFrame,
    column_mapping: dict[str, str],
    required_db_columns: list[str] | None = None,
    keep_only_mapped: bool = True,
) -> MappingResult:
    if df.empty:
        raise ColumnMappingError("DataFrame 为空，无法执行列映射。")
    if not column_mapping:
        raise ColumnMappingError("column_mapping 为空，请提供 df列名 -> DB列名 映射。")

    missing_df_cols = [src for src in column_mapping.keys() if src not in df.columns]
    if missing_df_cols:
        raise ColumnMappingError(f"DataFrame 缺少映射源列: {missing_df_cols}")

    db_cols = list(column_mapping.values())
    if len(set(db_cols)) != len(db_cols):
        raise ColumnMappingError("目标 DB 列名存在重复，请检查 column_mapping。")

    mapped_df = df.rename(columns=column_mapping).copy()
    if keep_only_mapped:
        mapped_df = mapped_df[db_cols]

    if required_db_columns:
        missing_required = [col for col in required_db_columns if col not in mapped_df.columns]
        if missing_required:
            raise ColumnMappingError(f"映射后缺少必填 DB 列: {missing_required}")
        mapped_df = mapped_df[required_db_columns]
        db_cols = required_db_columns

    return MappingResult(dataframe=mapped_df, db_columns=db_cols)
