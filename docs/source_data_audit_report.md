# Black'N'Round source data audit

Date: 18 December 2026.

This is an audit and preparation record. Source files were read and left unchanged. No PostgreSQL database was opened. No migration was run. No application behaviour was changed. Nothing in this pack was imported.

## 1. Files inspected

Fifteen files were found under `imports/source-files/`. All fifteen opened successfully.

The request named `BlackNRound_Stock_Shop_Godown(1).xlsx` and `BlackNRound_Stock_Shop_Godown(1).csv`. The files on disk omit `(1)`. Their contents are the stock workbook and the stock CSV.

The supplier lists and the answer key sit in `imports/source-files/Price_Lists_Different_Formats/`.

| File | Role | How it was read |
| --- | --- | --- |
| `BlackNRound_Products_Master.xlsx` | Product master | Workbook sheets `Products` and `Read me` |
| `BlackNRound_Sample_Customers_2000.xlsx` | Customers and vehicles | Sheets `Customers`, `Vehicles`, `Planted issues`, `Read me` |
| `BlackNRound_Stock_Shop_Godown.xlsx` | Stock as on 30-Nov-2026 | Sheets `Stock`, `Summary`, `Read me` |
| `BlackNRound_Stock_Shop_Godown.csv` | Same stock dataset | CSV. Counted once with the workbook |
| `00_Answer_Key_Expected_Extraction.xlsx` | Expected extraction | Sheets `Expected extraction` and `Read me` |
| `01_MRF_Standard_Table.pdf` | MRF price list | PDF text, plus word positions because rows 12–19 are scrambled in plain text |
| `02_Apollo_Grouped_By_Rim.pdf` | Apollo price list | PDF text, grouped by rim |
| `03_CEAT_Excel_Merged_Headers.xlsx` | CEAT price list | Workbook with merged headers on rows 5–6 |
| `04_Bridgestone_Price_Revision_Circular.pdf` | Bridgestone revision | PDF circular |
| `05_Yokohama_Scanned_Copy.jpg` | Yokohama price list | Tesseract OCR, then a visual read of the scan |
| `06_Goodyear_Landscape_Different_Columns.pdf` | Goodyear price list | Landscape PDF text |
| `07_JK_Tyre_WhatsApp_Photo.jpg` | JK Tyre price list | Tesseract OCR, checked against the photograph |
| `08_Continental_Export.csv` | Continental price list | CSV |
| `09_Michelin_Two_Pages.pdf` | Michelin price list | Two-page PDF text |
| `10_Hankook_Email_Text.pdf` | Hankook price email | Email-style PDF text |

The customer workbook and both stock files match the copies already in `imports/reference/` by SHA-256.

## 2. Product master

Sheet `Products` has 276 data rows and 24 columns. Every identity field is filled. No field on the product rows is blank.

| Check | Result |
| --- | --- |
| Products | 276 |
| Unique SKU codes | 276 |
| Duplicate SKUs | 0 |
| Duplicate brand + size + pattern | 0 |
| Brands | Apollo 30, MRF 29, Goodyear 29, CEAT 28, Bridgestone 28, JK Tyre 28, Yokohama 27, Hankook 27, Continental 26, Michelin 24 |
| Tyre sizes | 30 |
| Patterns | 37 |
| HSN | `40111010` on all 276 |
| GST | 18% on all 276 |
| Unit | Nos |
| Construction | Radial, tubeless |
| Load/Speed including XL | 9 |
| Longest pattern | 21 characters |
| Purchase cost | Not in the master |
| Selling price | Not in the master |

Size, width, aspect ratio, and rim agree on every row. Load index and speed letter agree with `Load/Speed`. Original SKU codes are preserved. No SKU was created.

The read-me sheet says the master holds 276 tyres, 10 brands, HSN 4011 10 10, and GST 18%.

## 3. Supplier price-list extraction

Each list was read in its own layout. Printed amounts were kept as printed. Where a list does not print GST amount, invoice price, HSN, item code, purchase price, or a shop selling price, those fields were left blank.

