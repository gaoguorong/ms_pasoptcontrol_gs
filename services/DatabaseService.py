import csv
import io
import os
from datetime import datetime

from fastapi import HTTPException
from fastapi.responses import StreamingResponse

from dm_db import DMConfig, DMDriver


class DatabaseService:
    def __init__(self, config: DMConfig | None = None):
        self.config = config or DMConfig.from_env()
        self.driver = DMDriver(self.config)

    def _query_table(self, table_name: str) -> tuple[list[str], list[tuple]]:
        conn = self.driver.connect()
        with conn.cursor() as cur:
            cur.execute(f'SELECT * FROM "{table_name}"')
            rows = cur.fetchall()
            columns = [desc[0] for desc in cur.description]
        return columns, rows

    def export_table_to_csv(self, table_name: str) -> StreamingResponse:
        try:
            columns, rows = self._query_table(table_name)

            buffer = io.StringIO()
            writer = csv.writer(buffer)
            writer.writerow(columns)
            writer.writerows(rows)
            buffer.seek(0)

            filename = f"{table_name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
            return StreamingResponse(
                buffer,
                media_type="text/csv; charset=utf-8-sig",
                headers={
                    "Content-Disposition": f"attachment; filename=\"{filename}\"",
                },
            )
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"导出表 {table_name} 失败: {str(e)}")

    def export_table_to_excel(self, table_name: str) -> StreamingResponse:
        try:
            from openpyxl import Workbook
        except ImportError:
            raise HTTPException(status_code=500, detail="缺少 openpyxl 依赖，请先 pip install openpyxl")

        try:
            columns, rows = self._query_table(table_name)

            wb = Workbook()
            ws = wb.active
            ws.title = table_name[:31]

            ws.append(columns)
            for row in rows:
                ws.append([str(cell) if cell is not None else "" for cell in row])

            buffer = io.BytesIO()
            wb.save(buffer)
            buffer.seek(0)

            filename = f"{table_name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
            return StreamingResponse(
                buffer,
                media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                headers={
                    "Content-Disposition": f"attachment; filename=\"{filename}\"",
                },
            )
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"导出表 {table_name} 为Excel失败: {str(e)}")

    def export_las_balance_form(self, fmt: str = "csv") -> StreamingResponse:
        if fmt == "excel":
            return self.export_table_to_excel("LAS_BALANCE_FORM")
        return self.export_table_to_csv("LAS_BALANCE_FORM")