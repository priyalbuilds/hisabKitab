# Low-Level Design — Hisab Kitab

This document describes the current implementation in `backend/`, `frontend/`, and `database/`. It records how the code works today; it does not describe planned features.

---

## 1. Module layout

| File | Contents |
|---|---|
| `backend/main.py` | FastAPI setup, login middleware, Pydantic request models, page and API routes, direct SQLite queries, and monthly analytics |
| `backend/auth.py` | Password hashing, account creation, signed session creation and checks, logout invalidation, and assignment of older records |
| `backend/database.py` | SQLite file location, connections, table creation, indexes, and upgrades to older database files |
| `backend/categories.py` | Allowed category names and category spelling normalization |
| `frontend/login.html` | Login and account setup page |
| `frontend/auth.js` | Login, setup, registration, and account status requests |
| `frontend/auth-ui.js` | Dashboard logout and expired-session behavior |
| `frontend/index.html` | One-page dashboard with Overview, Expenses, and Income tabs |
| `frontend/app.js` | Dashboard API requests, expense and income forms, search, pagination, chart, and rendering |
| `frontend/styles.css` | Dark theme, layout, and responsive styles |
| `database/hisabkitab.db` | Local SQLite data file, created when the app starts |

The application starts as `backend.main:app`. On startup, `startup()` creates or updates tables, initializes account tables, and assigns records without an owner to the first account.

---

## 2. Database schema

`get_connection()` opens `database/hisabkitab.db`, sets `sqlite3.Row` as the row factory, and returns the connection.

### 2.1 `app_users`

| Column | Type | Constraints | Meaning |
|---|---|---|---|
| `id` | INTEGER | Primary key, autoincrement | Account ID |
| `username` | TEXT | Unique, not null, case-insensitive | Sign-in name |
| `password_hash` | TEXT | Not null | PBKDF2 round count, salt, and hash |
| `session_version` | INTEGER | Not null, default 0 | Invalidates previously issued session tokens |

### 2.2 `expenses`

| Column | Type | Constraints | Meaning |
|---|---|---|---|
| `id` | INTEGER | Primary key, autoincrement | Expense ID |
| `user_id` | INTEGER | Nullable for old rows | Owning account |
| `title` | TEXT | Not null | Expense description |
| `amount` | REAL | Not null | Expense amount |
| `category` | TEXT | Not null | One allowed expense category |
| `date` | TEXT | Not null | ISO date |
| `payment_method` | TEXT | Nullable | UPI, card, cash, or another label |
| `currency` | TEXT | Not null, default `INR` | Kept for old records and database compatibility |
| `notes` | TEXT | Nullable | Extra information |

### 2.3 `incomes`

| Column | Type | Constraints | Meaning |
|---|---|---|---|
| `id` | INTEGER | Primary key, autoincrement | Income ID |
| `user_id` | INTEGER | Nullable for old rows | Owning account |
| `source` | TEXT | Not null | Where the income came from |
| `amount` | REAL | Not null | Income amount |
| `currency` | TEXT | Not null, default `INR` | Kept for old records and database compatibility |
| `date` | TEXT | Not null | ISO date |
| `notes` | TEXT | Nullable | Extra information |

### 2.4 `auth_settings`

| Column | Type | Constraints | Meaning |
|---|---|---|---|
| `id` | INTEGER | Primary key, only value 1 | Single settings row |
| `signing_key` | TEXT | Not null | Random key used to sign and verify session tokens |

### 2.5 `user_preferences`

| Column | Type | Constraints | Meaning |
|---|---|---|---|
| `user_id` | INTEGER | Primary key | Account whose preferences are stored |
| `currency` | TEXT | Not null, default `INR` | Existing preference field; the current page does not offer currency selection |

### 2.6 Indexes and upgrades

`idx_expenses_owner_date` and `idx_incomes_owner_date` index `(user_id, date)`. `create_tables()` uses `CREATE TABLE IF NOT EXISTS`. It also checks older expense and income tables and adds missing `user_id` or `currency` columns. There are no declared foreign-key constraints between the record tables and `app_users`; routes scope record queries by `user_id`.

---

## 3. Route table

The login middleware allows `/static/*`, `/login`, `/auth/status`, and `/auth/*` without a session. Other pages and data routes require a valid session. An unauthenticated browser page request is redirected to `/login`; an unauthenticated API request receives `401` JSON.