`Dealer price` holds the printed basic, trade, or dealer-net price. `RSP` holds the printed recommended selling price. `Purchase price` and `Selling price` are blank because the lists do not use those labels. The stock file is the source that prints a purchase price.

GST rate 18% is taken from each list header. Currency is INR on every list. Current prices are effective 01-Dec-2026.

| Brand | Current rows | Item code printed | GST amount printed | Invoice price printed | HSN printed | Confidence |
| --- | --- | --- | --- | --- | --- | --- |
| MRF | 29 | Yes | Yes | Yes | Header: 4011 10 10 | High |
| Apollo | 30 | No | No | No | No | High |
| CEAT | 28 | Yes | Yes | Yes | Notes: 4011 10 10 | High |
| Bridgestone | 28 | Yes | No | No | No | High |
| Yokohama | 27 | No | Yes | No | No | Medium |
| Goodyear | 29 | Yes | Yes | Yes, as DP incl. GST | No | High |
| JK Tyre | 28 | No | No | No | No | High |
| Continental | 26 | Yes | Rate only | No | No | High |
| Michelin | 24 | Yes | Yes | Yes | No | High |
| Hankook | 27 | No | Rate only | No | No | High |

Current extracted rows: 276. The supplier workbook also keeps 28 Bridgestone previous-price rows, so it contains 304 price rows.

Where a GST amount or invoice price is printed, it equals basic × 18%, rounded to 2 decimals, and invoice equals basic + GST. 137 printed GST amounts and 110 printed invoice prices passed that check.

### Layout notes

MRF prints basic, GST, invoice, RSP, and MRP. The header says RSP is the recommended selling price including GST. The list supersedes the list dated 01-Oct-2026. Old MRF prices are not in this file. Plain text scrambles rows 12–19. Word positions recovered those rows. A stray `T` from the page watermark sits on the `MRF-PERF-2156016` line and was left out of the pattern.

Apollo groups products by rim from 13 inch to 18 inch. It prints size, pattern, LI/SI, trade price, RSP, and MRP. Page 2 of the PDF is a footer only.

CEAT merged headers split dealer price into Basic, GST 18%, and Invoice, and consumer price into RSP and MRP. Product rows are 7–34.

Goodyear prints material code, a description that contains size, pattern, LI/SI, and TL, rim, dealer net excluding GST, GST, DP including GST, RSP, and MRP.

Continental splits width, profile, rim, load index, and speed symbol. `W XL` is stored as speed `W` and XL.

Michelin page 1 has 18 products. Page 2 has 6.

Hankook is an email dated 25-Nov-2026. Revised rates apply from 1 December 2026. Each line prints basic + GST, with RSP and MRP in brackets.

JK Tyre OCR recovered all 28 photograph lines. The photograph was also read directly, and the 28 sizes, patterns, load/speed values, and three prices agree.

Yokohama is a scan. OCR recovered the prices after cleanup, and it corrupted several pattern and load/speed tokens, including row 2 and row 25. The 27 identity rows and prices were confirmed by reading the scan. Those rows stay marked for manual verification. Item codes are not on the scan.

## 4. Price revision

Bridgestone circular BSI/SLS/PCR/2026/41 is dated 24-Nov-2026.

- Old basic prices apply to invoices dated up to 30-Nov-2026.
- New basic prices apply from 01-Dec-2026.
- Every row prints the change as +3.5%.
- RSP and MRP are printed once. The circular does not say whether those consumer prices are old or new. They are stored on the revised row only.
- The old basic was kept. It was not overwritten.

For 26 of 28 rows, new basic equals old basic × 1.035, rounded half up to 2 decimals. Two rows differ by 0.01 from that rounding:

| Item code | Old basic | Printed new basic | Old × 1.035 rounded |
| --- | --- | --- | --- |
| `BS-ECOP-1856514` | 4587.57 | 4748.14 | 4748.13 |
| `BS-ECOP-1856515` | 5114.71 | 5293.73 | 5293.72 |

The printed new basic is the figure kept.

Hankook’s email is a revision notice. It prints only the new rates. MRF says the new list supersedes 01-Oct-2026. CEAT says the list supersedes previous lists. Neither file includes the earlier prices.

