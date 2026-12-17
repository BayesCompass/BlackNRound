# Authentication and role-based access — implementation plan

Date: 16 December 2026. Plan only. No application code, migration, or database record was changed.

Security clarifications added the same day, before implementation: race-safe first-owner bootstrap, origin checks on authenticated writes, session issuance and revocation, FastAPI as the only permission authority, and forced password change after a temporary password. The four roles, their modules, the discount caps, location rules, CRM behaviour, and simulation calculations are unchanged.

Sources: `docs/canonical_product_specification.md`, `docs/html_to_application_gap_analysis.md`, and `imports/reference/black-n-round 3.html` (role table, navigation, staff screen, discount caps, location assignment).

The HTML demonstrates sign-in by picking a person, and its staff form says a person signs in with a mobile number and a one-time code. There is no SMS provider and no password field in the file. This phase still needs a real secret, because the task requires password hashing, logout, and recovery. The plan below uses the mobile number as the login name and a password as the secret. A one-time code can replace the password later without a new user table. The four sample people in the HTML (and their mobiles) are not inserted.

## 1. What exists today

| Piece | Finding |
| --- | --- |
| Auth library | None. `backend/requirements.txt` has FastAPI, SQLAlchemy, Alembic, psycopg, Pydantic, pytest. No password hasher, session library, or token library. |
| Frontend auth | None. `frontend/package.json` has React, React Router, and Axios. No auth package. |
| API client | `frontend/src/services/api.ts` creates Axios with no credentials and no bearer token. |
| Route protection | None. `frontend/src/layouts/AppLayout.tsx` shows all ten links to everyone. The dealer chip is the fixed text “BN / Black'N'Round / Workshop”. |
| Request identity | Endpoints take only `get_db`. No current-user dependency. |
| Security that does exist | `FetchSiteMiddleware` refuses state-changing requests whose `Sec-Fetch-Site` is present and not `same-origin` or `none`. CORS allows credentials for the configured origins. Database errors return 503. |
| Workshop row | `dealer_setups` is one row (`singleton_key` must be true). Steps and expense templates hang off it. There is no dealer identity, no user, and no location. |
| Tests | Pytest points at a database whose name ends in `_test` and refuses the workshop database. Frontend tests mock services. |

CRM, pipeline, simulation, and setup stay as they are until this plan is approved. After approval, those routes gain a role check. Their calculations and tables do not change.

## 2. Architecture

```text
Browser
  login form  →  POST /api/v1/auth/login
  HttpOnly cookie (session id, not the raw secret in JavaScript)
        ↓
FastAPI dependency
  read cookie → hash lookup in user_sessions → user row
  reject missing, expired, revoked, or inactive users
        ↓
Role and location checks in the service, before a response is built
        ↓
PostgreSQL
  users, sessions, locations, assignments, discount caps, activity log
  all tied to the existing dealer_setups row
```

Rules that do not move:

- FastAPI is the only permission authority. The map in section 2 lives in one Python module. `GET /auth/me` copies the signed-in user’s modules, actions, and capabilities from that map into the response. The browser uses that payload for navigation and for hiding buttons. It does not keep a second permission table, and a TypeScript copy is not consulted for a security decision.
- Hiding a nav item does not protect an endpoint. Every protected operation checks the Python map again.
- Sensitive fields are omitted on the server. A later screen must not receive cost or margin and then hide it.
- The owner edits people, roles, locations, and the three discount caps. The owner cannot grant a counter the margin, because that is not an editable permission row.
- Users are deactivated, not deleted. Historical rows keep the user id.
- There is always one active owner. The check runs inside the same transaction as the change, with the workshop row locked.

### Role matrix

| Role | Modules | Settings | Cost, margin, supplier bills | Discount cap | User admin |
| --- | --- | --- | --- | --- | --- |
| Owner | All ten | Business, locations, suppliers, staff | Yes | 15% | Yes |
| Manager | Dashboard, Billing, CRM, Complaints, Products, Inward, Analytics, Simulation | Suppliers only | Yes | 10% | No |
| Counter | Billing, CRM, Complaints, Analytics (Stock only) | None | No | 5% | No |
| Accounts | Products, Inward, Analytics (Stock only), Accounts & GST | Suppliers only | Supplier bills yes. Selling-price cost and margin no. | 0% | No |

