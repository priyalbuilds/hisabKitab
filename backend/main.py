import calendar
from datetime import date, timedelta
from typing import Optional

from fastapi import FastAPI, HTTPException, Query, Request, Response, status
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from backend.auth import (
    SESSION_COOKIE_NAME,
    SESSION_LENGTH_SECONDS,
    assign_old_records_to_first_user,
    create_user,
    get_session_user,
    initialize_auth,
    invalidate_sessions,
    make_session,
    user_count,
    verify_user,
)
from backend.categories import EXPENSE_CATEGORIES, normalize_expense_category
from backend.database import create_tables, get_connection

app = FastAPI(title="Hisab Kitab")
app.mount("/static", StaticFiles(directory="frontend"), name="static")


@app.middleware("http")
async def require_login(request: Request, call_next):
    path = request.url.path
    public_paths = (
        path.startswith("/static/"),
        path in ("/login", "/auth/status"),
        path.startswith("/auth/"),
    )
    if any(public_paths):
        return await call_next(request)

    user = get_session_user(request.cookies.get(SESSION_COOKIE_NAME))
    if user is None:
        wants_web_page = "text/html" in request.headers.get("accept", "")
        api_paths = ("/expenses", "/income", "/analytics", "/preferences", "/expense-categories")
        if wants_web_page and not path.startswith(api_paths):
            return RedirectResponse("/login", status_code=303)
        return JSONResponse(
            {"detail": "Please sign in to continue."},
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    request.state.user = user
    return await call_next(request)


class AccountInput(BaseModel):
    username: str = Field(..., min_length=3, max_length=60)
    password: str = Field(..., min_length=10, max_length=200)


class ExpenseInput(BaseModel):
    title: str = Field(..., min_length=1, max_length=120)
    amount: float = Field(..., gt=0, allow_inf_nan=False)
    category: str = Field(..., min_length=1, max_length=80)
    date: date
    payment_method: Optional[str] = Field(default=None, max_length=60)
    notes: Optional[str] = Field(default=None, max_length=1000)

class ExpenseChanges(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=120)
    amount: Optional[float] = Field(default=None, gt=0, allow_inf_nan=False)
    category: Optional[str] = Field(default=None, min_length=1, max_length=80)
    date: Optional[date] = None
    payment_method: Optional[str] = Field(default=None, max_length=60)
    notes: Optional[str] = Field(default=None, max_length=1000)

class IncomeInput(BaseModel):
    source: str = Field(..., min_length=1, max_length=120)
    amount: float = Field(..., gt=0, allow_inf_nan=False)
    date: date
    notes: Optional[str] = Field(default=None, max_length=1000)

@app.on_event("startup")
def startup():
    create_tables()
    initialize_auth()
    assign_old_records_to_first_user()


@app.get("/login")
def login_page():
    return FileResponse("frontend/login.html")


@app.get("/")
def home_page():
    return FileResponse("frontend/index.html")


def set_login_cookie(response: Response, user_id: int):
    response.set_cookie(
        SESSION_COOKIE_NAME,
        make_session(user_id),
        max_age=SESSION_LENGTH_SECONDS,
        httponly=True,
        samesite="lax",
        secure=False,
        path="/",
    )


def create_account(account: AccountInput, response: Response):
    if not account.username.strip():
        raise HTTPException(status_code=422, detail="Username cannot be blank.")

    user_id = create_user(account.username, account.password)
    if user_id is None:
        raise HTTPException(status_code=409, detail="That username is already in use.")

    set_login_cookie(response, user_id)
    if user_count() == 1:
        assign_old_records_to_first_user()
    return {"message": "Account created."}


@app.get("/auth/status")
def account_status(request: Request):
    user = get_session_user(request.cookies.get(SESSION_COOKIE_NAME))
    return {"setup_required": user_count() == 0, "authenticated": user is not None}


@app.post("/auth/setup")
def setup_first_account(account: AccountInput, response: Response):
    if user_count() > 0:
        raise HTTPException(
            status_code=409,
            detail="An account already exists. Sign in or register another account.",
        )
    return create_account(account, response)


@app.post("/auth/register")
def register_account(account: AccountInput, response: Response):
    return create_account(account, response)


@app.post("/auth/login")
def login(account: AccountInput, response: Response):
    user = verify_user(account.username, account.password)
    if user is None:
        raise HTTPException(status_code=401, detail="Incorrect username or password.")
    set_login_cookie(response, user["id"])
    return {"message": "Signed in."}


@app.post("/auth/logout")
def logout(request: Request, response: Response):
    user = get_session_user(request.cookies.get(SESSION_COOKIE_NAME))
    if user is not None:
        invalidate_sessions(user["id"])
    response.delete_cookie(SESSION_COOKIE_NAME, path="/")
    return {"message": "Signed out."}


@app.get("/expense-categories")
def list_expense_categories():
    return EXPENSE_CATEGORIES


def clean_expense_data(values):
    for field in ("amount", "date"):
        if field in values and values[field] is None:
            raise HTTPException(status_code=422, detail=f"{field.title()} cannot be blank.")

    if "title" in values:
        if values["title"] is None or not values["title"].strip():
            raise HTTPException(status_code=422, detail="Title cannot be blank.")
        values["title"] = values["title"].strip()

    if "category" in values:
        if values["category"] is None:
            raise HTTPException(status_code=422, detail="Choose a category.")
        try:
            values["category"] = normalize_expense_category(values["category"])
        except ValueError as error:
            raise HTTPException(status_code=422, detail=str(error))

    return values


def clean_income_data(values):
    if "source" in values:
        if not values["source"].strip():
            raise HTTPException(status_code=422, detail="Income source cannot be blank.")
        values["source"] = values["source"].strip()
    return values


def expense_conditions(start_date, end_date, category, min_amount, search):
    conditions = []
    values = []

    if start_date:
        conditions.append("date >= ?")
        values.append(start_date.isoformat())
    if end_date:
        conditions.append("date <= ?")
        values.append(end_date.isoformat())
    if category:
        conditions.append("category = ?")
        values.append(category)
    if min_amount is not None:
        conditions.append("amount >= ?")
        values.append(min_amount)
    if search:
        conditions.append(
            "(title LIKE ? OR notes LIKE ? OR category LIKE ? OR date LIKE ? OR payment_method LIKE ?)"
        )
        search_text = f"%{search}%"
        values.extend([search_text] * 5)

    return " AND ".join(conditions), values


@app.post("/expenses", status_code=201)
def create_expense(expense: ExpenseInput, request: Request):
    values = clean_expense_data(expense.model_dump())
    values["date"] = values["date"].isoformat()

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO expenses (user_id, title, amount, category, date, payment_method, notes) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (
            request.state.user["id"], values["title"], values["amount"],
            values["category"], values["date"], values["payment_method"], values["notes"],
        ),
    )
    conn.commit()
    cursor.execute("SELECT * FROM expenses WHERE id = ?", (cursor.lastrowid,))
    expense_row = dict(cursor.fetchone())
    conn.close()
    return expense_row


