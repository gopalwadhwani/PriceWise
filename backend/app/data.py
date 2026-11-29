
from datetime import datetime, timedelta, timezone


def _ago(hours):
    return (
        datetime.now(timezone.utc) - timedelta(hours=hours)
    ).isoformat()


# Sample product database
PRODUCTS = [
    {
        "id": "p1",
        "title": "Nova X5 Smartphone",
        "brand": "Nova",
        "model": "X5",
        "variant": "8GB/128GB",
        "offers": [
            {
                "marketplace": "MegaMart",
                "price": 18999,
                "shipping": 0,
                "in_stock": True,
                "url": "#",
                "checked_at": _ago(2),
            },
            {
                "marketplace": "QuickKart",
                "price": 18499,
                "shipping": 99,
                "in_stock": True,
                "url": "#",
                "checked_at": _ago(5),
            },
            {
                "marketplace": "ValueBazaar",
                "price": 17999,
                "shipping": None,
                "in_stock": False,
                "url": "#",
                "checked_at": _ago(80),
            },
        ],
    },
    {
        "id": "p2",
        "title": "Nova X5 Smartphone",
        "brand": "Nova",
        "model": "X5",
        "variant": "8GB/256GB",
        "offers": [
            {
                "marketplace": "MegaMart",
                "price": 21999,
                "shipping": 0,
                "in_stock": True,
                "url": "#",
                "checked_at": _ago(3),
            },
            {
                "marketplace": "QuickKart",
                "price": 22499,
                "shipping": None,
                "in_stock": True,
                "url": "#",
                "checked_at": _ago(6),
            },
        ],
    },
    {
        "id": "p3",
        "title": "Aero Buds Pro Earbuds",
        "brand": "Aero",
        "model": "Buds Pro",
        "variant": "Black",
        "offers": [
            {
                "marketplace": "MegaMart",
                "price": 2499,
                "shipping": 49,
                "in_stock": True,
                "url": "#",
                "checked_at": _ago(1),
            },
            {
                "marketplace": "ValueBazaar",
                "price": 2299,
                "shipping": 0,
                "in_stock": True,
                "url": "#",
                "checked_at": _ago(4),
            },
        ],
    },
    {
        "id": "p4",
        "title": "Zenith 15 Laptop",
        "brand": "Zenith",
        "model": "Z15",
        "variant": "16GB/512GB",
        "offers": [
            {
                "marketplace": "QuickKart",
                "price": 52999,
                "shipping": 0,
                "in_stock": True,
                "url": "#",
                "checked_at": _ago(8),
            },
            {
                "marketplace": "MegaMart",
                "price": 54499,
                "shipping": 0,
                "in_stock": True,
                "url": "#",
                "checked_at": _ago(9),
            },
        ],
    },
]