Accounts cannot change a price and cannot give a discount. Counter cannot see landing cost, margin, GMROI, stock value, or a supplier invoice. Owner and manager can. The HTML stock screen shows value to anyone who can open it. This plan follows the written role rule, not that demo figure: counter stock analytics is quantity and availability.

Module keys used by both the API and the nav:

| Key | Owner | Manager | Counter | Accounts |
| --- | --- | --- | --- | --- |
| dashboard | yes | yes | | |
| billing | yes | yes | yes | |
| crm | yes | yes | yes | |
| complaints | yes | yes | yes | |
| products | yes | yes | | yes |
| inward | yes | yes | | yes |
| analytics | full | full | stock | stock |
| simulation | yes | yes | | |
| accounts | yes | | | yes |
| settings | full | suppliers | | suppliers |

Existing routes, once this phase is applied:

| Route | Who |
| --- | --- |
| `GET /api/v1/health` | Anyone, including a signed-out browser |
| Auth routes in section 6 | As listed there |
| Setup reads | Owner and manager. The dashboard and the forecast expense hint need them. |
| Setup writes | Owner. The wizard is an owner control in the HTML. |
| Enquiries and pipeline | Owner, manager, counter |
| Forecast and buy-ahead | Owner, manager |

A role that is not in the list gets 403 even if they type the URL. Simulation and CRM formulas are unchanged.

## 3. Database

One Alembic revision after `5b47c01cdf29`. It does not edit CRM or simulation tables. It does not insert the HTML’s sample staff.

The workshop is the existing `dealer_setups` row. Users and locations point at `dealer_setups.id`. No second dealer table.

### `locations`

| Column | Rule |
| --- | --- |
| `id` | Primary key |
| `dealer_setup_id` | Foreign key to `dealer_setups.id`, cascade only if the workshop row itself were removed. Not nullable. Indexed. |
| `code` | Short stable code, unique per workshop. The first row uses `SHOP`. |
| `name` | Required. The first row is named Shop. The owner can rename it later. |
| `location_type` | `store` or `godown` |
| `is_main` | The main store is true. A check, plus a partial unique index, allows only one main store per workshop. |
| `is_active` | Default true. Inactive locations stay for history. |
| `created_at`, `updated_at` | Timestamps |

The revision inserts that one Shop row for the existing setup. It does not copy addresses, rents, or stock from the HTML. Running cost and opening stock stay out of this phase. They belong to the Settings location screen.

### `users`

| Column | Rule |
| --- | --- |
| `id` | Primary key |
| `dealer_setup_id` | Foreign key, not nullable |
| `name` | 1–120 characters |
| `mobile` | Exactly 10 digits, first digit 6–9, unique. Stored as text. |
| `email` | Optional, unique when present |
| `role` | `owner`, `manager`, `counter`, or `accounts` |
| `password_hash` | scrypt string. Never selected into a response model. |
| `password_set_at` | Timestamp |
| `must_change_password` | Default false. True when an owner creates the user or resets the password. The first owner’s own bootstrap password is chosen by them and does not set this flag. |
| `all_locations` | True means every active location. False means only `user_locations`. |
| `is_active` | Default true |
| `created_at`, `updated_at`, `deactivated_at` | Timestamps. `deactivated_at` is null while active. |

There is no delete of a user. The one-active-owner rule is enforced in the database and again in the service. A `BEFORE UPDATE OR DELETE` trigger on `users` counts rows with `role = 'owner'` and `is_active` after the statement, using the same transaction. If that count would be zero, the trigger raises and the transaction rolls back. Inserting the first owner is allowed, because the count moves from zero to one. Inserting a non-owner while no active owner exists is rejected. The service still locks `dealer_setups` and checks before it writes, so the API can return 409 with a clear message instead of a trigger error. The trigger is what stops a later code path, or a direct SQL update, from removing the last owner.