## 5. Answer-key comparison

The answer key has 276 rows, one for each master SKU, all effective 01-Dec-2026. Its read-me says fields that a file does not print should be computed or flagged.

Comparison used the extracted values. Computed GST and invoice prices from the answer key were not copied into the extraction. Item codes that the answer key holds, and that Apollo, Yokohama, JK Tyre, and Hankook do not print, were not copied into the extraction. Those 112 answer-key codes match the master, and the match to the answer key used brand, size, and pattern.

| Result | Rows |
| --- | --- |
| Correct on printed identity and printed basic, RSP, and MRP | 249 |
| Manual verification | 27 |
| Incorrect | 0 |
| Price mismatch | 0 |
| Missing | 0 |
| Extra extracted rows | 0 |

The 27 manual-verification rows are the Yokohama scan. Their size, pattern, load/speed, basic, GST, RSP, and MRP agree with the answer key. They remain flagged because the identity fields were confirmed visually after OCR errors.

Answer-key differences that are not extraction errors:

- For Apollo, JK Tyre, and Hankook, the answer key includes GST and invoice price. Those lists do not print those amounts.
- For Yokohama, the answer key includes invoice price. The scan prints basic, GST, RSP, and MRP.
- For Bridgestone, the answer key basic is the new basic. The old basic is retained in the price-history sheet.
- For Continental, Goodyear, and the other coded lists, extracted item codes match the answer key.

No extracted value was changed to force a match.

## 6. Product matching

Each of the 276 current supplier rows was matched to the product master.

Matching rules:

- If the source prints an item code, that code was looked up on the master, then brand, size, and pattern were checked.
- If the source has no item code, the match used brand, size, and pattern together.
- A shared tyre size alone was never treated as a match.
- Load/speed was checked after the identity match.

| Classification | Count |
| --- | --- |
| Exact match | 276 |
| Strong possible match requiring review | 0 |
| Unmatched supplier product | 0 |
| Duplicate product identity | 0 |
| Insufficient information to match | 0 |
| Master product with no current supplier price | 0 |

Every master SKU has one current supplier price row. No duplicate product record was created.

## 7. Customers

The customer workbook has 2,010 customer rows and 2,616 vehicle rows. The read-me says 2,000 unique customers plus 10 planted duplicates.

Customer fields: Customer ID, Customer name, Mobile, Email, Area, District and State, Customer type, Vehicles, First visit, Last visit, Total visits, Lifetime spend, WhatsApp consent, Credit customer, Credit limit.

Vehicle fields: Vehicle ID, Customer ID, Registration no., Make, Model, Vehicle class, Tyre size, Last tyre brand, Last tyre purchase, Tyres fitted last time, Odometer at last visit.

| Check | Result |
| --- | --- |
| Customer IDs | 2,010 unique |
| Customer types | Retail 1,934, Fleet 44, Corporate 32 |
| Missing mobile | 8 |
| Mobile not 10 digits | 6, each 9 digits |
| Duplicate mobile groups | 10 |
| Extra rows in those groups | 10 |
| Missing email | 1,116 |
| Missing name, area, district, or type | 0 |
| WhatsApp consent | Yes 1,445, No 565 |
| Credit customer | Yes 155, No 1,855 |
| Stated vehicle count differs from vehicle rows | 0 |
| Orphan vehicles | 0 |
| Duplicate vehicle IDs | 0 |
| Registration format differs from `KL-00-AA-0000` | 5 |
| Tyre size written without the usual spacing | 4 |
| Last visit after 30-Nov-2026 | 4 |

The planted-issues sheet lists these same duplicate, missing-mobile, invalid-mobile, registration, tyre-size, and future-date cases. Missing email is common in the file and is not on the planted-issues sheet.

## 8. Stock

The Excel stock sheet and the CSV each have 471 data rows. A field-by-field comparison found 0 differences. The dataset was counted once.

Stock is as on 30-Nov-2026. One row is one SKU at one location.