| Method | Path | Handler | Access | Success |
|---|---|---|---|---|
| GET | `/login` | `login_page` | Public | `login.html` |
| GET | `/` | `home_page` | Signed in | `index.html`; otherwise redirect to login |
| GET | `/auth/status` | `account_status` | Public | Setup and authentication status |
| POST | `/auth/setup` | `setup_first_account` | Public | Creates the first account; `409` if one already exists |
| POST | `/auth/register` | `register_account` | Public | Creates an account and signs it in |
| POST | `/auth/login` | `login` | Public | Sets session cookie; invalid credentials return `401` |
| POST | `/auth/logout` | `logout` | Public middleware path | Invalidates that account's sessions and clears cookie |
| GET | `/expense-categories` | `list_expense_categories` | Signed in | Allowed category names |
| POST | `/expenses` | `create_expense` | Signed in | `201`, saved expense |
| GET | `/expenses` | `list_expenses` | Signed in | Page of filtered expenses plus total, limit, and offset |
| PUT | `/expenses/{expense_id}` | `edit_expense` | Signed in | Updated expense; `404` if not owned or missing |
| DELETE | `/expenses/{expense_id}` | `remove_expense` | Signed in | `204` |
| GET | `/analytics` | `get_analytics` | Signed in | Monthly totals and category totals |
| GET | `/income` | `list_income` | Signed in | Income entries for the account |
| POST | `/income` | `add_income` | Signed in | `201`, saved income entry |
| PUT | `/income/{income_id}` | `edit_income` | Signed in | Updated income entry |
| DELETE | `/income/{income_id}` | `remove_income` | Signed in | `204` |
| GET | `/preferences` | `get_preferences` | Signed in | Existing preferences row, creating its default if needed |

FastAPI's `/docs` page is available after signing in. The request models are used by the JSON API; the frontend sends same-origin requests so the browser includes the session cookie.

---

## 4. Function reference

### 4.1 Authentication

```python
create_user(username, password) -> int | None
```

Trims the username, creates a random 16-byte salt, hashes the password with PBKDF2-HMAC-SHA256 using 310,000 rounds, and inserts the account. A case-insensitive duplicate username returns `None`.

```python
verify_user(username, password) -> dict | None
```

Loads the username, derives a hash using the stored salt and round count, and compares with `hmac.compare_digest`. If the username does not exist, it performs a dummy PBKDF2 operation and returns `None`.

```python
make_session(user_id) -> str | None
get_session_user(token) -> dict | None
```

The token contains the user ID, current `session_version`, issue time, and seven-day expiry. The token is signed with HMAC-SHA256 using the key stored in `auth_settings`. The session cookie is `HttpOnly` and `SameSite=Lax`. `invalidate_sessions()` increments the account's version, invalidating tokens from older sessions.

### 4.2 Expense filters

`expense_conditions()` builds the SQL conditions and matching values for optional start date, end date, category, minimum amount, and search term. Search checks title, notes, category, date, and payment method with `LIKE`.

`list_expenses()` runs one count query and one page query. The default page size is 50, allowed page sizes are 1–200, and offset cannot be negative. Results are ordered by date and ID descending. Both queries include the signed-in user's ID.

### 4.3 Monthly analytics

`month_dates()` returns the first and last ISO dates for a month. `get_analytics()` uses direct SQLite aggregate queries to:

1. Read current-month INR expense total and income total for the signed-in account.
2. Read the previous-month INR expense total.
3. Group current-month INR expenses by category.
4. Calculate percentage change when previous-month spending is greater than zero; otherwise return `null`.
5. Estimate month-end spending as `current spend / days elapsed * days in month`.
6. Return donation at 10% and savings at 20% of current-month INR income.

These recommendations are response values only; they do not add records.

---

## 5. Request logic in detail

### 5.1 First account setup

1. The login page calls `GET /auth/status`.
2. If `setup_required` is true, the page offers initial account setup.
3. `POST /auth/setup` checks that no account exists; otherwise it returns `409`.
4. `create_account()` creates the account, sets the session cookie, and assigns any older records with a null `user_id` to the first account.

`POST /auth/register` can also create accounts after setup. Usernames must be 3–60 characters and passwords 10–200 characters according to `AccountInput`.