Mobile uniqueness is the login name. Duplicate mobiles, which CRM allows on enquiries, are not allowed on users.

### `user_locations`

| Column | Rule |
| --- | --- |
| `user_id` | Foreign key to `users.id`. Restrict on delete, so a user row cannot disappear out from under an assignment. |
| `location_id` | Foreign key to `locations.id`. Restrict. |
| Primary key | `(user_id, location_id)` |

If `all_locations` is true, this table is empty for that user. If it is false, the service requires at least one row in the same transaction. A location that is inactive cannot be newly assigned.

### `user_sessions`

| Column | Rule |
| --- | --- |
| `id` | Primary key |
| `user_id` | Foreign key, restrict |
| `token_hash` | Unique SHA-256 hex of the raw token. The cookie holds the raw token once. The database never stores it. |
| `created_at`, `expires_at`, `revoked_at` | `expires_at` is 12 hours after `created_at`. Traffic does not extend it. A shared counter desk should not stay signed in for days. |
| `user_agent` | Truncated text, optional |

Issuance uses `secrets.token_urlsafe(32)`, which draws from the operating system’s cryptographic generator. The lookup hashes the cookie with SHA-256 and selects the row. A high-entropy token does not need a slow password hash. Comparison of the stored hash uses `hmac.compare_digest`.

A session is accepted only when `revoked_at` is null, `expires_at` is in the future, and the user is active. Any other state returns 401 and clears the cookie. Logout sets `revoked_at` on that row and clears the cookie in the same response. Presenting the same cookie again finds the revoked row and does not create a new session. Deactivation sets `revoked_at` on every session for that user in the same transaction as `is_active = false`. A password change revokes every other session for that user and keeps the session that submitted the change. An owner reset revokes all of that user’s sessions. Expired rows can be deleted by a later cleanup. They are not required for the audit.

### `discount_limits`

One row per workshop, foreign key unique on `dealer_setup_id`.

| Column | Default |
| --- | --- |
| `owner_percent` | 15 |
| `manager_percent` | 10 |
| `counter_percent` | 5 |
| `accounts_percent` | 0, and the service rejects any change to it |

Each editable cap is a number from 0 to 100, and a lower role’s cap cannot be stored above the owner cap. The HTML’s settings form edits owner, manager, and counter only.

### `activity_log`

| Column | Rule |
| --- | --- |
| `id` | Primary key |
| `dealer_setup_id` | Foreign key |
| `actor_user_id` | Foreign key to `users.id`, restrict, nullable only for the first-owner bootstrap |
| `action` | Short code: `user.created`, `user.updated`, `user.deactivated`, `user.reactivated`, `user.role_changed`, `user.locations_changed`, `user.password_reset`, `discount.updated`, `auth.login`, `auth.logout`, `auth.login_failed` |
| `subject_user_id` | Nullable foreign key, restrict |
| `detail` | Short text. No password, hash, or session token. |
| `created_at` | Timestamp |

Login failures record the mobile and the reason code, not the password. This table is append-only in the API. There is no update or delete route.

### Password hashing

Use the stdlib `hashlib.scrypt` so this phase does not add a package. Parameters: `n=2**14`, `r=8`, `p=1`, a random 16-byte salt per password, stored inside the hash string. Verification uses `hmac.compare_digest`. A new hash is written when the user changes the password. Old sessions for that user are revoked except the session that performed the change.

### Bootstrap

The migration does not insert a person. `POST /api/v1/auth/bootstrap` accepts name, mobile, and password and creates the first owner with `all_locations` true. The password is chosen by that person at that moment. It is not read from the repository or from the HTML. `must_change_password` stays false, because they just chose it.

The route is race-safe. Two requests that arrive while `users` is empty cannot both insert:

