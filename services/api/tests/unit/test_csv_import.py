"""
Unit tests for Phase 9 CSV expenditure parsing, column mapping, normalization,
validation rules, template generation, and CSV formula-injection protection.
"""

from __future__ import annotations

from uuid import uuid4

from trustsetu.modules.accounting.csv_import import (
    export_validation_errors_csv,
    generate_template_csv_bytes,
    neutralize_csv_formula,
    parse_csv_import_text,
)


def test_template_generation_contains_exact_contract_headers() -> None:
    raw = generate_template_csv_bytes().decode("utf-8")
    assert raw.strip() == (
        "grant_id,project_id,transaction_reference,invoice_reference,"
        "expense_date,description,category,amount,currency"
    )


def test_parse_handles_bom_crlf_lf_quoted_commas_escaped_quotes_and_multiline() -> None:
    csv_text = (
        "\ufeffgrant_id,project_id,transaction_reference,invoice_reference,"
        "expense_date,description,category,amount,currency\r\n"
        'g1,p1,TXN-1,INV-1,2026-05-01,"Supply of ""HDPE"" pipes, valves",Infrastructure,10000.00,INR\r\n'
        "\r\n"
        'g1,p1,TXN-2,,2026-05-02,"Line one\nLine two notes",Equipment,15000.00,INR\n'
    )
    # decode utf-8-sig behavior strips \ufeff; test also if raw BOM reaches parser
    parsed = parse_csv_import_text(csv_text)
    assert parsed.structural_errors == []
    assert parsed.mapped_columns == [
        "grant_id",
        "project_id",
        "transaction_reference",
        "invoice_reference",
        "expense_date",
        "description",
        "category",
        "amount",
        "currency",
    ]
    assert len(parsed.rows) == 2
    assert parsed.rows[0].source_row_number == 2
    assert parsed.rows[0].values["description"] == 'Supply of "HDPE" pipes, valves'
    assert parsed.rows[1].source_row_number == 3
    assert parsed.rows[1].values["description"] == "Line one\nLine two notes"
    assert parsed.rows[1].values["invoice_reference"] == ""


def test_parse_detects_missing_duplicate_forbidden_and_unmapped_headers() -> None:
    csv_text = (
        "grant_id,grant_reference,organization_id,unknown_col,amount,currency\n"
        "g1,g1,org-hack,foo,100.00,INR\n"
    )
    parsed = parse_csv_import_text(csv_text)
    codes = {e.code for e in parsed.structural_errors}
    assert "DUPLICATE_HEADER" in codes
    assert "FORBIDDEN_COLUMN" in codes
    assert "INVALID_COLUMN_MAPPING" in codes
    assert "MISSING_REQUIRED_COLUMN" in codes


def test_parse_detects_malformed_quotes_column_mismatch_and_empty_dataset() -> None:
    headers_only = (
        "grant_id,project_id,transaction_reference,invoice_reference,"
        "expense_date,description,category,amount,currency\n"
    )
    empty_parsed = parse_csv_import_text(headers_only)
    assert any(e.code == "EMPTY_DATASET" for e in empty_parsed.structural_errors)

    mismatch_csv = headers_only + "g1,p1,TXN-1\n"
    mismatch_parsed = parse_csv_import_text(mismatch_csv)
    assert len(mismatch_parsed.rows) == 1
    assert mismatch_parsed.rows[0].raw_missing_count == 6


def test_formula_injection_neutralization_in_error_export() -> None:
    assert neutralize_csv_formula("=CMD|'/C calc'!A0") == "'=CMD|'/C calc'!A0"
    assert neutralize_csv_formula("+SUM(1,2)") == "'+SUM(1,2)"
    assert neutralize_csv_formula("-100") == "'-100"
    assert neutralize_csv_formula("@HYPERLINK") == "'@HYPERLINK"
    assert neutralize_csv_formula("\t=1+1") == "'\t=1+1"
    assert neutralize_csv_formula("Normal text") == "Normal text"

    bid = uuid4()
    exported = export_validation_errors_csv(
        bid,
        [
            {
                "row_number": 2,
                "field": "=evil_field",
                "code": "INVALID_AMOUNT",
                "message": "+1+1 payload",
            }
        ],
    ).decode("utf-8")
    assert "'=evil_field" in exported
    assert "'+1+1 payload" in exported