| Check | Result |
| --- | --- |
| Shop quantity | 1,215 |
| Godown quantity | 1,871 |
| Total quantity | 3,086 |
| Stock value at basic | 19,867,851.81 |
| Duplicate location + SKU + DOT | 0 |
| Zero quantity | 0 |
| SKUs in stock | 272 of 276 |
| SKUs in both locations | 199 |
| Shop only | 41 |
| Godown only | 32 |
| DOT values | 4 digits on every row |
| DOT year 25 | 44 rows |
| HSN | 40111010 on every row |
| Invoice price | Equals basic + 18% on every row |
| Stock value | Equals quantity × basic on every row |

Quantity by brand: MRF 437, Apollo 407, CEAT 358, Bridgestone 291, Yokohama 277, Goodyear 312, JK Tyre 416, Continental 154, Michelin 149, Hankook 285.

These four master products have no stock row:

- `APL-ALNA-2156016` Apollo 215/60 R16 Alnac 4GS
- `CEAT-MILA-1558013` CEAT 155/80 R13 Milaze X3
- `JK-VECT-1458013` JK Tyre 145/80 R13 Vectra
- `MIC-ENER-2056515` Michelin 205/65 R15 Energy XM2+

Stock purchase basic equals the 01-Dec-2026 answer-key basic on every row. For Bridgestone, all 48 stock rows use the revised basic, including stock dated 30-Nov-2026, while the circular says the old basic applies through 30-Nov-2026. The stock read-me says the purchase basic is the list basic and that the file matches the 01-Dec-2026 lists. That date conflict needs a decision before opening stock is valued.

## 9. GST and HSN

The product master is complete: HSN `40111010` and GST 18% on all 276 products.

Price lists are uneven:

- HSN is printed only on the MRF header and the CEAT notes, as 4011 10 10.
- GST 18% is stated on every list header.
- A GST amount is printed for MRF, CEAT, Yokohama, Goodyear, and Michelin: 137 current rows.
- An invoice price is printed for MRF, CEAT, Goodyear, and Michelin: 110 current rows.
- Apollo, Bridgestone, JK Tyre, Continental, and Hankook need GST amount and invoice price computed if those figures are required. They were not written into the extraction.

The application GST category for car and SUV tyres stores HSN `4011 10` and rate 18%. The source HSN is the 8-digit code 4011 10 10. Those two forms should be reconciled before import. A new GST category is unnecessary if the existing car category is the intended tax class.

## 10. Mapping to the existing application

The application already has the tables this data belongs in. A second product, price, customer, or stock store is not required.

### Product master

Reuse `catalogue_brands`, `tyre_sizes`, `products`, and `gst_categories`.

Product identity in `products` is brand + size + pattern. There is no SKU column. The master SKU should be kept in the review file and, if it must survive import, needs a place on the existing product record or an agreed cross-reference. A new product table is not the way to keep it.

`products.pattern` and `pattern_key` are 40 characters. The longest source pattern is 21.

`products.speed_rating` is 2 characters, and the allowed letters are Q, R, S, T, H, V, and W. XL is extra load. It should stay out of the speed letter. Nine master rows carry XL.

`products` requires invoice price, RSP, and selling price. The master has none of these. The price lists print RSP. They do not print a separate shop selling price. Import should wait for an approved rule for `selling_price`.

Seeded catalogue brands are MRF, Apollo, CEAT, Bridgestone, Yokohama, Goodyear, JK Tyre, and Continental. Michelin and Hankook are absent. Those two brands need catalogue rows before their 51 products can be stored. That is a catalogue addition, not a new table.

### Supplier price lists

Reuse `suppliers`, `price_versions`, and `price_version_lines`.

A price version already stores brand, version, effective date, and file name. A version line stores invoice price, RSP, and selling price. It does not store basic price, MRP, GST amount, or the supplier item code. MRP is printed on every list and has no product or version-line column.

Bridgestone needs two versions: old basic through 30-Nov-2026, and revised prices from 01-Dec-2026. The current product price should be the revised version. The old version should remain as history.

Lists with no item code can still attach to a product through brand, size, and pattern after review.

### GST