1. Open a transaction.
2. `SELECT id FROM dealer_setups WHERE singleton_key IS TRUE FOR UPDATE`. This locks the single workshop row. The other request blocks on this lock. There is no check of the user count before the lock.
3. `SELECT count(*) FROM users` inside the same transaction. If the count is not zero, roll back and return 409. The body says bootstrap has already been completed. It does not describe the existing user.
4. If the count is zero, insert one owner, the discount-limit row, and the activity row.
5. Commit. The lock is released only then. The waiting request then runs step 3, sees a count of one, and returns 409.

A request that arrives after commit also takes the lock, sees a count above zero, and returns 409. The trigger in the users section rejects a follow-up insert that would run without an active owner, and it rejects any later update that would leave none. The service does not catch a unique accident and turn it into a second owner. The only successful bootstrap response is the one that committed the first row.

## 4. API

All paths are under `/api/v1`. The session cookie is named `bnr_session`. Axios sends `withCredentials: true`. The raw token is not written to `localStorage` or `sessionStorage`.

Cookie flags are set by the server, not by the browser script:

| Setting | Development | Production |
| --- | --- | --- |
| `HttpOnly` | yes | yes |
| `SameSite` | `Lax` | `Lax` |
| `Secure` | no, so `http://127.0.0.1` can store it | yes |
| `Path` | `/` | `/` |
| `Domain` | omitted, so the cookie is host-only | omitted |

`COOKIE_SECURE` in the environment selects the column. Production configuration sets it true. The local `.env` leaves it false. The server does not infer this by comparing `Origin` with `Host`. Behind the published-app proxy those values are the proxy’s upstream address, and that comparison would reject the app’s own pages.

Authenticated `POST`, `PUT`, `PATCH`, and `DELETE` are protected in this order:

1. `FetchSiteMiddleware` stays as it is. If `Sec-Fetch-Site` is present and is not `same-origin` or `none`, the write is 403 before a session is read. A request that simply lacks the header is not rejected by this middleware.
2. If the caller has a session and the method is a write, `Origin`, when present, must be one of the configured allowed origins (`CORS` origins, unless `AUTH_ALLOWED_ORIGINS` is set). The check is against that list. It is not a comparison with `Host` or with the request URL. A present `Origin` that is not on the list is 403.
3. If `Sec-Fetch-Site` is `same-origin`, `Origin` must also be present and on the list. A browser sends both. A non-browser client that omits both, such as the test client, is still subject to the session check.
4. The session cookie must be valid, as in the session section. Then the route’s permission dependency runs.

A forged page on another site cannot complete a write: the browser marks it cross-site, the middleware rejects it, and `SameSite=Lax` withholds the cookie from that cross-site POST. `HttpOnly` stops a script on the page from reading the token.

| Method and path | Who | Behaviour |
| --- | --- | --- |
| `POST /auth/bootstrap` | Signed out, and only while there are no users | Creates the first owner. 409 after that. |
| `POST /auth/login` | Signed out | Body: mobile, password. 401 on a bad pair, with the same message for unknown mobile and bad password. 403 if the user is inactive. Sets the cookie. Writes `auth.login` or `auth.login_failed`. |
| `POST /auth/logout` | Signed in | Revokes this session and clears the cookie. |
| `GET /auth/me` | Signed in, including when a password change is required | Id, name, role, all-locations flag, location ids, discount cap, `must_change_password`, `modules`, `actions`, and `capabilities`. Copied from the Python map for this role. No hash. |
| `POST /auth/change-password` | The signed-in user, including one who must change a temporary password | Current password and new password. This is the only application route allowed while `must_change_password` is true, besides logout and `/auth/me`. |
| `GET /users` | Owner | Staff list. |
| `POST /users` | Owner | Name, mobile, optional email, role, all-locations or location ids. The server generates a temporary password, stores only its hash, sets `must_change_password`, and returns the temporary password once in the response body. An owner may instead send a password of at least 12 characters. That value is hashed and is not returned. Neither value is written to the log or to `activity_log`. |
| `PATCH /users/{id}` | Owner | Name, email, role, locations, active flag. Cannot deactivate or demote the last active owner. Cannot change the owner’s own role away from owner if they are the last one. |
| `POST /users/{id}/reset-password` | Owner | Generates a temporary password, stores only the hash, sets `must_change_password`, revokes all of that user’s sessions, and returns the temporary password once. The activity row records that a reset happened and does not contain the password. |
| `GET /locations` | Any signed-in user | Id, name, type, active, main. Used for assignment and, later, for stock filters. No running cost in this phase. |
| `POST /locations` | Owner | Name and type. Not the full godown form. |
| `PATCH /locations/{id}` | Owner | Name, type, active. The main store cannot be deactivated or deleted. |
| `GET /settings/discount-limits` | Owner | The four caps. |
| `PUT /settings/discount-limits` | Owner | Owner, manager, and counter caps. Accounts stays 0. |
| `POST /access/discount-check` | Owner, manager, counter | Body: percent. 200 if `percent` is within the caller’s cap. 403 if it is over. Accounts receives 403 for any positive percent and 200 for zero. Billing will call the same function. It does not trust this as a substitute for checking again when the bill is saved. |
| `GET /activity` | Owner | Recent staff and sign-in events. |

