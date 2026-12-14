"""Dealer setup defaults.

The migration inserts these rows. The API reads them back from PostgreSQL.
"""

PAYMENT_METHODS = ("bank", "upi", "cash", "other")

DEFAULT_STEPS = (
    {
        "step_key": "recurring_expenses",
        "title": "Monthly expenses",
        "description": "Enter the monthly amount, the day it is due, and how it is paid.",
        "position": 1,
        "path": "/setup/expenses",
    },
    {
        "step_key": "review",
        "title": "Review",
        "description": "Check the saved monthly expenses before leaving setup.",
        "position": 2,
        "path": "/setup/review",
    },
)

DEFAULT_EXPENSES = (
    {
        "code": "rent",
        "name": "Rent",
        "due_day": 5,
        "payment_method": "bank",
        "is_optional": False,
        "sort_order": 1,
    },
    {
        "code": "salaries",
        "name": "Salaries",
        "due_day": 1,
        "payment_method": "bank",
        "is_optional": False,
        "sort_order": 2,
    },
    {
        "code": "electricity",
        "name": "Electricity",
        "due_day": 10,
        "payment_method": "bank",
        "is_optional": False,
        "sort_order": 3,
    },
    {
        "code": "internet_phone",
        "name": "Internet and phone",
        "due_day": 15,
        "payment_method": "upi",
        "is_optional": False,
        "sort_order": 4,
    },
    {
        "code": "loan_emi",
        "name": "Loan EMI",
        "due_day": 7,
        "payment_method": "bank",
        "is_optional": True,
        "sort_order": 5,
    },
)
