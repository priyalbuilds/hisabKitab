# 💰 Hisab Kitab: A Personal Expense Tracker

Hi! This is **Hisab Kitab**, a personal finance project for keeping track of everyday money in one place.

## Why I made this

It can be hard to remember where money goes when expenses, bills, and income are written down in different places. I wanted to make one simple dashboard to record them and see how spending changes.

## What the app looks like

Hisab Kitab has one finance dashboard with tabs for its different sections. Sign-in is on a separate page.

**On the dashboard**

- Add, edit, search, filter, and delete expenses.
- See a pie chart of spending by category.
- Compare this month's spending with last month's and see an estimate for the end of the month.
- Add, edit, and delete income entries.

## How it's built

| Part | What I used |
|---|---|
| Frontend | HTML, CSS, and plain JavaScript |
| Backend | Python, FastAPI, and Pydantic |
| Database | SQLite |
| Login | Password hashing and signed login tokens |

The browser sends information to the FastAPI backend. The backend checks the request and saves the data in SQLite.

## Project files

```text
backend/
  main.py         API routes and app logic
  database.py     Database tables and upgrades
  auth.py         Accounts, password hashing, and login sessions
  categories.py   Expense categories

frontend/
  index.html      One-page finance dashboard
  app.js          Dashboard buttons, forms, chart, and API calls
  login.html      Sign-in, first account setup, and registration
  auth.js         Login and registration behavior
  auth-ui.js      Sign-out and expired-session behavior
  styles.css      Page colors, layout, and responsive design

database/
  hisabkitab.db   Created automatically for local data

README.md         This guide
HLD.md            High-level design and system architecture
LLD.md            Detailed modules, database, routes, and request rules
Project Selection Report.md  Why this project was selected and its feasibility
requirements.txt  Python packages needed to run the app
```

## Running it on your Mac

Open Terminal and go to the project folder:

```bash
cd /Users/priyalagarwal/Documents/project/HisabKitab
```

Create a virtual environment and install the packages:

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

Start the app:

```bash
python3 -m uvicorn backend.main:app --reload
```

Leave Terminal open while using the app. Visit <http://127.0.0.1:8000> in your browser and create your first account. Choose a password with at least 10 characters. Press **Control + C** in Terminal when you want to stop the app.

## Running it on Windows

Install Python on your Windows laptop. Open the Hisab Kitab project folder in VS Code, then choose **Terminal → New Terminal**. Make sure the terminal is in the folder that contains `backend`, `frontend`, and `requirements.txt`.

In the PowerShell terminal, create a virtual environment and install the packages:

```powershell
py -m venv venv
venv\Scripts\python.exe -m pip install -r requirements.txt
```

Start the app:

```powershell
venv\Scripts\python.exe -m uvicorn backend.main:app --reload --port 8000
```

Leave the terminal open while using the app. Visit <http://127.0.0.1:8000> in your browser and create your first account. Choose a password with at least 10 characters. Press **Ctrl+C** in the terminal to stop the server. If Windows does not recognize `py`, use `python` in its place when creating the virtual environment.

## Good to know

- New entries use Indian rupees (INR). Monthly analytics and the 10% donation / 20% savings suggestions use INR entries only. Older entries keep their saved currency and are not converted.
- Existing expenses and income in an older database are kept and assigned to the first account when the app upgrades.
- The local database contains personal finance information. Keep it private and do not include it when sharing the project.

## What I learned

This project helped me understand how a webpage, an API, and a database work together. It also gave me practice with login, input checks, charts and turning money records into useful summaries.

Thanks for taking a look at Hisab Kitab! 💸