Unauthorized means:

| Situation | Status |
| --- | --- |
| No cookie, bad cookie, expired or revoked session | 401 |
| Signed in, wrong role, or a field the role must not see | 403 |
| Inactive user, including a session that was valid until deactivation | 401, and the session is revoked |
| Last owner would be removed or demoted | 409 |
| Validation | 422 |

A direct call with `curl` and no cookie is 401 on every protected route. A counter cookie on `POST /api/v1/simulation/forecast` or `GET /api/v1/users` is 403. An accounts cookie on enquiries is 403. A manager cookie on user creation is 403.

`GET /auth/me` is the only permissions payload the browser receives. There is no second endpoint and no checked-in TypeScript permission map. While `must_change_password` is true, `modules` is empty so the shell cannot open a module. The Python dependency still rejects those routes with 403 and the code `password_change_required`. After a successful change, `/auth/me` returns the role’s real modules.

### Password change and recovery

- A signed-in person who knows the current password uses `POST /auth/change-password`. This includes a person who just signed in with a temporary password. The change screen is available to that user without an owner sitting beside them.
- Until that change succeeds, CRM, simulation, setup, staff, and every other module route return 403. Logout and `/auth/me` stay available.
- A person who does not know the current password asks the owner. The reset route issues a new temporary password, and the person’s next login lands on the change screen.
- The temporary password exists in the create or reset response and nowhere else. Application logs, the activity detail, and exception text must not include the request body of those routes.
- Email reset is not in this phase. The HTML collects an optional email and does not send mail. Adding mail would need a provider this workshop does not have.
- The bootstrap owner who loses the password is a hosting recovery: a one-off command against the isolated or workshop database, run by the operator, not an API. The plan does not put that command in the repository as a default password.

### Login throttling

Failed attempts are counted in `activity_log` for that mobile. After 5 failures in 15 minutes, login returns 429 until the window passes. The count lives in PostgreSQL so a second API process sees it. The response does not say whether the mobile exists.

## 5. How enforcement works

One dependency, `get_current_user`, reads the cookie and loads the user. It rejects a missing, unknown, expired, or revoked token, and an inactive user. If `must_change_password` is set, only the change-password, logout, and profile routes pass. Every other protected route declares `require_module(...)` or `require_owner` in the same Python module as the matrix. Those dependencies call `get_current_user` and then the map. A route that forgets the declaration fails the inventory test below. The frontend never supplies the decision.

Location checks are a second dependency, ready before billing and stock exist:

```text
assert_location(user, location_id)
  active location, same workshop
  user.all_locations or a user_locations row
  otherwise 403
```

List endpoints that later return stock, bills, or purchases call `visible_location_ids(user)` and put that filter in the query. A counter assigned to Shop does not receive Godown rows by asking for them. Tests in this phase call the dependency with a fake location id. They do not build billing.

