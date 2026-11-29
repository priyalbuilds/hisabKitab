# Project Selection Report — Why This Project

**Project:** Hisab Kitab — Personal Expense Tracker  
**Document status:** v1.0

This report explains why Hisab Kitab was selected, which alternatives were considered, what the project includes, and whether the chosen design is practical. It complements the [High-Level Design](HLD.md) and [Low-Level Design](LLD.md).

---

## 1. Problem statement

People often record daily purchases in different places: a notebook, messages, bank statements, or memory. It becomes difficult to answer simple questions such as how much was spent this month, which categories cost the most, or how income compares with expenses.

| Problem | Effect |
|---|---|
| Transactions are scattered | Users cannot see their spending in one place |
| Totals are calculated by hand | It takes time and mistakes are easy to make |
| Categories are not consistent | It is difficult to compare spending patterns |
| Income and expenses are recorded separately | Users cannot see a simple monthly overview |
| A single shared record has no account boundary | One person's financial records may be exposed to another user |

**The problem, in one line:** a user needs a simple private place to record income and expenses and understand monthly spending.

## 2. Proposed solution

Hisab Kitab is a web application that:

1. Lets a user create an account and sign in.
2. Stores each user's income and expense records in SQLite.
3. Lets users add, view, edit, search, filter, and delete expenses.
4. Shows spending by category in a pie chart.
5. Summarizes monthly income and spending, compares spending with the previous month, and estimates month-end spending.
6. Suggests donation of 10% and savings of 20% of current-month INR income. These are suggestions only and do not create transactions.

## 3. Why this project

### 3.1 A familiar, observable problem

Tracking day-to-day money is a practical task for students and households. A working expense tracker can be demonstrated with real examples and gives its developer a clear way to check whether the main screens and calculations make sense.

### 3.2 A useful size for a student project

The project is small enough to understand as one application, but still includes connected parts that need to work together:

- A browser interface with forms, lists, filters, and a chart;
- A backend that validates requests and handles account access;
- A database that stores accounts, expenses, and income;
- Monthly calculations based on saved transactions.

This gives the project a complete user flow: sign in, enter records, and see a summary based on those records.

### 3.3 Learning value

| Feature | Lesson practiced |
|---|---|
| FastAPI routes | Accepting requests and returning responses |
| Pydantic request models | Checking user input before saving it |
| SQLite with `sqlite3` | Creating tables and using parameterized SQL |
| Password hashing | Storing a derived password value instead of the original password |
| Signed login cookie | Keeping a user signed in across browser requests |
| User-owned records | Including the signed-in user's ID in record queries |
| Search and filters | Building a query from optional user-selected conditions |
| Monthly analytics | Summarizing records and calculating simple percentages |
| HTML, CSS, and JavaScript | Connecting forms and charts to a backend API |

### 3.4 Practical to run and demonstrate

The app uses Python, FastAPI, and SQLite. It starts locally with one Uvicorn command and does not need a separate database server or a third-party finance account. This makes it convenient to show during a project review and easy to run on a student's computer.

## 4. Alternatives considered

| Alternative | Why it was not selected |
|---|---|
| Spreadsheet | Useful for basic totals, but does not demonstrate a connected web interface, API, or account-based access |
| Paper notebook | Simple to start, but searching, grouping, and calculating monthly comparisons take manual work |
| Existing finance app | Could meet the everyday need, but would not give the project the same hands-on experience with a frontend, backend, database, and authentication |
| E-commerce demo | A common project choice, but payments and product inventory would add work unrelated to personal finance tracking |
| Bank-connected tracker | Would require external financial integrations and handling additional account permissions; that is outside this project's scope |

## 5. Technology selection

| Choice | Alternatives | Why it fits this project |
|---|---|---|
| **FastAPI** | Flask, Django, Express | Provides a clear way to create API routes and validate JSON request data with Pydantic |
| **HTML, CSS, and plain JavaScript** | React, Vue, Angular | Keeps the dashboard easy to open and understand without a frontend build system |
| **SQLite with `sqlite3`** | PostgreSQL, MySQL, ORM | Stores project data in one local file and makes SQL visible for learning |
| **Pydantic models** | Manual checks only | Describes required fields and basic limits next to the API inputs |
| **Password hashing and signed sessions** | Plain-text passwords, external sign-in service | Lets the app manage accounts without storing raw passwords or depending on a separate identity provider |
| **Uvicorn** | Other ASGI servers | Runs the FastAPI app locally with a short command |

