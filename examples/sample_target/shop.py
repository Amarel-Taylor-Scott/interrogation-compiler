"""A tiny e-commerce module — a self-contained target to interrogate.

Deliberately small but varied: it yields a module, a constant, dependencies, a
class with methods, a plain function, a decorated route, and a notable string —
enough object *kinds* to show the compiler binding different dimensions to
different artifacts.
"""

import json
import os

TAX_RATE = 0.0825                      # constant object

app = object()                          # stand-in web app


class Cart:
    """A shopping cart."""

    def __init__(self):
        self.items = []

    def add(self, sku, price_cents, qty=1):
        self.items.append({"sku": sku, "price_cents": price_cents, "qty": qty})

    def subtotal_cents(self):
        return sum(i["price_cents"] * i["qty"] for i in self.items)


def total_with_tax(cart):
    """Return the order total in cents, including tax."""
    sub = cart.subtotal_cents()
    return round(sub * (1 + TAX_RATE))


def load_catalog(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


@app
def create_order(request):
    """POST /orders — create an order from a cart."""
    cart = request.get("cart")
    return {"status": "created", "total_cents": total_with_tax(cart)}


ERROR_MESSAGE = "payment declined: insufficient funds for this transaction"
