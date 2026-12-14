# Source extracts

Place the original extracts here when they are available. They are gitignored (`*.xlsx`, `*.xls`, `*.csv`) because they contain customer and stock records.

```text
imports/customers/   customer and vehicle workbook
imports/inventory/   stock workbook or CSV, one of the two
```

Rules for the later import:

- Inspect sheets, columns, types, and duplicates before writing tables.
- Keep duplicate customer rows. Do not merge them silently.
- Preserve the original customer and vehicle values.
- Import stock once, from either the CSV or the XLSX, not from both.
- Customers are a lookup list. Loading them must not create enquiries.
- The extracts are not a sales, purchase, expense, or cash ledger. Do not fill those gaps with estimated history.
