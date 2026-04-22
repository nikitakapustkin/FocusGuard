import json
import os
import stripe
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))

_CUSTOMERS_FILE = os.path.join(os.path.dirname(__file__), "..", "stripe_customers.json")


def _load_customers() -> dict:
    if not os.path.exists(_CUSTOMERS_FILE):
        return {}
    try:
        with open(_CUSTOMERS_FILE) as f:
            return json.load(f)
    except Exception:
        return {}


def _save_customers(data: dict) -> None:
    with open(_CUSTOMERS_FILE, "w") as f:
        json.dump(data, f, indent=2)


def _get_or_create_customer(name: str) -> str | None:
    customers = _load_customers()
    if name in customers:
        return customers[name]
    try:
        customer = stripe.Customer.create(name=name)
        customers[name] = customer.id
        _save_customers(customers)
        return customer.id
    except stripe.StripeError:
        return None


def charge(api_key: str, amount: float, name: str = "") -> str | None:
    api_key = api_key or os.getenv("STRIPE_API_KEY", "")
    if not api_key:
        return None

    stripe.api_key = api_key
    try:
        customer_id = _get_or_create_customer(name) if name else None

        kwargs = dict(
            amount=int(round(amount * 100)),
            currency="usd",
            payment_method="pm_card_visa",
            confirm=True,
            automatic_payment_methods={"enabled": True, "allow_redirects": "never"},
        )
        if customer_id:
            kwargs["customer"] = customer_id

        stripe.PaymentIntent.create(**kwargs)
        return None
    except stripe.StripeError as e:
        return str(e.user_message or e)
