"""Build an editable Tableau workbook backed by a .hyper extract of the eight complete days.

Tableau Public only opens/saves extract-backed workbooks, so the data source is a Hyper
extract generated with the official Hyper API rather than a live CSV connection.
"""
import csv
import io
import json
import tempfile
from datetime import date, datetime, timedelta
from math import isclose
from pathlib import Path
from xml.etree import ElementTree as ET
from uuid import NAMESPACE_URL, uuid5
from zipfile import ZIP_DEFLATED, ZipFile

from tableauhyperapi import (NULLABLE, Connection, CreateMode, HyperProcess, Inserter, SqlType,
                              TableDefinition, TableName, Telemetry)

ROOT = Path(__file__).resolve().parents[1]
STEM = "KuaiSAR"
FILE = "daily_metrics.csv"
SOURCE = "每日聚合"
DS = "federated.kuaisardaily"
HYPER_DIR = "Data/Extracts"
HYPER_FILE = "daily_metrics.hyper"
HYPER_REF = f"{HYPER_DIR}/{HYPER_FILE}"
FIELDS = {
    "event_date": ("date", "日期"),
    "dau": ("integer", "每日活跃用户"),
    "search_users": ("integer", "使用搜索的活跃用户"),
    "search_clicked_sessions": ("integer", "有点击的搜索会话"),
    "search_sessions": ("integer", "搜索会话"),
    "rec_likes": ("integer", "点赞的推荐曝光"),
    "rec_events": ("integer", "推荐曝光"),
}
HYPER_TYPES = {"date": SqlType.date(), "integer": SqlType.int()}
RATIOS = {
    "search_penetration": ("搜索渗透率", "search_users", "dau", "weighted_search_penetration"),
    "search_session_ctr": ("搜索会话点击率", "search_clicked_sessions", "search_sessions", "weighted_search_session_ctr"),
    "rec_like_rate": ("推荐点赞率", "rec_likes", "rec_events", "rec_like_rate"),
}
SHEETS = {"dau": "日活跃用户", **{field: config[0] for field, config in RATIOS.items()}}
DASHBOARD = "搜索与推荐概览"
NOTE = (
    "完整日 2023-05-23 至 2023-05-30｜KuaiSAR 官方预筛选搜索与推荐双服务用户，"
    "种子 20261203 抽样 5,000 人｜描述性分析"
)


def add(parent, tag, text=None, **attributes):
    element = ET.SubElement(parent, tag, attributes)
    element.text = text
    return element


def simple_id(parent, key):
    add(parent, "simple-id", uuid="{" + str(uuid5(NAMESPACE_URL, "KuaiSAR/" + key)).upper() + "}")


def title(parent, value):
    text = add(add(add(parent, "layout-options"), "title"), "formatted-text")
    add(text, "run", value, bold="true")


def column(parent, field):
    if field in RATIOS:
        caption, numerator, denominator, _ = RATIOS[field]
        element = add(parent, "column", name=f"[{field}]", caption=caption,
                      datatype="real", role="measure", type="quantitative",
                      **{"default-format": "p0.0%"})
        formula = f"IF SUM([{denominator}]) = 0 THEN NULL ELSE SUM([{numerator}]) / SUM([{denominator}]) END"
        add(element, "calculation", **{"class": "tableau", "formula": formula})
    else:
        datatype, caption = FIELDS[field]
        role, kind = ("dimension", "ordinal") if datatype == "date" else ("measure", "quantitative")
        add(parent, "column", name=f"[{field}]", caption=caption, datatype=datatype,
            role=role, type=kind)