## 6. Objectives

### 6.1 Primary objectives

1. Allow a user to record and manage income and expenses.
2. Keep each account's records separate in the API queries.
3. Validate amounts, dates, text lengths, and expense categories before saving records.
4. Present an overview with a category chart and monthly spending calculations.
5. Keep the project easy to run locally using its documented setup steps.

### 6.2 Current success criteria

- [x] Users can create an account, sign in, and sign out.
- [x] Expense and income routes support create, list, update, and delete actions.
- [x] Expense queries support search, filtering, and pagination.
- [x] The overview returns category totals, monthly comparison, and a month-end estimate.
- [x] The overview returns 10% donation and 20% savings suggestions based on monthly INR income.
- [x] The frontend and API are served by the same FastAPI application.
- [x] The app creates its SQLite tables when it starts.

## 7. Scope

### 7.1 In scope

- User registration, login, and logout;
- Expense and income entry management;
- Expense category selection, search, filters, and pagination;
- Monthly overview, category pie chart, spending comparison, and projection;
- Informational donation and savings suggestions;
- Local SQLite storage and a browser-based interface.

### 7.2 Out of scope

Automatic bank imports, automatic currency conversion, recurring expenses, shared expenses, budgets, subscriptions, anomaly detection, email notifications, and multi-currency analytics. The application stores older currency fields for compatibility, but new entries use INR and analytics include INR entries only.

## 8. Feasibility

### 8.1 Technical

The selected stack supports the app's forms, JSON routes, request validation, login, and local database without additional services. The main calculations use sums and date comparisons, so they are suitable for a small student project. **Verdict: feasible.**

### 8.2 Operational

The app runs on a computer with Python installed. SQLite stores its data in the project database folder, so users should keep the database file private and make backups if they want to preserve records. **Verdict: feasible for local demonstration and learning.**

### 8.3 Economic

The project uses open-source Python packages and does not require a paid finance API or a hosted database to run locally. **Verdict: feasible at no software cost for local use.**

### 8.4 Schedule

The app is organized as a small frontend, a FastAPI backend, and a SQLite database. The work can be developed in stages: account access, record management, then the overview and chart. **Verdict: suitable for an academic project timeline.**

### 8.5 Risks and limits

| Risk or limit | Effect | Current handling |
|---|---|---|
| SQLite is intended for a small single-service app | Many simultaneous writes may slow down | Keep the project local and small; consider a server database if its use grows |
| Amounts use floating-point values | Some decimal calculations can have rounding differences | Display values to two decimal places; use a decimal or integer-minor-unit design if financial precision requirements grow |
| No currency conversion | Different historical currencies cannot be combined accurately | Monthly analytics use INR records only |
| Local database contains private financial data | Sharing the database could expose account and transaction information | Keep database files out of public source repositories and make backups carefully |
| No automated test suite is included | Changes may need manual checking | Keep routes and data rules documented in the LLD |

## 9. Expected outcomes

### 9.1 For users

- A single page for entering and reviewing their income and expenses;
- A quick view of monthly spending and its categories;
- A simple way to notice how spending compares with the previous month;
- Optional suggested donation and savings amounts based on income.

### 9.2 For the project developer

- Practice connecting browser forms to API routes and a database;
- Experience with validation, account access, and per-user record queries;
- A project that can be demonstrated from a working local setup;
- Design documents that explain why the system was chosen and how it is built.

## 10. Conclusion

Hisab Kitab was selected because it addresses a familiar personal finance task and provides a manageable way to practice full-stack development. The chosen features make the project useful as a demonstration while keeping it local, understandable, and independent of external finance services.

---

**Related:** [High-Level Design](HLD.md) · [Low-Level Design](LLD.md) · [README](README.md)