Discount checks are a function, `assert_discount(user, percent)`, used by the preview route now and by bill save later. The cap is read from `discount_limits` inside the transaction that will one day save the bill. A stale cap on the screen is not accepted.

Field stripping is per response model, not per table. When a product or stock route is added, the counter schema has no cost or margin attribute. Accounts product reads have no selling-cost or margin attribute. Accounts purchase reads include supplier amounts. This phase does not add those product routes. It adds the helpers and tests them with a small internal function so the rule exists before the screens.

Setup, CRM, and simulation routes gain the role dependency only. Request and response bodies stay the same for an allowed role.

## 6. Frontend

The login page is a new route, `/login`, drawn with the canonical light card: white surface, `#23253a` text, orange primary button, Figtree and Poppins. It asks for mobile and password. It does not offer “sign in as” the sample staff. Errors use the API message. After success, the app loads `GET /auth/me` and goes to the first module that role may open.

While `users` is empty, the same page offers the first-owner form and posts to bootstrap. That form disappears once a user exists.

The shell:

- Asks `/auth/me` on load. 401 shows the login page. The nav, the staff actions, and the discount form read `modules`, `actions`, and `capabilities` from that response. There is no local table of who may open a module.
- Renders only the nav items in `me.modules`. Stock-only analytics still uses the Analytics label, and the page itself will later show only the Stock subtab. In this phase the Analytics route stays the placeholder, visible just to roles whose `/auth/me` payload includes analytics.
- A typed URL outside the role shows a short “You can’t open this” card. It does not mount the module.
- The dealer chip becomes the HTML shape: initials, the workshop label “Black'N'Round” until business details exist, and “{name} · {Role}” on the second line. The chip opens a small menu with change password and log out. It does not list other users.
- Axios uses `withCredentials: true`. A 401 clears the local user and shows login. A 403 shows the message and stays on an allowed page.
- When `must_change_password` is true, the only screen is change password.

Staff administration is an owner page at `/settings/staff`, using the HTML table: name, mobile, role, works in, status, edit, switch off. The page is shown only when `/auth/me` includes the staff action. Add user matches the HTML fields. The temporary password is shown once from the response, for the owner to pass on, and the form does not keep it. Location chips are All locations, or one or more active locations. The discount caps are a small owner form on the same page, with accounts fixed at 0. The activity list sits under the table, as the HTML’s log does.

Manager and accounts do not get this page. Their Settings entry is absent until the supplier module exists. The current expense wizard moves behind the owner check. A manager who could open `/setup` today will get the forbidden card. That is the HTML rule, not a change to expense maths.

No token, password, or permission map is written to `localStorage` or `sessionStorage`. The cookie is the session. `/auth/me` is fetched again when the shell loads.

This phase does not repaint CRM or Simulation. The gap analysis still wants the light work surface as its own change.

## 7. Security

- Passwords and session tokens are hashed at rest. Logs, traces, and the activity detail never contain a password, a hash, a raw session token, or a temporary password.
- Login errors do not reveal which half failed.
- The cookie is `HttpOnly` and `SameSite=Lax`. `Secure` is on only when `COOKIE_SECURE` is true. The existing `Sec-Fetch-Site` check remains. Authenticated writes also require a present `Origin` on the allowlist when the browser identifies the request as same-origin. See section 4.
- An expired session, a revoked session, and a session presented again after logout fail closed with 401. Deactivation revokes sessions in the same transaction. A password change revokes the other sessions.
- The last owner cannot be switched off or given another role. The trigger and the locked service check both refuse it.
- Deactivation does not delete or rewrite CRM rows, expense rows, or the future bill rows that will store `created_by`.
- Bootstrap returns 409 once any user exists, including when two requests race.
- Throttling is in the database.
- The route inventory test imports the FastAPI app, walks every `/api/v1` route, and reads the dependency markers. `GET /health`, `POST /auth/bootstrap`, and `POST /auth/login` are the only routes allowed to omit a session. Every other route must name `require_module` or `require_owner`, or be the explicit password-change, logout, or profile exception. A new endpoint without that marker fails the test. The test does not read the frontend.

