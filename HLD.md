# High-Level Design (HLD)

**Project:** Hisab Kitab — Personal Expense Tracker  
**Document status:** v1.0  
**Audience:** Project guide, reviewers, and future maintainers
---

## 1. Introduction

### 1.1 Purpose

This document describes Hisab Kitab's main components, data, request flows, security, and deployment approach. It is a high-level guide to the system before reading its Python and frontend files.

### 1.2 Scope

Hisab Kitab is a personal finance web app. A signed-in user can:

- Create an account, sign in, and sign out.
- Add, edit, search, filter, and delete expenses.
- View monthly expense totals and a category pie chart.
- Add, edit, and delete income entries.
- Compare spending with the previous month and see a month-end estimate.
- See suggested donation and savings amounts based on 10% and 20% of monthly INR income.

The app uses Indian rupees for new records. The monthly analytics include INR records only. Older entries keep their stored currency; the app does not convert money between currencies.

Out of scope: bank connections, automatic currency conversion, shared expenses, recurring transactions, notifications, and mobile apps.

### 1.3 Definitions

| Term | Meaning |
|---|---|
| Expense | Money spent, with a title, amount, category, date, and optional details |
| Income | Money received, with a source, amount, date, and optional notes |
| Session token | A signed token stored in the browser cookie to keep a user signed in |
| Monthly analytics | Summary calculated from the signed-in user's INR records for the current month |

---

## 2. System Overview

### 2.1 Context

```mermaid
flowchart TB
    U["User in a web browser"]
    subgraph H["Hisab Kitab application"]
        P["HTML, CSS, and JavaScript pages"]
        A["FastAPI pages, login, expense, income, and analytics routes"]
        S["Authentication, validation, and record operations"]
    end
    D[("SQLite database")]
    U -->|"HTML, CSS, JavaScript"| P
    P -->|"same-origin HTTP requests and session cookie"| A
    A --> S
    S -->|"SQL queries"| D
```

The app is a small, single-service web application. FastAPI serves the website and its API from the same address. The browser uses JavaScript to send requests to the API, and the server reads or changes the user's records in SQLite.

### 2.2 Main capabilities

| Capability | Description | Who can use it |
|---|---|---|
| Account access | Register, sign in, check sign-in status, and sign out | Visitors and signed-in users |
| Expense tracking | Add, view, filter, edit, and remove expenses | Signed-in users; records are private to each account |
| Income tracking | Add, view, edit, and remove income entries | Signed-in users; records are private to each account |
| Overview | Show monthly totals, category chart, comparison, and spending estimate | Signed-in users |
| Saving suggestions | Show suggested 10% donation and 20% savings amounts from monthly INR income | Signed-in users |

---

## 3. Architecture

### 3.1 Component view

```mermaid
flowchart LR
    subgraph Browser
        L["login.html + auth.js"]
        UI["index.html + styles.css + app.js"]
    end
    subgraph Backend["FastAPI application"]
        M["main.py<br/>pages, middleware, API routes, validation"]
        AU["auth.py<br/>accounts, password hashes, signed sessions"]
        CA["categories.py<br/>allowed expense categories"]
        DB["database.py<br/>SQLite connection and table setup"]
    end
    SQL[("hisabkitab.db")]
    L -->|"login and account requests"| M
    UI -->|"expense, income, and analytics requests"| M
    M --> AU
    M --> CA
    M --> DB
    AU --> DB
    DB --> SQL
```

### 3.2 File responsibilities

| File | Responsibility |
|---|---|
| `backend/main.py` | Creates the FastAPI app, serves pages, checks sign-in, validates requests, and handles account, expense, income, and analytics routes |
| `backend/auth.py` | Creates accounts, hashes and checks passwords, creates and verifies signed session tokens, and signs users out |
| `backend/database.py` | Opens SQLite, creates tables and indexes, and upgrades older databases by adding missing columns |
| `backend/categories.py` | Lists allowed expense categories and converts accepted category names to their standard spelling |
| `frontend/login.html` | Sign-in, account creation, and first-account setup page |
| `frontend/auth.js` | Sends sign-in and account creation requests from the login page |
| `frontend/auth-ui.js` | Handles sign-out and expired sessions in the dashboard |
| `frontend/index.html` | One-page dashboard with Overview, Expenses, and Income tabs |
| `frontend/app.js` | Calls the API, renders records and analytics, draws the category chart, and handles form actions |
| `frontend/styles.css` | Dark page theme, layout, and responsive styling |

### 3.3 Expense creation flow

```mermaid
sequenceDiagram
    participant U as User
    participant JS as frontend/app.js
    participant API as FastAPI /expenses
    participant V as Pydantic validation
    participant DB as SQLite

    U->>JS: Submit expense form
    JS->>API: POST expense with session cookie
    API->>API: Check signed-in account
    API->>V: Check title, amount, category, date, and optional fields
    V-->>API: Valid expense data
    API->>DB: Insert row with user ID
    DB-->>API: Saved expense
    API-->>JS: 201 response with expense
    JS-->>U: Refresh expense list and overview
```