@app.get("/expenses")
def list_expenses(
    request: Request,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    category: Optional[str] = None,
    min_amount: Optional[float] = Query(default=None, ge=0),
    search: Optional[str] = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
):
    user_id = request.state.user["id"]
    conditions, values = expense_conditions(
        start_date, end_date, category, min_amount, search
    )
    where = " WHERE user_id = ?"
    if conditions:
        where += f" AND {conditions}"

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM expenses" + where, (user_id, *values))
    total = cursor.fetchone()[0]
    cursor.execute(
        "SELECT * FROM expenses" + where + " ORDER BY date DESC, id DESC LIMIT ? OFFSET ?",
        (user_id, *values, limit, offset),
    )
    expenses = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return {"items": expenses, "total": total, "limit": limit, "offset": offset}


@app.put("/expenses/{expense_id}")
def edit_expense(expense_id: int, changes: ExpenseChanges, request: Request):
    updates = clean_expense_data(changes.model_dump(exclude_unset=True))
    if not updates:
        raise HTTPException(status_code=400, detail="Provide at least one field to update.")
    if "date" in updates and updates["date"] is not None:
        updates["date"] = updates["date"].isoformat()

    field_names = list(updates.keys())
    set_values = [updates[name] for name in field_names]
    set_clause = ", ".join(f"{name} = ?" for name in field_names)

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        f"UPDATE expenses SET {set_clause} WHERE id = ? AND user_id = ?",
        (*set_values, expense_id, request.state.user["id"]),
    )
    if cursor.rowcount == 0:
        conn.close()
        raise HTTPException(status_code=404, detail="Expense not found.")
    conn.commit()
    cursor.execute(
        "SELECT * FROM expenses WHERE id = ? AND user_id = ?",
        (expense_id, request.state.user["id"]),
    )
    expense_row = dict(cursor.fetchone())
    conn.close()
    return expense_row


@app.delete("/expenses/{expense_id}", status_code=204)
def remove_expense(expense_id: int, request: Request):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "DELETE FROM expenses WHERE id = ? AND user_id = ?",
        (expense_id, request.state.user["id"]),
    )
    if cursor.rowcount == 0:
        conn.close()
        raise HTTPException(status_code=404, detail="Expense not found.")
    conn.commit()
    conn.close()
    return Response(status_code=204)