## 8. Tests

All backend tests keep using the isolated database from `backend/tests/conftest.py`. They must not point at the workshop database. New fixtures create users inside that test database and roll them back with the existing test cleanup. No test uses a real person’s mobile.

| Case | Expectation |
| --- | --- |
| Login with the right password | 200 and a cookie. `GET /auth/me` returns the role. |
| Wrong password, unknown mobile | Both 401, same message. |
| Sixth failure in 15 minutes | 429 |
| Password stored | The `password_hash` column is not the password. A second hash of the same password differs because the salt differs. |
| No cookie on CRM, setup, simulation, users | 401 |
| Counter calls simulation, users, setup write, forecast | 403 |
| Accounts calls enquiries and pipeline | 403 |
| Manager calls user create and discount update | 403 |
| Owner calls those routes | 200 or the existing validation result |
| Counter response helper | A sample cost payload drops cost and margin |
| Accounts response helper | Selling margin is dropped. A supplier amount is kept |
| Discount | Counter at 5% passes. 5.01 fails. Accounts at 0 passes only for 0. A manager at the stored cap passes, and the stored cap is what the owner saved, not a hardcoded 10, if the owner changed it. |
| Location helper | `all_locations` sees both ids. A Shop-only user who asks for the other id is denied. |
| Deactivate | Later login is 403. An old cookie becomes 401. Enquiry rows that tests attach by user id remain. |
| Last owner | Deactivate and role change return 409. A second owner can be deactivated. |
| Change password | Wrong current password fails. Success revokes the other session. The session that sent the change still works. |
| Temporary password | Create and reset store a hash, set `must_change_password`, and leave the password out of `activity_log`. A second route returns 403 with `password_change_required` until the change route succeeds. |
| Logout reuse | The same cookie after logout is 401, and `user_sessions.revoked_at` is set. |
| Deactivated session | A cookie that was valid before deactivation is 401, and the row is revoked. |
| Origin | An authenticated POST with an `Origin` outside the allowlist is 403. A cross-site `Sec-Fetch-Site` is 403. A same-origin write with an allowed `Origin` reaches the role check. |
| Bootstrap | First call creates one owner. A later call is 409. Two overlapping transactions, using two connections, produce one owner and one 409. |
| Route inventory | Every protected route declares a marker. A fixture route without one fails the test. |

Frontend tests, with the service mocked:

- Login shows an error and does not navigate.
- A counter nav has Billing, CRM, Complaints, and Analytics, and not Simulation or Accounts.
- A direct `/simulation` render for a counter shows the forbidden card.
- The dealer chip shows the person’s name and role.
- A 401 from the profile request shows the login page.

Existing CRM and simulation API tests sign in as an owner through the fixture before their current assertions. Their expected JSON does not change.

## 9. Implementation order

After approval, and not before:

1. Models, the Alembic revision, and the Shop location row.
2. Password hashing, session cookie, bootstrap, login, logout, and `/auth/me`.
3. The role map and dependencies. Apply them to health’s neighbours: setup, enquiries, pipeline, forecast, buy-ahead.
4. Update the existing API tests to sign in as owner, and add the 401 and 403 cases.
5. User administration, location assignment, discount caps, activity log, and the last-owner rule.
6. Location and discount helpers, with tests, and no billing module.
7. Login page, nav filter, dealer chip, password change, and the owner staff page.
8. Frontend tests for the nav and the chip.

Out of this phase: business-details form, supplier screen, full location costs, billing, complaints, products, the light-theme repaint of CRM and Simulation, and any assistant.

## 10. What this plan will not do

- It will not import the HTML staff or the sample dealer.
- It will not store sessions in the browser beyond the HttpOnly cookie.
- It will not treat a hidden button as permission.
- It will not delete a user to remove their access.
- It will not change a CRM or simulation formula.
- It will not keep a second permission map in the frontend.
- It will not log a temporary password or accept two racing bootstrap requests as two owners.
