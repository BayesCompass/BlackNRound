# CRM functional specification

Date: 14 December 2026. This document specifies CRM and the order in which it should be built. It does not implement CRM.

The primary reference is `imports/reference/black-n-round 3.html`. The customer workbook and the stock files were read again for this note. They are an import-test pack. They are not enquiry rows, pipeline accounts, or a sales ledger. `docs/reference-analysis.md` records that inspection. `docs/architecture.md` still describes CRM as an empty shell; this document is the CRM specification that shell was waiting for.

The current application already has routes `/crm/enquiries` and `/crm/pipeline`, empty pages, FastAPI under `/api/v1`, Alembic as the only schema path, and the Dealer Setup module. CRM follows those patterns: thin routes, rules in services, queries in repositories, Pydantic schemas, Axios from the pages, and pytest against the API.

## Decisions locked for this milestone

These choices remove ambiguity in the HTML. Later tasks use them as written.

1. Enquiries and pipeline accounts are separate tables. A row in one is never a row in the other.
2. Creating an enquiry stores the name and mobile the user typed. It does not insert a customer, a vehicle, a bill, or a pipeline account.
3. The customer workbook is not imported in any CRM task. There is no `customers` table in this milestone, and enquiries have no `customer_id`. A phone match to a customer master waits until that master exists.
4. Enquiry sources are exactly four: Walk-in, didn't buy; Phone call; Instagram; Customer referral. The HTML demo also injects a fifth label, `Walk-in`, while generating sample leads. That label is not a product source.
5. A mobile number is exactly 10 digits and starts with 6, 7, 8, or 9. Spaces and other characters are stripped before the check. The HTML accepts any string of at least 10 digits. This specification uses the stricter 10-digit rule from the CRM brief.
6. The same mobile may appear on more than one enquiry and on more than one pipeline account. Rows are not merged.
7. The enquiry screen is a call list for the current calendar month, including today. It is not a kanban. The HTML kanban stage names New, Contacted, Visit booked, Won, and Lost belong to the demo generator. The dealer-facing enquiry page does not use them.
8. "Called" means the enquiry has at least one call row. It is not a separate checkbox that can drift from the history.
9. The HTML generator marks an open enquiry Lost after 30 days. This product does not. An enquiry stays open until someone records "Not buying".
10. Pipeline stages are Lead, Contacted, Quote, Won, and Lost. Lost is a fifth column on the board.
11. Business types use the HTML labels: Taxi operator, Fleet, School buses, Corporate, Car rental, Transporter. Corporate is the label for companies.
12. A new business requires a business name. Contact person may be blank and is shown as "—". Mobile may be blank. A mobile that is filled in must pass the same 10-digit rule. Vehicle count and tyres a year are integers, zero or greater. A blank current supplier is stored as "Not known". The first next-call date is today.
13. "This week" is the rolling seven days ending today, not Monday to Sunday. "Last week" is the seven days before that. The calls chart is eight of those windows, oldest first. This matches `callsIn` in the HTML.
14. "Today" and "this month" use the workshop calendar, `Asia/Kolkata`.
15. The weekly call target is one workshop setting, default 20, minimum 1. It lives in `crm_settings`, not on the dealer-setup tables.
16. Open-pipeline value in rupees, and money billed by won accounts, use an average tyre price and invoices in the HTML. This application has neither. CRM shows tyre counts and account counts. It does not invent a price or a billed total.
17. Instagram is an enquiry source label. There is no Meta connection, post catalogue, or reach figure. Google reviews, the growth page, and "Start a bill" stay out. Billing does not exist yet.
18. No CRM task loads the sample workbook, the stock CSV, or the stock workbook. No task inserts the HTML's generated leads or the named demo businesses (Cochin City Cabs and the rest).
19. Staff roles are specified below and are not enforced. The app has no login yet.
20. Dealer Setup behaviour stays as it is. CRM does not add columns to `dealer_setups`, `onboarding_steps`, or `recurring_expenses`.
21. No agent, LLM, or other model integration.

## Out of scope

- Customer and vehicle import, duplicate-customer review, and linking an enquiry to a customer by phone.
- Sales, purchase, expense, cash, credit, GST, and stock screens.
- Simulation.
- Deleting an enquiry or a pipeline account. The HTML has no delete control.
- Editing an enquiry's name, mobile, source, or requirement after save. A mistake is a new enquiry. Pipeline account details can be corrected from the account dialog, because the HTML's add form is the only place those facts are typed and a typo would otherwise be stuck.
- A period picker on CRM. The HTML forces CRM to this month (`P()` returns this month for every tab except Analytics). Older rows remain in the database.
- Authentication and a role switcher.

## Visual style

CRM screens follow the HTML, not the provisional brass shell.

- Work surface `#f1f2f8`, cards white, text `#23253a`, muted `#6c7088`, line `#e6e8f1`, radius 14px.
- Brand orange `#f26a1b` for the primary button and the Enquiries KPI accent. Pipeline "target met" uses the same orange.
- Pills: Walk-in, didn't buy is amber `#d48806`; Phone call is blue `#2563eb`; Instagram is red `#d9365a`; Customer referral is purple `#8b4ccf`. Called is blue. Not called is amber. Overdue is red.
- Type: Figtree for text, Poppins for the page title and KPI figures, with Segoe UI and system-ui as fallbacks. Task 7 loads the font files. Until then, the fallbacks are acceptable.
- The enquiry page is a header, three KPI tiles, a filter row, a table, then two cards side by side: source counts and a snapshot.
- The pipeline page is four KPI tiles, a note plus the weekly-target field and Add business, then five columns that scroll sideways on a narrow screen.
- Empty copy is "Nothing here." for the enquiry table and "Drop a card here" for an empty column.
- Forms use the same plain Tailwind inputs as Dealer Setup (`rounded-md border px-3 py-2 text-sm`). No new component library.
- CRM content is full width. Setup stays at its current `max-w-5xl`. Task 6 makes that split in `AppLayout` by path. Setup controls, copy, and API calls stay the same.

