"""The category names shown in the expense form."""

EXPENSE_CATEGORIES = [
    "Food",
    "Transport",
    "Housing",
    "Utilities",
    "Healthcare",
    "Shopping",
    "Entertainment",
    "Education",
    "Travel",
    "Personal Care",
    "Other",
]

# This lets the API accept "food" or "FOOD" and save it as "Food".
CATEGORY_NAMES_BY_LOWERCASE = {
    category.casefold(): category for category in EXPENSE_CATEGORIES
}


def normalize_expense_category(value):
    """Return the standard spelling, or explain which choices are allowed."""
    cleaned_value = value.strip()
    standard_name = CATEGORY_NAMES_BY_LOWERCASE.get(cleaned_value.casefold())

    if standard_name is None:
        allowed_names = ", ".join(EXPENSE_CATEGORIES)
        raise ValueError(f"Choose a category from: {allowed_names}.")

    return standard_name
