"""Formatted XLSX output. Input strings never become executable formulas."""
import os
import tempfile
from pathlib import Path

import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .core import ReportError


def export_report(tables, output):
    if not tables:
        raise ReportError("Report must contain at least one table")
    output = Path(output)
    if output.suffix.lower() != ".xlsx":
        raise ReportError("Output must end in .xlsx")
    output.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(suffix=".xlsx", dir=output.parent)
    os.close(fd)
    try:
        with open(temporary, "wb") as stream:
            with pd.ExcelWriter(stream, engine="openpyxl") as writer:
                placeholder = writer.book.create_sheet("_initial")
                for name, frame in tables.items():
                    frame.to_excel(writer, sheet_name=name, index=False)
                    if placeholder in writer.book.worksheets:
                        writer.book.remove(placeholder)
                    sheet = writer.sheets[name]
                    sheet.freeze_panes = "A2"
                    sheet.auto_filter.ref = sheet.dimensions
                    sheet.sheet_view.showGridLines = False
                    for row in sheet:
                        for cell in row:
                            if isinstance(cell.value, str):
                                cell.data_type = "s"  # '=...' is literal data, not an Excel formula.
                            cell.alignment = Alignment(vertical="top")
                    for cell in sheet[1]:
                        cell.fill = PatternFill("solid", fgColor="205A48")
                        cell.font = Font(color="FFFFFF", bold=True)
                    for i, column in enumerate(frame.columns, 1):
                        values = [str(column)] + [str(v) for v in frame.iloc[:200, i - 1]]
                        sheet.column_dimensions[get_column_letter(i)].width = min(60, max(14, max(map(len, values)) + 2))
                        for cells in sheet.iter_rows(min_row=2, min_col=i, max_col=i):
                            cell = cells[0]
                            if isinstance(cell.value, (float, int)):
                                cell.number_format = '#,##0.####'
                    sheet.row_dimensions[1].height = 25
        os.replace(temporary, output)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
