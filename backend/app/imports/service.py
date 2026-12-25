from pathlib import Path
import pandas as pd
import pdfplumber


def parse_import_file(file_path: Path, extension: str) -> dict:

    if extension == ".xlsx":
        sheets = pd.read_excel(
            file_path,
            sheet_name=None,
            dtype=str,
        )

        tables = []

        for sheet_name, dataframe in sheets.items():
            dataframe = dataframe.fillna("")

            tables.append({
                "name": str(sheet_name),
                "columns": [str(column) for column in dataframe.columns],
                "rows": dataframe.to_dict(orient="records"),
                "row_count": len(dataframe),
            })

        return {
            "format": "xlsx",
            "tables": tables,
        }

    if extension == ".csv":
        try:
            dataframe = pd.read_csv(
                file_path,
                sep=None,
                engine="python",
                dtype=str,
                encoding="utf-8-sig",
                keep_default_na=False,
            )
        except UnicodeDecodeError:
            dataframe = pd.read_csv(
                file_path,
                sep=None,
                engine="python",
                dtype=str,
                encoding="cp1252",
                keep_default_na=False,
            )

        dataframe = dataframe.fillna("")

        return {
            "format": "csv",
            "tables": [{
                "name": "CSV",
                "columns": [str(column) for column in dataframe.columns],
                "rows": dataframe.to_dict(orient="records"),
                "row_count": len(dataframe),
            }],
        }

    if extension == ".pdf":
        tables = []
        pages_without_tables = []

        with pdfplumber.open(file_path) as pdf:
            for page_number, page in enumerate(pdf.pages, start=1):
                extracted_tables = page.extract_tables()

                if extracted_tables:
                    for table_number, table in enumerate(
                        extracted_tables, start=1
                    ):
                        if not table:
                            continue

                        headers = [
                            str(value) if value is not None
                            else f"column_{index + 1}"
                            for index, value in enumerate(table[0])
                        ]

                        rows = []

                        for row in table[1:]:
                            if row is None:
                                continue

                            values = list(row)

                            if len(values) < len(headers):
                                values.extend(
                                    [""] * (len(headers) - len(values))
                                )

                            rows.append({
                                headers[index]: (
                                    str(values[index])
                                    if values[index] is not None else ""
                                )
                                for index in range(len(headers))
                            })

                        tables.append({
                            "name": f"Page {page_number}, table {table_number}",
                            "columns": headers,
                            "rows": rows,
                            "row_count": len(rows),
                        })

                else:
                    pages_without_tables.append({
                        "page": page_number,
                        "text": page.extract_text() or "",
                    })

        return {
            "format": "pdf",
            "tables": tables,
            "pages_without_tables": pages_without_tables,
        }

    raise ValueError("Unsupported file format")