If the user is not signed in, the server returns an authentication response. Invalid fields are rejected before an expense is stored. When a record is listed, changed, or deleted, the database query includes the signed-in user's ID.

---

## 4. Data Architecture

### 4.1 Main records

```mermaid
erDiagram
    APP_USERS ||--o{ EXPENSES : owns
    APP_USERS ||--o{ INCOMES : owns
    APP_USERS {
        int id PK
        text username UK
        text password_hash
        int session_version
    }
    EXPENSES {
        int id PK
        int user_id
        text title
        real amount
        text category
        text date
        text payment_method
        text currency
        text notes
    }
    INCOMES {
        int id PK
        int user_id
        text source
        real amount
        text currency
        text date
        text notes
    }
    AUTH_SETTINGS {
        int id PK
        text signing_key
    }
```

The database also has a `user_preferences` table for a user's display preferences. `expenses` and `incomes` keep their currency field for compatibility with older records. New form entries use the database's INR default.

### 4.2 Validation and ownership

- Expense and income amounts must be greater than zero and finite.
- Text fields have length limits, and blank titles, categories, and income sources are rejected.
- Expense categories must match one of the categories returned by `/expense-categories`.
- Dates are sent as ISO date strings and stored as text.
- Expense list requests support date range, category, minimum amount, text search, page size, and offset.
- User-owned record operations include both the record ID and account ID in the SQL condition.
- SQL values use placeholders, so user-entered values are passed separately from SQL statements.

### 4.3 Analytics rules

The `/analytics` route calculates the current calendar month's INR income and expenses, previous month's INR expenses, spending totals by category, percentage change, and estimated month-end spending. The donation suggestion is 10% of monthly INR income. The savings suggestion is 20% of monthly INR income. These figures are informational suggestions and do not create transactions.

---

## 5. Security Design

| Concern | Design |
|---|---|
| Password storage | Passwords are hashed with PBKDF2-HMAC-SHA256, a per-password random salt, and 310,000 rounds |
| Login session | The server signs a JWT-style token with HMAC-SHA256; the token expires after seven days |
| Signing key | A random signing key is stored in the SQLite database |
| Cookie settings | `HttpOnly` and `SameSite=Lax` |
| Account boundaries | Each record route uses the authenticated account ID when reading or changing expense and income records |
| Request validation | Pydantic checks request types, required values, ranges, and field lengths before route code saves data |
| SQL injection | SQL query values use SQLite placeholders |

---

## 6. Interface Design

### 6.1 Pages

| Route | Page | Access |
|---|---|---|
| `GET /login` | Login and account setup page | Public |
| `GET /` | Finance dashboard | Signed-in users; visitors are redirected to login |
| `/static/*` | CSS, JavaScript, and other frontend files | Public files; data APIs still require sign-in |

### 6.2 API routes

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/auth/status` | Check whether setup is needed and whether this browser is signed in |
| `POST` | `/auth/setup` | Create the first account |
| `POST` | `/auth/register` | Create another account |
| `POST` | `/auth/login` | Sign in and set the session cookie |
| `POST` | `/auth/logout` | Invalidate the current account's sessions and clear the cookie |
| `GET` | `/expense-categories` | Return the allowed expense categories |
| `GET` | `/expenses` | List expenses with filtering and pagination |
| `POST` | `/expenses` | Add an expense |
| `PUT` | `/expenses/{expense_id}` | Edit an expense owned by the signed-in user |
| `DELETE` | `/expenses/{expense_id}` | Delete an expense owned by the signed-in user |
| `GET` | `/income` | List income entries for the signed-in user |
| `POST` | `/income` | Add an income entry |
| `PUT` | `/income/{income_id}` | Edit an income entry owned by the signed-in user |
| `DELETE` | `/income/{income_id}` | Delete an income entry owned by the signed-in user |
| `GET` | `/analytics` | Return monthly totals, comparisons, estimates, and category totals |
| `GET` | `/preferences` | Read or initialize the signed-in user's preferences |

The FastAPI interactive API reference is available at `/docs` while the app is running.

---

## 7. Deployment and Operation

Locally, Uvicorn serves the website and API together. The SQLite file is stored in the project's `database` folder. See the [README](README.md) for local setup steps.

---

## 8. Constraints and Future Scope

| Current constraint | Effect | Possible future improvement |
|---|---|---|
| SQLite supports one active writer at a time | Suitable for a small learning project; heavy concurrent writes may wait | Move to PostgreSQL if usage grows |
| One configured currency for new entries | New records use INR and are not converted | Add explicit conversion rates if multi-currency support is needed |
| Login uses username and password | Users manage their own credentials | Add password reset and optional email verification |
| Single FastAPI service | Frontend and API deploy together | Keep the monolith for this project's scale; split only if requirements grow |
| Suggestions use fixed percentages | Advice does not account for a user's goals or needs | Allow users to adjust suggestion percentages |

---

## 9. Related Documents

- [README](README.md) — features, local setup, and hosting instructions
- [Low-Level Design](LLD.md) — detailed module and route behavior, if maintained separately
