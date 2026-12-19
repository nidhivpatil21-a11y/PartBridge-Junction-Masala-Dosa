import io

import pytest

from app.inventory_ingestion import IngestionError, parse_inventory_file

MESSY = (b"S.No,Item Description,Part No,Qty,Make,Rate\n"
         b"1,DEEP GROOVE BEARING 6205 RUBBER SEALED,6205 2rs,12 pcs,SKF,185\n"
         b"2,v belt a42,,5,,140\n"
         b"3,junk row,,abc,,\n"
         b"4,Ball Bearing,6205-2RS,3,,\n"
         b",,,,,\n")


def test_csv_cleaning():
    r = parse_inventory_file("stock.csv", MESSY)
    assert r["summary"]["rows_imported"] == 2
    first = r["items"][0]
    assert first["part_number"] == "6205-2RS"
    assert first["quantity"] == 15  # 12 + duplicate row of 3 merged
    assert first["category"] == "Bearing"
    assert first["specifications"]["seal_type"] == "2RS"
    assert first["unit_price"] == 185
    assert any(x["row"] == 4 for x in r["rejected"])
    assert any("duplicate" in c["note"] for c in r["changes"])


def test_semicolon_csv_and_title_header_row():
    data = b"Stock list of ABC Traders\n\nName;Qty;Part Code\nOil Seal 35x52x7;40;OS-35\n"
    r = parse_inventory_file("x.csv", data)
    assert r["items"][0]["part_number"] == "OS-35"
    assert r["items"][0]["quantity"] == 40


def test_excel_numeric_part_number():
    openpyxl = pytest_importorskip()
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["Description", "Part No", "Stock"])
    ws.append(["Roller bearing", 6205.0, 7])
    buf = io.BytesIO()
    wb.save(buf)
    r = parse_inventory_file("stock.xlsx", buf.getvalue())
    assert r["items"][0]["part_number"] == "6205"
    assert r["items"][0]["quantity"] == 7


def pytest_importorskip():
    import openpyxl
    return openpyxl


def test_errors_are_clear():
    for name, data in (("a.csv", b""), ("a.pdf", b"%PDF"), ("a.docx", b"x"),
                       ("a.csv", b"foo,bar\n1,2\n"), ("a.csv", b"Name,Colour\nx,red\n")):
        try:
            parse_inventory_file(name, data)
        except IngestionError as error:
            assert str(error)
        else:
            raise AssertionError(f"{name} should have been rejected")