## Enquiries

### What the counter records

| Fact | Required | Rule |
| --- | --- | --- |
| Enquiry date | yes | Defaults to today in Asia/Kolkata. A past date is allowed. A future date is rejected. |
| Customer name | yes | Trimmed, 1 to 120 characters. |
| Mobile | yes | Exactly 10 digits, first digit 6–9, stored as text. |
| Source | yes | One of the four sources. Default on the form: Phone call. |
| Asked for | no | Trimmed, up to 240 characters. Blank is stored as null and shown as "—". |
| Called | derived | True when at least one call exists. |
| Follow-up | when someone opens the enquiry | Outcome, optional lost reason, next-call choice, optional note. |

### List, for this month

Sort: newest enquiry date first, then newest id.

Columns: Date (short, such as 14 Dec), Name with the mobile underneath, Came from, Asked for, Called.

Called cell: if a call exists, a Called pill and the date of the first call. If none exists, a "Mark called" button.

Filters, which do not change the KPI totals:

- Called state: Not called (the page's first load), Called, All.
- Source: All sources, or one source.
- Search: case-insensitive match on name, mobile, or asked-for text. The HTML has no search box. The brief asks for search, so this one box is included.

The table shows 15 rows, then "Show all N" and "Show fewer".

### KPIs and the two lower cards

Counts use this month and ignore the called, source, and search filters.

- Enquiries: the month's count. Subtitle "this month".
- Called: the count, and the percent of the month's enquiries. Zero enquiries shows 0%.
- Not called yet: the month's count. Subtitle is the not-called count from the last seven days, including today: "N from the last 7 days". The tile is red when that seven-day count is above zero.

"Where they came from" lists all four sources, including zeroes: enquiries, called, not called.

"Enquiry snapshot" has three lines:

- Last 7 days: enquiries, called, and not yet.
- Top source: the source with the most enquiries this month. A tie breaks in this order: Walk-in, didn't buy; Phone call; Instagram; Customer referral. If the month has no enquiries, the line is "No enquiries this month."
- Waiting for a call: the month's not-called count.

### Actions

**New enquiry.** Button "+ Enquiry". Fields: Name, Phone, Came from, Asked for. Save sends the form. Cancel closes it without a write. Success toast: "Enquiry saved · {name}". The new row appears at the top of this month's list with no calls.

**Mark called.** Allowed only when the enquiry has no calls. Adds one call dated today, outcome Called, no note, and no next date. The enquiry stays open. Doing it again does not add a second call. Toast: "Marked called · {name}".

**Open follow-up.** The HTML table does not show an Open button; the follow-up form lives on the enquiry card, which the demo opens from a kanban this product does not render. Clicking the name opens that form so the follow-up can be recorded.

The form shows source, name, mobile, enquiry date, and what they asked for, then the call history newest first. Fields:

- What happened: Will come in (default), Call again later, No answer, Not buying.
- If not buying, why: Price too high (default), Size out of stock, Brand not stocked, Bought elsewhere, Not now, No answer. The value is sent only when the outcome is Not buying.
- Call again: Tomorrow, In 3 days (default), In a week, In 2 weeks, In a month, No follow-up.
- Note: optional, up to 500 characters.

Save appends a call dated today. Not buying sets the enquiry to lost, stores the reason on the enquiry and on that call, and stores no next follow-up on either. Any other outcome leaves the enquiry open and sets the next follow-up from the choice on both the enquiry and that call. Offsets from today: Tomorrow 1, In 3 days 3, In a week 7, In 2 weeks 14, In a month 30, No follow-up none. Toast: "Call saved · {name}".

A lost enquiry still appears in the month list. Its Called cell shows the call. Further follow-ups and Mark called are refused with "This enquiry is already closed."

## Pipeline

### What the account stores

| Fact | Required on create | Rule |
| --- | --- | --- |
| Business name | yes | Trimmed, 1 to 160 characters. |
| Type | yes | One of the six types. Default Taxi operator. |
| Contact person | no | Trimmed, up to 120 characters. Blank is stored as null and shown as "—". |
| Mobile | no | Blank, or the 10-digit rule. |
| Vehicles | no | Integer, 0 to 100000. Blank means 0. |
| Tyres a year | no | Integer, 0 to 1000000. Blank means 0. This is the estimate on the HTML form. |
| Buys tyres from now | no | Trimmed, up to 160 characters. Blank is stored as "Not known". |
| Stage | set by the system | Lead on create. |
| Calls | derived | Count of call rows. |
| Next follow-up | set by the system | Today on create. Cleared when the stage becomes Lost. |
| Notes | on each call | Optional text, up to 500 characters. |

### Board

Columns, left to right: Lead, Contacted, Quote, Won, Lost. Lost uses a quieter column style.

A card shows the business name, a type pill, "{contact} · {n} vehicles", "{n} tyres a year", and the current supplier. A Won card shows "First order placed" under the tyres line. The last call is "{date} · {outcome}" plus the note, or "Not called yet". The footer shows the next call: "Call today", "Due {date}" in red when the date is before today, or "Call {date}". Lost cards do not show a next-call date.

Lead, Contacted, and Quote cards have back and forward arrows inside that sequence. Won has back only. Lost has no arrows. Every card has Open. Dragging a card onto another column of this board changes the stage. A card cannot be dropped on an enquiry surface, because there is no enquiry board.

Sort within Lead, Contacted, and Quote: accounts with a call dated today first, then earliest next follow-up, then higher tyres a year. Won and Lost sort by the latest call date, newest first. Each column shows four cards, then "+ N more" and "Show fewer".

Moving to Lost clears the next follow-up. Moving from Lost to Lead, Contacted, Quote, or Won, when the next follow-up is empty, sets it to seven days from today. Moving between the other stages leaves the next follow-up as it is.

### Add business

Button "+ Business". The note beside the save button reads "First call is set for today." The account starts at Lead with no call rows, so the card says "Not called yet" and "Call today". Toast: "Business added · first call today".

### Open account

The dialog shows type, vehicle count, name, contact, and mobile, then call history newest first. The account fields can be corrected and saved without adding a call. The call form is separate:

- Outcome, default Interested: Interested, Call back, Quote sent, Visit booked, Order placed, Not now, No answer, Won, Lost.
- Stage, default the account's current stage: Lead, Contacted, Quote, Won, Lost.
- Next call, default In a week, using the same six offsets as enquiries.
- Update: optional note. Placeholder "e.g. wants fleet price for 20 tyres".

Save call appends a call dated today, applies the stage, then applies the outcome override: outcome Won forces stage Won, outcome Lost forces stage Lost and clears the next follow-up. Any other outcome keeps the stage the user picked and sets the next follow-up from the offset. Toast: "Call saved · {name}" and, when a next date exists, " · next call {date}".

### Weekly target and KPIs

The target input sits on the pipeline toolbar. It saves when the field changes to an integer of at least 1. An empty or invalid value does not overwrite the stored target. The HTML treats a bad value as 20 on every change. This specification keeps the last valid target instead, so a half-typed number does not reset the workshop to 20.

KPIs:

- Calls this week: "{calls} / {target}". Subtitle "target met · last week {n}" or "{shortfall} short of target · last week {n}". The tile is orange when the target is met and red when it is short. A call counts on its call date. One account with two calls this week counts as two.
- Calls due: today plus overdue, excluding Lost. Subtitle "{today} today · {overdue} overdue". Red when overdue is above zero. Won accounts still count, matching the HTML, which excludes only Lost.
- Open pipeline: sum of tyres a year for accounts that are not Won and not Lost. Subtitle "{n} accounts". No rupee figure.
- Won accounts: the count. Subtitle "Won accounts bill later as Fleet customers." No billed amount.

The chart "Calls each week" plots the eight rolling windows. The subtitle is "target {n} a week".

Pipeline snapshot:

- Calls this week, against the target, with last week's count.
- Calls due today and overdue.
- Stuck: among Lead, Contacted, and Quote, the stage with the most accounts whose next follow-up is before today. A tie breaks toward the earlier column. If every count is zero: "No stage has missed calls."
- Biggest open account: the open account with the most tyres a year, its stage, and the tyre count. A tie breaks by lower id. If none are open: "No open accounts."
- Won accounts: the count, plus the Fleet-customer sentence. No money.

Search filters the cards by business name, contact, or mobile. KPIs ignore the search.

## Workflows

### Enquiry, walk-in who did not buy

1. Counter opens CRM, Enquiries.
2. They choose "+ Enquiry", enter the name and a 10-digit mobile, leave the source as Walk-in, didn't buy, and type the size or brand the person asked about.
3. Save. The database has one enquiry and no customer row.
4. Later, "Mark called" records today's call. The row moves out of Not called.
5. If the person needs another conversation, the counter opens the name, chooses what happened, and a follow-up gap. Not buying asks for a reason and closes the enquiry.

### Enquiry, phone, Instagram, or referral

The same form. Only the source changes. Instagram does not ask for a post. A referral does not ask for the referrer's name in this milestone; the HTML add form does not ask either.

### Pipeline, new fleet

1. Manager opens Pipeline and chooses "+ Business".
2. They enter the business name, type, contact, mobile, vehicles, tyres a year, and current supplier.
3. The card appears in Lead with the next call set to today.
4. Open, record the outcome and a note, and move the stage. The call count becomes 1.
5. Dragging to Lost clears the next call. Dragging to Won keeps the account in Won. Nothing is written to a customer table.

### Weekly calling

The manager reads "Calls this week" against the target, works the red Due dates, and changes the target when the workshop's goal changes. The new target is still there after a reload.

## Database

Alembic revision, down revision `8cb97b2651f5`. Names follow `NAMING_CONVENTION` in `backend/app/db/base.py`. Models live in `backend/app/models/crm.py` and are imported from `backend/app/models/__init__.py` so autogenerate can see them.

Workshop dates are `Date`. Instants are `DateTime(timezone=True)`.

### `crm_settings`

One row. The migration inserts it.

| Column | Type | Constraint |
| --- | --- | --- |
| id | integer | primary key |
| singleton_key | boolean | not null, default true, unique, check is true |
| weekly_call_target | integer | not null, default 20, check >= 1 |
| updated_at | timestamptz | not null, default now |

### `enquiries`

| Column | Type | Constraint |
| --- | --- | --- |
| id | integer | primary key |
| enquiry_date | date | not null |
| customer_name | varchar(120) | not null |
| mobile | varchar(10) | not null |
| source | varchar(40) | not null, check in the four codes |
| requirement | varchar(240) | null |
| status | varchar(20) | not null, default `open`, check in `open`, `lost` |
| lost_reason | varchar(40) | null, check in the six reason codes or null |
| next_follow_up | date | null |
| created_at | timestamptz | not null, default now |
| updated_at | timestamptz | not null, default now |

Checks: `lost_reason` is null when status is `open`. `lost_reason` is not null when status is `lost`. `next_follow_up` is null when status is `lost`.

Indexes: `enquiry_date`, `mobile`, `source`, `status`.

### `enquiry_calls`

| Column | Type | Constraint |
| --- | --- | --- |
| id | integer | primary key |
| enquiry_id | integer | not null, FK to `enquiries.id` on delete cascade |
| call_date | date | not null |
| outcome | varchar(40) | not null, check in `called`, `will_come_in`, `call_again_later`, `no_answer`, `not_buying` |
| lost_reason | varchar(40) | null, same reason codes |
| next_follow_up | date | null |
| note | varchar(500) | null |
| created_at | timestamptz | not null, default now |

Index: `enquiry_id`, `call_date`.

### `pipeline_accounts`

| Column | Type | Constraint |
| --- | --- | --- |
| id | integer | primary key |
| business_name | varchar(160) | not null |
| business_type | varchar(40) | not null, check in the six codes |
| contact_name | varchar(120) | null |
| mobile | varchar(10) | null |
| vehicle_count | integer | not null, default 0, check >= 0 and <= 100000 |
| tyres_per_year | integer | not null, default 0, check >= 0 and <= 1000000 |
| current_supplier | varchar(160) | not null |
| stage | varchar(20) | not null, default `lead`, check in the five codes |
| next_follow_up | date | null |
| created_at | timestamptz | not null, default now |
| updated_at | timestamptz | not null, default now |

Check: stage `lost` implies `next_follow_up` is null.

Indexes: `stage`, `next_follow_up`.

### `pipeline_calls`

| Column | Type | Constraint |
| --- | --- | --- |
| id | integer | primary key |
| pipeline_account_id | integer | not null, FK to `pipeline_accounts.id` on delete cascade |
| call_date | date | not null |
| outcome | varchar(40) | not null, check in the nine outcome codes |
| note | varchar(500) | null |
| created_at | timestamptz | not null, default now |

Index: `pipeline_account_id`, `call_date`.

### Codes

Enquiry sources: `walk_in_no_purchase`, `phone_call`, `instagram`, `customer_referral`.

Enquiry outcomes: `called`, `will_come_in`, `call_again_later`, `no_answer`, `not_buying`.

Lost reasons: `price_too_high`, `size_out_of_stock`, `brand_not_stocked`, `bought_elsewhere`, `not_now`, `no_answer`.

Follow-up choices, request only: `tomorrow`, `in_3_days`, `in_a_week`, `in_2_weeks`, `in_a_month`, `no_follow_up`.

Business types: `taxi_operator`, `fleet`, `school_buses`, `corporate`, `car_rental`, `transporter`.

Stages: `lead`, `contacted`, `quote`, `won`, `lost`.

Pipeline outcomes: `interested`, `call_back`, `quote_sent`, `visit_booked`, `order_placed`, `not_now`, `no_answer`, `won`, `lost`.

## API

Prefix `/api/v1`. JSON uses the codes above, not the display labels. Dates are `YYYY-MM-DD`. Errors use `{"detail": "..."}` and the `SetupError` style: a small `CrmError` with a status code, mapped to `HTTPException` in the route. Write methods stay behind the existing `Sec-Fetch-Site` guard.

Validation text:

| Situation | Status | Detail |
| --- | --- | --- |
| Blank name | 422 | Enter a name. |
| Enquiry mobile missing or not 10 digits starting 6–9 | 422 | Enter a 10-digit mobile number. |
| Pipeline mobile filled in and invalid | 422 | Enter a 10-digit mobile number, or leave the phone blank. |
| Bad source, outcome, stage, type, or follow-up choice | 422 | Choose a valid value. |
| Not buying without a reason | 422 | Choose why they are not buying. |
| Enquiry date in the future | 422 | Enquiry date cannot be in the future. |
| Negative vehicles or tyres, or above the maximum | 422 | Enter a vehicle count from 0 to 100000. / Enter tyres a year from 0 to 1000000. |
| Blank business name | 422 | Enter the business name. |
| Weekly target below 1 | 422 | Weekly call target must be at least 1. |
| Unknown enquiry | 404 | That enquiry is not in the list. |
| Unknown account | 404 | That business is not in the pipeline. |
| Follow-up or mark-called on a lost enquiry | 409 | This enquiry is already closed. |
| Mark called on a lost enquiry | 409 | This enquiry is already closed. |
| Mark called when a call already exists and the enquiry is open | 200 | No new row. The enquiry is returned unchanged. |
| Missing settings row | 503 | CRM settings are not in the database. Apply migrations and try again. |

### `GET /enquiries`

Query: `called` = `not` | `called` | `all` (default `all`), `source` optional, `q` optional, `date_from` and `date_to` optional. Omitted dates mean the first day of the current workshop month through today. `date_from` after `date_to` is 422, "The start date is after the end date."

The summary ignores `called`, `source`, and `q`. The items honour them. `period_label` is "This month" when the range is the current workshop month. Any other range uses `period_label` "{date_from} to {date_to}". The page always uses the default range.

```json
{
  "period_label": "This month",
  "date_from": "2026-12-01",
  "date_to": "2026-12-14",
  "summary": {
    "enquiry_count": 1,
    "called_count": 0,
    "not_called_count": 1,
    "called_percent": 0,
    "last_seven_days": {
      "enquiry_count": 1,
      "called_count": 0,
      "not_called_count": 1
    },
    "by_source": [
      {
        "source": "walk_in_no_purchase",
        "enquiry_count": 0,
        "called_count": 0,
        "not_called_count": 0
      }
    ],
    "top_source": null
  },
  "items": [
    {
      "id": 1,
      "enquiry_date": "2026-12-14",
      "customer_name": "Meera Nair",
      "mobile": "9847012345",
      "source": "phone_call",
      "requirement": "4 tyres, 205/55 R16",
      "status": "open",
      "lost_reason": null,
      "next_follow_up": null,
      "called": false,
      "first_call_date": null,
      "calls": []
    }
  ]
}
```

`called_percent` is an integer 0–100, rounded half up. `top_source` is a source code or null. `by_source` always has four entries in display order. `calls` on each item are oldest first and include `id`, `call_date`, `outcome`, `lost_reason`, `next_follow_up`, and `note`.

### `POST /enquiries`

Status 201. Body: `customer_name`, `mobile`, `source`, `requirement` optional, `enquiry_date` optional. Response is the enquiry object, the same shape as one item.

### `POST /enquiries/{id}/mark-called`

Status 200. No body. Response is the enquiry object.

### `POST /enquiries/{id}/calls`

Status 201. Body: `outcome`, `follow_up` (one of the six choices), `lost_reason` required for `not_buying` and omitted otherwise, `note` optional. Response is the enquiry object, including the new call.

### `GET /pipeline`

Query: `q` optional. Summary ignores `q`. Items honour it. Accounts include `calls` newest-ready: the response lists calls oldest first and `call_count` as the length. `last_call` is the latest call or null.

```json
{
  "weekly_call_target": 20,
  "summary": {
    "calls_this_week": 0,
    "calls_last_week": 0,
    "target_met": false,
    "shortfall": 20,
    "due_today": 1,
    "overdue": 0,
    "open_tyres_per_year": 40,
    "open_account_count": 1,
    "won_account_count": 0,
    "stuck_stage": null,
    "stuck_count": 0,
    "largest_open_account_id": 1,
    "weeks": [
      { "start": "2026-10-20", "end": "2026-10-26", "calls": 0 }
    ]
  },
  "items": []
}
```

`weeks` has eight objects. `target_met` is true when `calls_this_week` >= target. `shortfall` is zero when the target is met. `stuck_stage` is a stage code or null.

Each item: `id`, `business_name`, `business_type`, `contact_name`, `mobile`, `vehicle_count`, `tyres_per_year`, `current_supplier`, `stage`, `next_follow_up`, `call_count`, `last_call`, `calls`.

### `POST /pipeline/accounts`

Status 201. Body: `business_name`, `business_type`, `contact_name` optional, `mobile` optional, `vehicle_count` optional, `tyres_per_year` optional, `current_supplier` optional. Response is one account.

### `PATCH /pipeline/accounts/{id}`

Status 200. Any subset of the create fields plus `stage`. Sending `stage: "lost"` clears `next_follow_up`. Sending a non-lost stage when the stored next follow-up is null and the previous stage was lost sets `next_follow_up` to today plus seven days. Response is one account.

### `POST /pipeline/accounts/{id}/calls`

Status 201. Body: `outcome`, `stage`, `follow_up`, `note` optional. Response is one account.

### `PATCH /pipeline/settings`

Status 200. Body: `{"weekly_call_target": 20}`. Response: `{"weekly_call_target": 20}`.

## Frontend

Keep the routes in `frontend/src/routes/index.tsx`. Replace the empty copy in the CRM pages. Types go in `frontend/src/types/crm.ts`. Axios functions go in `frontend/src/services/crm.ts` and use the existing `api` client. User-facing errors go through `errorMessage`.

`CrmLayout` title is "CRM". Tabs are "Enquiries" and "Pipeline", matching the HTML subtabs. The intro sentence about workflows not being built is removed in Task 3.

Pages load their snapshot on mount, show "Loading CRM…" until the first response, and show `errorMessage` with "The API did not respond." when the network fails. A failed save leaves the dialog open and shows the `detail` string.

`AppLayout` keeps `max-w-5xl` except on paths starting with `/crm`, which use the full width. That change is Task 6, when the board needs it. Task 3 can live inside the current width.

No React context is required beyond component state. Do not cache CRM data in `localStorage`.

Display labels and pill colours are a single map in `frontend/src/pages/CRM/labels.ts`, used by both pages.

The weekly chart uses Recharts, which is already installed. One column series, colour `#f26a1b`, height about 170. No second series.

## Error handling and edge cases

- Duplicate mobiles are saved.
- A name that is only spaces is rejected.
- `98470 12345` and `98470-12345` are the same mobile, `9847012345`.
- `09847012345` is rejected. It is not a 10-digit number starting with 6–9 after digits are stripped, because the leading zero remains.
- Mark called is safe to retry.
- Two follow-ups on the same day are both kept.
- An enquiry dated in a previous month is stored and is absent from the default list. Passing `date_from` and `date_to` returns it.
- The source table still shows a source with zero rows.
- Pipeline search with no matches leaves the KPIs unchanged and shows empty columns.
- Dragging a card onto its current column does not write.
- The settings row is created by migration. The API does not create it lazily.
- CRM tests delete CRM rows in their own setup. They do not delete dealer-setup rows.
- Cross-site writes continue to return 403 from the existing middleware.

## Roles

The HTML shows CRM to Owner, Manager, and Counter. Accounts does not see the CRM nav item. Owner and Manager are the intended users of the weekly target. Counter records enquiries and can also open the pipeline, because the HTML does not split the two tabs by role.

This milestone does not enforce that. Anyone who can open the app can open CRM. When staff accounts exist, hide the CRM nav item and refuse `/api/v1/enquiries` and `/api/v1/pipeline` for Accounts. Do not add a user table in these tasks.

## Acceptance for the whole milestone

- A new enquiry with a name and a valid mobile is stored, and the customer tables are unchanged because they do not exist.
- An enquiry without a name or with a bad mobile is refused, and nothing is inserted.
- Mark called and a follow-up show in the history. Not buying closes the enquiry.
- The month list, filters, search, KPIs, source table, and snapshot match the rules above.
- A business can be added, moved through the five stages, and given a call. The weekly target survives a reload.
- Won and open counts do not show an invented rupee amount.
- Sample customers and sample stock are not imported.
- Dealer Setup still loads, saves an expense, skips, resumes, and completes as it does today.
- `pytest` passes, including the existing setup and health tests.
- `npm run lint` and `npm run build` pass.

## Implementation plan

Seven tasks. Each one is independently testable. Do not start a task until the tasks it waits for are accepted. Do not implement a later task inside an earlier prompt.

Shared rules for every prompt:

- Implement only that task.
- Preserve Dealer Setup behaviour and its tests.
- Do not import customers or stock, and do not seed demo enquiries or demo businesses.
- Do not add authentication, billing, simulation, Instagram, Google reviews, or any model integration.
- Follow the field names and error strings in this document.
- Backend rules belong in the service. Routes stay thin.
- After the task, run the tests named in it and stop.

### Task 1: CRM tables

**Functionality.** Add the five tables, checks, indexes, and the single settings row with target 20. No HTTP routes and no page changes.

**Files.** Create `backend/app/models/crm.py` and `backend/alembic/versions/<revision>_add_crm.py`. Modify `backend/app/models/__init__.py`. Test in `backend/tests/test_crm_schema.py`.

**Depends on.** The current head revision `8cb97b2651f5`.

**Database.** The tables in the Database section. No API.

**Tests.** After `alembic upgrade head`, the settings row has target 20. A second settings insert fails the singleton check. An enquiry can be inserted and deleted in the test. A lost enquiry without a reason fails the check. A pipeline account at stage lost with a next follow-up fails the check. Dealer-setup tests still pass.

**Acceptance.** Migration upgrades and downgrades. The app's existing pages and `/api/v1/setup` behave as before.

**Prompt.**

```text
Implement Task 1 from docs/crm-functional-specification.md only.

Add the CRM tables (crm_settings, enquiries, enquiry_calls, pipeline_accounts, pipeline_calls) with the columns, checks, indexes, and the seeded settings row in that document. Put the models in backend/app/models/crm.py, export them from backend/app/models/__init__.py, and add one Alembic revision whose down revision is 8cb97b2651f5.

Do not add API routes, page changes, demo rows, customer tables, or stock import. Do not change Dealer Setup behaviour.

Tests in backend/tests/test_crm_schema.py must prove the settings target is 20, the singleton and lost-enquiry checks hold, and a pipeline account cannot be Lost while a next follow-up is set. Run pytest and confirm the existing setup and health tests still pass. Then stop.
```

### Task 2: Enquiry API

**Functionality.** List, create, mark called, and record a follow-up. Workshop "today" comes from `Asia/Kolkata`.

**Files.** Create `backend/app/utils/dates.py` with `workshop_today() -> date`. Create `backend/app/schemas/crm.py`, `backend/app/repositories/crm.py`, `backend/app/services/crm.py`, `backend/app/api/v1/endpoints/enquiries.py`, and `backend/tests/test_enquiries.py`. Modify `backend/app/api/v1/router.py` to include the router at prefix `/enquiries`.

**Depends on.** Task 1.

**Database.** No new tables. The service reads and writes `enquiries` and `enquiry_calls`.

**Tests.**

- Create with a valid body returns 201, `called` false, and `status` open.
- Missing name, mobile `98470123`, mobile `1234567890`, and tomorrow's date return 422 and insert nothing.
- Mobile `98470 12345` is stored as `9847012345`.
- Two creates with the same mobile both return 201.
- List defaults to this month. An enquiry dated last month is excluded until `date_from` and `date_to` include it.
- Summary counts ignore `called=not` and `q`, while `items` honour them.
- `by_source` has four entries.
- Mark called adds one `called` row. A second mark called stays at one row.
- Follow-up `will_come_in` with `in_3_days` sets `next_follow_up` to today plus 3 and leaves status open.
- `not_buying` without a reason is 422. With `price_too_high` it sets status lost, stores the reason, and clears `next_follow_up`.
- A further follow-up on that enquiry is 409. Mark called on that lost enquiry is also 409.
- Unknown id is 404.
- A cross-site POST with `Sec-Fetch-Site: cross-site` is 403.
- The test deletes the rows it created.

**Acceptance.** The responses match the JSON shapes in the API section. No customer table is referenced.

**Prompt.**

```text
Implement Task 2 from docs/crm-functional-specification.md only.

Add the enquiry API: GET /api/v1/enquiries, POST /api/v1/enquiries, POST /api/v1/enquiries/{id}/mark-called, and POST /api/v1/enquiries/{id}/calls. Use the codes, validation messages, month default, summary rules, and Asia/Kolkata date helper in that document. Put dates in backend/app/utils/dates.py, schemas in backend/app/schemas/crm.py, queries in backend/app/repositories/crm.py, rules in backend/app/services/crm.py, and routes in backend/app/api/v1/endpoints/enquiries.py.

Do not build the React pages. Do not add pipeline routes. Do not import customers or stock. Do not change Dealer Setup.

Cover the cases listed under Task 2 with backend/tests/test_enquiries.py. Run pytest, including the existing setup tests, and stop.
```

### Task 3: Enquiry screens

**Functionality.** Replace the empty Enquiries page with the month list, KPIs, filters, search, new-enquiry dialog, mark called, and the follow-up dialog.

**Files.** Create `frontend/src/types/crm.ts`, `frontend/src/services/crm.ts`, `frontend/src/pages/CRM/labels.ts`, and `frontend/src/pages/CRM/EnquiryDialogs.tsx`. Modify `frontend/src/pages/CRM/CrmLayout.tsx` and `frontend/src/pages/CRM/EnquiriesPage.tsx`. Leave `PipelinePage.tsx` empty.

**Depends on.** Task 2.

**Database.** None.

**Tests.** `npm run lint` and `npm run build`. Manual checks:

- The page loads this month and shows "Nothing here." when there are no rows.
- Save is refused in the dialog for a blank name and for mobile `98470`.
- A valid enquiry appears at the top, Not called, with no extra record anywhere else in the UI.
- Not called / Called / All, the source menu, and search change the table and leave the KPI totals in place.
- Mark called flips that row and does not duplicate when pressed again.
- Not buying with a reason closes the enquiry. The API then refuses another call.
- A failed API shows the returned detail and keeps the dialog open.
- Desktop and a narrow viewport: the table scrolls sideways, the tabs remain usable, and the two lower cards stack.

**Acceptance.** The enquiry workflow in this document can be completed in the browser. Pipeline is still the empty shell.

**Prompt.**

```text
Implement Task 3 from docs/crm-functional-specification.md only.

Build the Enquiries tab so it matches the enquiry list, KPIs, filters, search, new-enquiry dialog, Mark called action, and follow-up dialog in that document. Use the existing Axios client and errorMessage helper. Keep Pipeline as the empty shell.

Use the HTML colours and pill rules on the CRM pages. Do not restyle Dealer Setup, do not add a component library, and do not import customers or stock.

Run npm run lint and npm run build. Then stop for a browser check of the manual cases under Task 3.
```

### Task 4: Pipeline account API and weekly target

**Functionality.** Create and update accounts, list them with the summary except call-derived figures that need call rows, and update the weekly target. Call counts are zero until Task 5. Due and overdue use `next_follow_up`. The week arrays count calls, so they are zeros in this task, and the response shape is already final.

**Files.** Create `backend/app/api/v1/endpoints/pipeline.py` and `backend/tests/test_pipeline.py`. Extend the CRM schema, repository, and service. Register the router.

**Depends on.** Task 1. Task 2's date helper and CRM module layout. It does not require the enquiry UI.

**Database.** No new tables.

**Tests.**

- The first GET returns target 20, eight weeks, and no items.
- Create requires a business name and a business type. Omitted type is 422. Vehicles and tyres default to 0, supplier to "Not known", stage to lead, and next follow-up to today. The form sends `taxi_operator` when the user leaves the default.
- A bad mobile is 422 and inserts nothing. A blank mobile is stored as null.
- Two accounts with the same mobile both succeed.
- PATCH stage to lost clears the next follow-up. PATCH back to lead sets the next follow-up to today plus 7.
- PATCH of the target to 0 is 422 and leaves 20. PATCH to 15 persists.
- An account with next follow-up today counts as due. One with next follow-up yesterday counts as overdue. A lost account does not.
- Open tyres are the sum of accounts not won and not lost.
- Search `q` filters items and does not change the summary.
- Unknown id is 404.
- Cross-site PATCH is 403.

**Acceptance.** Accounts and the target can be managed through the API. The enquiry API still passes its tests.

**Prompt.**

```text
Implement Task 4 from docs/crm-functional-specification.md only.

Add GET /api/v1/pipeline, POST /api/v1/pipeline/accounts, PATCH /api/v1/pipeline/accounts/{id}, and PATCH /api/v1/pipeline/settings. Use the account fields, stage move rules, summary figures, and weekly target in that document. Call rows do not exist yet; call counts and the week chart values are zero, and the JSON shape must already match the document.

Do not build the pipeline page and do not add the call endpoint. Do not change enquiry behaviour or Dealer Setup. Do not seed demo businesses.

Cover the Task 4 cases in backend/tests/test_pipeline.py. Run pytest and stop.
```

### Task 5: Pipeline calls

**Functionality.** `POST /pipeline/accounts/{id}/calls` appends a call and applies the outcome and stage rules. The summary's weekly counts, stuck stage, and last call start using those rows.

**Files.** Extend `backend/app/services/crm.py`, the pipeline route, and `backend/tests/test_pipeline.py`.

**Depends on.** Task 4.

**Database.** Writes `pipeline_calls` and updates the account stage and next follow-up.

**Tests.**

- A call with outcome Interested, stage Contacted, and follow-up In a week sets the stage to contacted and the next date to today plus 7. `call_count` is 1.
- Outcome Won forces stage won even if the body says lead.
- Outcome Lost forces stage lost and a null next follow-up even if the follow-up is In a week.
- Two calls on the same account both remain. `calls_this_week` is 2 when both dates are today.
- A call dated via the stored call date inside the previous window increases `calls_last_week`. The test may insert that row through the service with an explicit date, or the endpoint always uses today and the repository test covers an older date. Prefer one service-level test that writes yesterday's call through the repository and then reads the summary, so the endpoint itself always dates calls today.
- Stuck picks the stage with the most overdue open accounts.
- The largest open account id is the open account with the highest tyres a year.
- Unknown account is 404.

**Acceptance.** The pipeline GET summary matches the call rules. Enquiry tests still pass.

**Prompt.**

```text
Implement Task 5 from docs/crm-functional-specification.md only.

Add POST /api/v1/pipeline/accounts/{id}/calls. A saved call uses today's Asia/Kolkata date. Outcome Won forces stage Won. Outcome Lost forces stage Lost and clears the next follow-up. Other outcomes keep the submitted stage and set the next follow-up from the follow-up choice. Weekly call counts, stuck stage, last call, and the eight week buckets must use these rows.

Do not build the pipeline page. Do not change Dealer Setup or the enquiry screens.

Extend backend/tests/test_pipeline.py with the Task 5 cases. Run pytest and stop.
```

### Task 6: Pipeline board

**Functionality.** Replace the empty Pipeline page with the board, add-business dialog, account dialog, weekly target, KPIs, snapshot, search, and the calls chart. Widen the CRM outlet only.

**Files.** Create `frontend/src/pages/CRM/PipelineBoard.tsx` and `frontend/src/pages/CRM/PipelineDialogs.tsx`. Modify `frontend/src/pages/CRM/PipelinePage.tsx`, `frontend/src/services/crm.ts`, `frontend/src/types/crm.ts`, and `frontend/src/layouts/AppLayout.tsx` so `/crm` is full width and other routes keep `max-w-5xl`.

**Depends on.** Tasks 3, 4, and 5. Task 3 supplies labels and the CRM tab chrome.

**Database.** None.

**Tests.** `npm run lint` and `npm run build`. Manual checks:

- Add business with only a name. The card is in Lead, says Call today, and shows "Not known".
- A filled invalid mobile stays in the dialog with the error.
- Arrows and drag move the card. Dropping on Lost removes the due date. Dragging it back to Lead shows a call date seven days ahead.
- Save call increases the call count and this week's KPI.
- Setting the target to 15 survives a reload. Clearing the input does not change the stored target.
- Won and open KPIs show counts and tyres, not rupees.
- Search hides cards and leaves the KPI numbers the same.
- The enquiry tab still creates an enquiry.
- Setup still opens the expense list and can save a row.
- The board scrolls horizontally on a narrow viewport. Setup on a desktop width is still the centred column it is today.

**Acceptance.** Both CRM tabs are usable. Setup behaviour is unchanged.

**Prompt.**

```text
Implement Task 6 from docs/crm-functional-specification.md only.

Build the Pipeline tab: KPI tiles, weekly call target, add-business dialog, five-column board, drag and arrow moves, account dialog with field corrections and the call form, search, snapshot, and the eight-week Recharts column chart. Follow the sort, Lost, and Won rules in that document. Do not display an invented rupee value.

In AppLayout, use the full content width only when the path starts with /crm. Leave every other page at max-w-5xl. Do not change Dealer Setup behaviour, enquiry rules, or the database schema. Do not seed demo businesses.

Run npm run lint and npm run build. Then stop for a browser check of the manual cases under Task 6, including one Dealer Setup save.
```

### Task 7: Shell brand

**Functionality.** Bring the shared shell into line with the HTML brand so CRM and the rest of the app use the same rail and type. This is visual only.

**Files.** Modify `frontend/index.html` to load Figtree and Poppins, `frontend/src/index.css`, and `frontend/src/layouts/AppLayout.tsx`. Do not change `frontend/src/pages/Setup/` behaviour. Colour classes on setup pages may inherit the new body font and page background. Do not change setup copy, validation, or requests.

**Depends on.** Task 6, so the CRM screens exist before the shell moves.

**Database.** None.

**Tests.** `npm run lint` and `npm run build`. Manual checks: the rail is `#050506`, the wordmark is Black'N'Round, the work surface is `#f1f2f8`, and Setup can still edit an expense, skip, resume, and complete. CRM pills and buttons still match Task 3 and Task 6.

**Acceptance.** The shell matches the HTML brand tokens. Setup's workflow is unchanged.

**Prompt.**

```text
Implement Task 7 from docs/crm-functional-specification.md only.

Update the shared shell to the HTML brand: near-black rail #050506, work surface #f1f2f8, Figtree and Poppins with a system fallback, and the Black'N'Round wordmark. Load the fonts from the same Google Fonts stylesheet the HTML uses. Do not change Dealer Setup copy, validation, API calls, or tests. Do not change CRM rules.

Run npm run lint and npm run build. Then stop for a visual check of the shell, one CRM page, and one Setup save.
```

## Task map

| Task | Delivers | Waits for |
| --- | --- | --- |
| 1 | Tables and the target row | Current migration head |
| 2 | Enquiry API | 1 |
| 3 | Enquiry screens | 2 |
| 4 | Account API and weekly target | 1 and the date helper from 2 |
| 5 | Pipeline calls and live summary counts | 4 |
| 6 | Pipeline board and full-width CRM | 3, 4, and 5 |
| 7 | Shared shell colours and type | 6 |

Tasks 2 and 4 can be reviewed separately. Task 4 does not need Task 3. The browser work starts at Task 3.