def build_xml():
    # Real Tableau 2026.x clients save TWB XML in the stable 18.1 document format
    # (version='18.1'), not '26.x'; declaring 26.2 opts into the newest internal
    # schema which requires elements like worksheet-number that legacy files omit.
    workbook = ET.Element("workbook", {"version": "18.1", "original-version": "18.1",
                                      "source-platform": "win", "locale": "zh_CN",
                                      "source-build": "2026.3.1 (20263.26.1026.1204)"})
    # The manifest lists format features the file relies on. Only flag names Tableau
    # knows are allowed; these two cover the simple-id elements written below.
    manifest = add(workbook, "document-format-change-manifest")
    add(manifest, "SheetIdentifierTracking")
    add(manifest, "WindowsPersistSimpleIdentifiers")
    source = add(add(workbook, "datasources"), "datasource", name=DS, caption=SOURCE,
                 version="18.1", inline="true")
    # Extract-backed source: the path is relative to the .twb, so the same reference
    # works inside the .twbx package and next to the standalone .twb in portfolio/.
    extract = add(source, "connection", **{"class": "hyper"}, dbname=HYPER_REF,
                  schema="Extract", tablename="Extract")
    relation = add(extract, "relation", name="Extract", table="[Extract].[Extract]", type="table")
    columns = add(relation, "columns")
    for ordinal, (field, (datatype, _)) in enumerate(FIELDS.items()):
        add(columns, "column", name=field, datatype=datatype, ordinal=str(ordinal))
    for field in (*FIELDS, *RATIOS):
        column(source, field)

    worksheets = add(workbook, "worksheets")
    for metric, label in SHEETS.items():
        sheet = add(worksheets, "worksheet", name=label)
        title(sheet, label)
        table = add(sheet, "table")
        view = add(table, "view")
        add(add(view, "datasources"), "datasource", name=DS, caption=SOURCE)
        dependencies = add(view, "datasource-dependencies", datasource=DS)
        fields = ["event_date", metric]
        if metric in RATIOS:
            fields.extend(RATIOS[metric][1:3])
        for field in fields:
            column(dependencies, field)
        measure = f"[{'usr' if metric in RATIOS else 'sum'}:{metric}:qk]"
        date_axis = "[none:event_date:ok]"
        add(dependencies, "column-instance", column="[event_date]", derivation="None",
            name=date_axis, pivot="key", type="ordinal")
        add(dependencies, "column-instance", column=f"[{metric}]",
            derivation="User" if metric in RATIOS else "Sum", name=measure,
            pivot="key", type="quantitative")
        add(view, "aggregation", value="true")
        style = add(table, "style")
        if metric in RATIOS:
            add(add(style, "style-rule", element="axis"), "format",
                attr="text-format", field=f"[{DS}].{measure}", scope="rows", value="p0.0%")
        pane = add(add(table, "panes"), "pane", **{"selection-relaxation-option": "selection-relaxation-allow"})
        add(add(pane, "view"), "breakdown", value="auto")
        add(pane, "mark", **{"class": "Line"})
        add(table, "rows", f"[{DS}].{measure}")
        add(table, "cols", f"[{DS}].{date_axis}")
        simple_id(sheet, label)

    dashboard = add(add(workbook, "dashboards"), "dashboard", name=DASHBOARD)
    add(dashboard, "style")
    add(dashboard, "size", **{"maxheight": "760", "maxwidth": "1200",
                              "minheight": "760", "minwidth": "1200", "sizing-mode": "fixed"})
    zones = add(dashboard, "zones")
    layout = add(zones, "zone", id="1", x="0", y="0", w="100000", h="100000",
                 **{"type-v2": "layout-basic"})
    flow = add(layout, "zone", id="2", x="0", y="0", w="100000", h="100000", param="vert",
               **{"type-v2": "layout-flow"})
    heading = add(flow, "zone", id="3", x="0", y="0", w="100000", h="12000",
                  **{"type-v2": "text", "fixed-size": "91", "is-fixed": "true"})
    formatted = add(heading, "formatted-text")
    add(formatted, "run", DASHBOARD + "\n", bold="true", fontsize="19", fontcolor="#163044")
    add(formatted, "run", NOTE, fontsize="10", fontcolor="#42586A")
    labels = list(SHEETS.values())
    for row_id, y in enumerate((12000, 56000)):
        row = add(flow, "zone", id=str(4 + row_id * 3), x="0", y=str(y), w="100000", h="44000",
                  param="horz", **{"type-v2": "layout-flow"})
        for index, label in enumerate(labels[row_id * 2:row_id * 2 + 2]):
            add(row, "zone", id=str(5 + row_id * 3 + index), name=label,
                x=str(index * 50000), y=str(y), w="50000", h="44000", **{"show-title": "true"})

    simple_id(dashboard, DASHBOARD)
    windows = add(workbook, "windows", **{"source-height": "30"})
    window = add(windows, "window", name=DASHBOARD, maximized="true", **{"class": "dashboard"})
    viewpoints = add(window, "viewpoints")
    for label in labels:
        add(add(viewpoints, "viewpoint", name=label), "zoom", type="entire-view")
    add(window, "active", id="5")
    simple_id(window, DASHBOARD)
    for label in labels:
        window = add(windows, "window", name=label, **{"class": "worksheet"})
        add(window, "cards")
        add(add(window, "viewpoint"), "zoom", type="entire-view")
        simple_id(window, label)
    ET.indent(workbook)
    return ET.tostring(workbook, encoding="utf-8", xml_declaration=True)