### 5.2 Login

1. The browser sends username and password to `POST /auth/login`.
2. `verify_user()` checks the stored password hash.
3. If it fails, the route returns `401` with the same message for an unknown username or a wrong password.
4. If it succeeds, `set_login_cookie()` creates a signed session and sets it in the response.

### 5.3 Create an expense

1. `app.js` collects form fields and sends JSON to `POST /expenses`.
2. The login middleware validates the cookie and sets `request.state.user`.
3. Pydantic checks field types and ranges; `clean_expense_data()` trims the title and normalizes the category.
4. The route adds the authenticated account ID and converts the date to ISO text.
5. The route inserts the expense with a cursor, commits, and reads the inserted row.
6. The browser reloads the expense page and dashboard analytics.

### 5.4 Edit or delete an expense

`PUT /expenses/{expense_id}` accepts any subset of expense fields. It builds a `SET` clause from the supplied fields, converts a supplied date to ISO text, and updates only a row matching both the expense ID and account ID. An empty update returns `400`; a missing or unowned row returns `404`. `DELETE /expenses/{expense_id}` matches both the expense ID and account ID and returns no response body on success.

### 5.5 Add income and update analytics

`POST /income` accepts a source, positive amount, date, and optional notes. The route adds the authenticated account ID and saves the entry. After a successful income change, the frontend reloads the income list and overview, updating the monthly donation and savings suggestions.

---

## 6. Validation rules

| Input | Rule | Where enforced | Result |
|---|---|---|---|
| Username | 3–60 characters | `AccountInput` | Pydantic `422` if invalid |
| Password | 10–200 characters | `AccountInput` | Pydantic `422` if invalid |
| Username | Trimmed and unique without case sensitivity | `create_account()`, SQLite unique constraint | `409` when already used |
| Expense title | 1–120 characters; whitespace-only values rejected and trimmed | `ExpenseInput` / `ExpenseChanges` | Pydantic `422` |
| Expense amount | Finite number greater than zero | `ExpenseInput` / `ExpenseChanges` | Pydantic `422` |
| Expense category | Must match an allowed category; case-insensitive then stored with standard spelling | `clean_expense_data()` and `normalize_expense_category()` | `422` |
| Expense date | Valid date | Pydantic `date` field | Pydantic `422` |
| Payment method | Optional, at most 60 characters | Expense request models | Pydantic `422` |
| Notes | Optional, at most 1,000 characters | Expense and income request models | Pydantic `422` |
| Income source | 1–120 characters; whitespace-only values rejected and trimmed | `IncomeInput` and `clean_income_data()` | Pydantic or HTTP `422` |
| Income amount | Finite number greater than zero | `IncomeInput` | Pydantic `422` |
| Expense filters | `min_amount >= 0`, `1 <= limit <= 200`, `offset >= 0` | FastAPI `Query` declarations | Pydantic/FastAPI `422` |
| Record ownership | Record must belong to the signed-in account | SQL conditions in each route | `404` if no owned record matches |

---

## 7. Frontend contracts

`index.html` contains one dashboard page with three tabs. `app.js` expects API results in these forms:

- `GET /expenses` returns `{items, total, limit, offset}`.
- `GET /analytics` returns month, income, recommendations, spent, previous-month spending, percentage change, month-end estimate, and category totals.
- `GET /income` returns a list of income rows.
- `GET /expense-categories` returns a list of category names.

The chart is drawn in the browser using CSS `conic-gradient`; no chart library is required. User-entered values placed into HTML text are escaped by `escapeHTML()`.

---

## 8. Known limitations

- Amount columns use SQLite `REAL` and Python floats, not integer paise or a decimal money type.
- The app uses SQLite and is designed for a small project; it is not configured for multiple service instances sharing a database.
- The session signing key is stored in the SQLite database, so deleting the database signs users out.
- There is no explicit CSRF token. The app uses an `HttpOnly`, `SameSite=Lax` cookie and same-origin JSON requests.
- Registration remains available after the first account is created.
- The income list endpoint does not currently have pagination or filters.
- Older non-INR records remain stored but are excluded from monthly analytics; no currency conversion is performed.
- The repository does not currently include an automated test suite.

---

## 9. Related documents

- [High-Level Design](HLD.md) — system architecture and major design choices
- [README](README.md) — features and local setup