Reuse `gst_categories` and `gst_rate_history`. Products point at a GST code. HSN and rate live on the category. The source files all use one car-tyre HSN and 18%.

### Opening stock

Reuse `locations` and `stock_lots`.

`locations.location_type` allows `store` and `godown`. Shop maps to the store location. Godown maps to a godown location.

A stock lot stores product, location, quantity, unit cost, DOT, and received date. Opening stock uses source `opening`. The stock file supplies quantity, purchase basic, and DOT. Unit cost needs an approved choice between basic and invoice price. The stock read-me values stock at basic.

Four master products have no stock row. They should stay at zero until a stock row exists. They should not be invented as stock.

### Customers

Reuse `customers` and `vehicles`.

`customers` stores name, mobile, segment, GSTIN, and email. Mobile is required, 10 characters, and unique per dealer. The source has 8 blank mobiles, 6 short mobiles, and 10 duplicate-mobile pairs. Those rows cannot be inserted unchanged.

Source customer types are Retail, Fleet, and Corporate. Allowed segments are Private, Taxi, Fleet, and Two-wheeler. Retail and Corporate need an approved mapping. Fleet can map to Fleet.

`customers` has no column for customer code, area, district, WhatsApp consent, credit flag, credit limit, visit counts, or lifetime spend. Those source fields can stay in the review workbook until a decision is made. They should not be dropped silently, and they should not be forced into unrelated columns.

`vehicles` stores registration, model, size, and odometer. Source vehicles also have make, class, last tyre brand, last purchase, and tyres fitted. Five registrations and four tyre sizes need cleanup before they match the stored format.

## 11. Data-quality issues

The quality workbook lists 339 review rows. Uncertain rows were kept.

Main issues:

- Yokohama identity fields need manual confirmation because OCR damaged pattern and load/speed text. Prices on the scan were readable.
- 112 answer-key item codes are not printed on the Apollo, Yokohama, JK Tyre, and Hankook lists.
- GST amount is absent from 139 current price rows. Invoice price is absent from 166 current price rows.
- HSN is absent from eight price lists.
- The product master has no purchase cost and no selling price.
- Nine products carry XL.
- Customer mobile problems and duplicate mobiles block a direct customer import.
- 1,116 customer emails are blank.
- Five registrations and four vehicle tyre sizes use a different format.
- Four last-visit dates are after 30-Nov-2026.
- Stock dated 30-Nov-2026 uses Bridgestone prices that the circular starts on 01-Dec-2026.
- Two Bridgestone revised basics differ by 0.01 from half-up rounding of +3.5%.
- Michelin and Hankook are not in the seeded brand list.
- The application product key has no SKU, and price lines do not store basic price or MRP.

## 12. Recommended next steps

Wait for approval before any database population.

1. Confirm the 27 Yokohama rows against the scan.
2. Decide whether `selling_price` equals RSP, or whether the shop will enter its own selling price.
3. Decide whether opening-stock unit cost is the basic price or the invoice price, and which Bridgestone basic applies to stock dated 30-Nov-2026.
4. Decide how to keep the master SKU, since `products` has no SKU column.
5. Add Michelin and Hankook to the catalogue brand list if those products are to be imported.
6. Align HSN `4011 10 10` with the existing GST category HSN `4011 10`.
7. Clean or quarantine the customer rows with missing, short, or duplicate mobiles, and map Retail and Corporate onto allowed segments.
8. Import in this order, only after approval: GST category check, brands and sizes, products, price versions with Bridgestone history kept, opening stock, then customers and vehicles.
9. Leave the source files unchanged, and do not load the answer key as business data.

## 13. Review files

- `docs/source_data_audit_report.md`
- `imports/review/normalized_product_master.xlsx`
- `imports/review/normalized_supplier_prices.xlsx`
- `imports/review/product_matching_report.xlsx`
- `imports/review/source_data_quality_issues.xlsx`
- `imports/review/customer_stock_audit.xlsx`

The supplier workbook has a `Supplier prices` sheet and a `Price history` sheet. The matching workbook has a `Matches` sheet and an `Answer key` sheet.