def month_dates(month_date):
    first_day = month_date.replace(day=1)
    last_day = month_date.replace(
        day=calendar.monthrange(month_date.year, month_date.month)[1]
    )
    return first_day.isoformat(), last_day.isoformat()


@app.get("/analytics")
def get_analytics(request: Request):
    user_id = request.state.user["id"]
    today = date.today()
    current_start, current_end = month_dates(today)
    previous_month = today.replace(day=1) - timedelta(days=1)
    previous_start, previous_end = month_dates(previous_month)

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT COALESCE(SUM(amount), 0) FROM expenses "
        "WHERE user_id = ? AND date >= ? AND date <= ? AND currency = 'INR'",
        (user_id, current_start, current_end),
    )
    spent = float(cursor.fetchone()[0])
    cursor.execute(
        "SELECT COALESCE(SUM(amount), 0) FROM expenses "
        "WHERE user_id = ? AND date >= ? AND date <= ? AND currency = 'INR'",
        (user_id, previous_start, previous_end),
    )
    previous_spent = float(cursor.fetchone()[0])
    cursor.execute(
        "SELECT COALESCE(SUM(amount), 0) FROM incomes "
        "WHERE user_id = ? AND date >= ? AND date <= ? AND currency = 'INR'",
        (user_id, current_start, current_end),
    )
    income_total = float(cursor.fetchone()[0])
    cursor.execute(
        "SELECT category, SUM(amount) AS total FROM expenses "
        "WHERE user_id = ? AND date >= ? AND date <= ? AND currency = 'INR' "
        "GROUP BY category ORDER BY total DESC",
        (user_id, current_start, current_end),
    )
    category_totals = {row["category"]: row["total"] for row in cursor.fetchall()}
    conn.close()

    change_percent = None
    if previous_spent > 0:
        change_percent = round((spent - previous_spent) / previous_spent * 100, 1)

    days_in_month = int(current_end[-2:])
    projected_spend = round(spent / today.day * days_in_month, 2)

    return {
        "month": today.strftime("%Y-%m"),
        "income": income_total,
        "recommended_donation": round(income_total * 0.10, 2),
        "recommended_savings": round(income_total * 0.20, 2),
        "spent": spent,
        "previous_month_spent": previous_spent,
        "month_over_month_change_percent": change_percent,
        "projected_month_end_spend": projected_spend,
        "category_totals": category_totals,
    }


@app.get("/income")
def list_income(request: Request):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT * FROM incomes WHERE user_id = ? ORDER BY date DESC, id DESC",
        (request.state.user["id"],),
    )
    incomes = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return incomes


@app.post("/income", status_code=201)
def add_income(income: IncomeInput, request: Request):
    values = clean_income_data(income.model_dump())
    values["date"] = values["date"].isoformat()

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO incomes (user_id, source, amount, date, notes) VALUES (?, ?, ?, ?, ?)",
        (
            request.state.user["id"], values["source"], values["amount"],
            values["date"], values["notes"],
        ),
    )
    conn.commit()
    cursor.execute("SELECT * FROM incomes WHERE id = ?", (cursor.lastrowid,))
    income_row = dict(cursor.fetchone())
    conn.close()
    return income_row


@app.put("/income/{income_id}")
def edit_income(income_id: int, income: IncomeInput, request: Request):
    values = clean_income_data(income.model_dump())
    values["date"] = values["date"].isoformat()

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE incomes SET source = ?, amount = ?, date = ?, notes = ? "
        "WHERE id = ? AND user_id = ?",
        (
            values["source"], values["amount"], values["date"], values["notes"],
            income_id, request.state.user["id"],
        ),
    )
    if cursor.rowcount == 0:
        conn.close()
        raise HTTPException(status_code=404, detail="Income entry not found.")
    conn.commit()
    cursor.execute(
        "SELECT * FROM incomes WHERE id = ? AND user_id = ?",
        (income_id, request.state.user["id"]),
    )
    income_row = dict(cursor.fetchone())
    conn.close()
    return income_row


@app.delete("/income/{income_id}", status_code=204)
def remove_income(income_id: int, request: Request):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "DELETE FROM incomes WHERE id = ? AND user_id = ?",
        (income_id, request.state.user["id"]),
    )
    if cursor.rowcount == 0:
        conn.close()
        raise HTTPException(status_code=404, detail="Income entry not found.")
    conn.commit()
    conn.close()
    return Response(status_code=204)


@app.get("/preferences")
def get_preferences(request: Request):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT OR IGNORE INTO user_preferences (user_id) VALUES (?)",
        (request.state.user["id"],),
    )
    conn.commit()
    cursor.execute(
        "SELECT * FROM user_preferences WHERE user_id = ?",
        (request.state.user["id"],),
    )
    preferences = dict(cursor.fetchone())
    conn.close()
    return preferences