def main():
    processed = ROOT / "data" / "processed"
    with (processed / FILE).open(encoding="utf-8", newline="") as source:
        rows = [{field: row[field] for field in FIELDS} for row in csv.DictReader(source)
                if row["is_complete_day"].lower() == "true"]
    output = ROOT / "portfolio"
    output.mkdir(exist_ok=True)
    # Readable CSV copy of the reduced table (reference only; the workbook reads the extract).
    csv_dir = output / "Data" / "KuaiSAR"
    csv_dir.mkdir(parents=True, exist_ok=True)
    csv_buffer = io.StringIO(newline="")
    writer = csv.DictWriter(csv_buffer, fieldnames=list(FIELDS))
    writer.writeheader()
    writer.writerows(rows)
    (csv_dir / FILE).write_bytes(csv_buffer.getvalue().encode("utf-8"))

    # The extract lives at the same relative path as referenced by the .twb, so the
    # standalone .twb and the packaged .twbx share one reference.
    hyper_path = output / Path(HYPER_REF)
    hyper_path.parent.mkdir(parents=True, exist_ok=True)
    build_hyper(hyper_path, rows)

    xml = build_xml()
    (output / f"{STEM}.twb").write_bytes(xml)
    with ZipFile(output / f"{STEM}.twbx", "w", ZIP_DEFLATED) as package:
        package.writestr(f"{STEM}.twb", xml)
        package.write(hyper_path, HYPER_REF)

    with ZipFile(output / f"{STEM}.twbx") as package:
        assert package.testzip() is None
        assert package.namelist() == [f"{STEM}.twb", HYPER_REF]
        tree = ET.fromstring(package.read(f"{STEM}.twb"))
        connection = tree.find("./datasources/datasource/connection")
        assert connection.get("class") == "hyper" and connection.get("dbname") == HYPER_REF
        assert package.read(HYPER_REF) == hyper_path.read_bytes()
    data = read_hyper(hyper_path)
    assert tuple(data[0]) == tuple(FIELDS)
    assert [row["event_date"] for row in data] == [
        (date(2023, 5, 23) + timedelta(days=day)).isoformat() for day in range(8)
    ]
    for original in rows:
        assert {k: int(v) for k, v in original.items() if k != "event_date"} == {
            k: int(v) for k, v in data[[r["event_date"] for r in data].index(original["event_date"])].items()
            if k != "event_date"}
    summary = json.loads((processed / "summary.json").read_text(encoding="utf-8"))
    for field, (_, numerator, denominator, key) in RATIOS.items():
        calc = tree.find(f"./datasources/datasource/column[@name='[{field}]']/calculation")
        assert f"SUM([{numerator}]) / SUM([{denominator}])" in calc.get("formula")
        rate = sum(int(row[numerator]) for row in data) / sum(int(row[denominator]) for row in data)
        assert isclose(rate, summary[key], rel_tol=1e-12)
    sheets = tree.findall("./worksheets/worksheet")
    zones = tree.findall("./dashboards/dashboard/zones//zone[@name]")
    assert {sheet.get("name") for sheet in sheets} == {zone.get("name") for zone in zones} == set(SHEETS.values())
    for sheet in sheets:
        instances = {element.get("name") for element in sheet.findall(".//column-instance")}
        for axis in ("rows", "cols"):
            assert sheet.findtext(f"./table/{axis}").split(".", 2)[-1] in instances
    print("Verified extract-backed package, eight complete dates, four sheets and three weighted ratios.")


def build_hyper(path, rows):
    table = TableDefinition(TableName("Extract", "Extract"))
    for field, (datatype, _) in FIELDS.items():
        table.add_column(field, HYPER_TYPES[datatype], NULLABLE)
    # Keep the hyperd log out of the repository; it records local paths.
    log_dir = tempfile.mkdtemp(prefix="kuaisar-hyper-")
    with HyperProcess(telemetry=Telemetry.DO_NOT_SEND_USAGE_DATA_TO_TABLEAU,
                       parameters={"log_dir": log_dir}) as process:
        with Connection(process.endpoint, str(path), CreateMode.CREATE_AND_REPLACE) as connection:
            connection.catalog.create_schema(table.table_name.schema_name)
            connection.catalog.create_table(table)
            with Inserter(connection, table) as inserter:
                for row in rows:
                    inserter.add_row([
                        datetime.strptime(row[field], "%Y-%m-%d").date() if field == "event_date" else int(row[field])
                        for field in FIELDS
                    ])
                inserter.execute()  # close() alone discards buffered rows
            assert connection.execute_scalar_query(f"SELECT COUNT(*) FROM {TableName('Extract', 'Extract')}") == len(rows)


def read_hyper(path):
    # Keep the hyperd log out of the repository; it records local paths.
    log_dir = tempfile.mkdtemp(prefix="kuaisar-hyper-")
    with HyperProcess(telemetry=Telemetry.DO_NOT_SEND_USAGE_DATA_TO_TABLEAU,
                       parameters={"log_dir": log_dir}) as process:
        with Connection(process.endpoint, str(path)) as connection:
            rows = connection.execute_list_query(
                f"SELECT {', '.join(FIELDS)} FROM {TableName('Extract', 'Extract')} ORDER BY event_date"
            )
    return [{field: value if isinstance(value, str) else
             f"{value.year:04d}-{value.month:02d}-{value.day:02d}" if hasattr(value, "year") else value
             for field, value in zip(FIELDS, row)} for row in rows]


if __name__ == "__main__":
    main()




