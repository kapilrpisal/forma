"""Seeded catalogue and controlled defect injection."""

import numpy as np
import pandas as pd

from .schema import DEMO_ROWS, DEMO_SEED, EXPECTED_COLUMNS, UNIT_MAP


def generate_demo_catalogue(
    rows: int = DEMO_ROWS,
    seed: int = DEMO_SEED,
) -> pd.DataFrame:
    """
    Generate reproducible synthetic data.

    All product names, suppliers and brands are fictional.
    Defects are deliberately injected for demonstration.
    """
    if rows == 0:
        return pd.DataFrame(columns=EXPECTED_COLUMNS)
    rng = np.random.default_rng(seed)

    catalogue = {
        "Electronics": [
            "Wireless Mouse",
            "USB-C Hub",
            "Bluetooth Speaker",
            "Mechanical Keyboard",
            "Portable Charger",
            "Webcam",
        ],
        "Home & Kitchen": [
            "Stainless Steel Kettle",
            "Glass Storage Container",
            "Ceramic Dinner Set",
            "Kitchen Scale",
            "Nonstick Frying Pan",
        ],
        "Apparel": [
            "Cotton T-Shirt",
            "Performance Hoodie",
            "Casual Chinos",
            "Running Socks",
            "Fleece Jacket",
        ],
        "Beauty": [
            "Daily Moisturizer",
            "Facial Cleanser",
            "Hand Cream",
            "Hydrating Shampoo",
            "Body Lotion",
        ],
        "Sports": [
            "Resistance Band Set",
            "Yoga Mat",
            "Training Dumbbell",
            "Insulated Water Bottle",
            "Exercise Ball",
        ],
        "Office Supplies": [
            "A5 Notebook",
            "Ballpoint Pen Set",
            "Desk Organizer",
            "Document Folder",
            "Whiteboard Marker Set",
        ],
        "Accessories": [
            "Travel Backpack",
            "Leather Wallet",
            "Laptop Sleeve",
            "Canvas Tote",
            "Adjustable Cap",
        ],
    }

    price_ranges = {
        "Electronics": (15, 450),
        "Home & Kitchen": (8, 180),
        "Apparel": (8, 140),
        "Beauty": (5, 80),
        "Sports": (10, 220),
        "Office Supplies": (2, 65),
        "Accessories": (5, 120),
    }

    brands = [
        "Northline",
        "Avenor",
        "Meridian Works",
        "Oakwell",
        "Veyra",
        "Fieldstone",
        "Nexora",
        "Cedar & Co.",
    ]

    suppliers = [
        "Aster Distribution",
        "Harbour Wholesale",
        "Crest Supply Group",
        "Summit Commerce",
        "Atlas Product Partners",
        "Westbridge Logistics",
    ]

    variants = [
        "Standard",
        "Classic",
        "Essential",
        "Plus",
        "Compact",
        "Pro",
    ]

    records = []
    categories = list(catalogue)

    for i in range(rows):
        category = str(rng.choice(categories))
        product = str(rng.choice(catalogue[category]))
        brand = str(rng.choice(brands))
        variant = str(rng.choice(variants))
        low, high = price_ranges[category]

        price = round(float(rng.uniform(low, high)), 2)
        quantity = int(rng.integers(0, 350))

        if rng.random() < 0.08:
            quantity = 0

        records.append(
            {
                "product_id": f"PRD-{i + 1:06d}",
                "product_name": f"{brand} {product} — {variant}",
                "category": category,
                "brand": brand,
                "price": price,
                "currency": str(
                    rng.choice(
                        ["CAD", "USD", "EUR"],
                        p=[0.82, 0.13, 0.05],
                    )
                ),
                "quantity": quantity,
                "weight": round(float(rng.uniform(0.05, 5.0)), 3),
                "unit": "kg",
                "supplier": str(rng.choice(suppliers)),
                "stock_status": ("In Stock" if quantity > 0 else "Out of Stock"),
            }
        )

    df = pd.DataFrame(records).astype(object)

    def sample_indices(rate):
        count = min(rows, max(0, int(rows * rate)))
        return rng.choice(rows, size=count, replace=False)

    # Recoverable whitespace inconsistencies.
    for idx in sample_indices(0.07):
        df.at[idx, "product_name"] = f"  {df.at[idx, 'product_name']}  "

    for idx in sample_indices(0.04):
        df.at[idx, "brand"] = f" {df.at[idx, 'brand']} "

    # Recognized category aliases and capitalization differences.
    reverse_aliases = {
        "Electronics": ["electronics", "TECH", "electronic"],
        "Home & Kitchen": ["home and kitchen", "Kitchen", "HOME"],
        "Apparel": ["clothing", "APPAREL", "Fashion"],
        "Beauty": ["cosmetics", "beauty", "Personal Care"],
        "Sports": ["fitness", "SPORTS", "sport"],
        "Office Supplies": ["office", "stationery", "OFFICE SUPPLIES"],
        "Accessories": ["accessory", "ACCESSORIES", "accessories"],
    }

    for idx in sample_indices(0.11):
        category = df.at[idx, "category"]
        df.at[idx, "category"] = str(rng.choice(reverse_aliases[category]))

    # Currency-formatted prices with known currency codes.
    for idx in sample_indices(0.08):
        price = float(df.at[idx, "price"])
        currency = df.at[idx, "currency"]
        df.at[idx, "price"] = f"{currency} {price:,.2f}"

    for idx in sample_indices(0.05):
        df.at[idx, "currency"] = str(df.at[idx, "currency"]).lower()

    # Compatible weight units.
    for idx in sample_indices(0.09):
        kg = float(df.at[idx, "weight"])
        unit = str(rng.choice(["g", "lbs", "oz", "kilograms"]))

        factor = UNIT_MAP[unit][1]
        df.at[idx, "weight"] = round(kg / factor, 6)
        df.at[idx, "unit"] = unit

    for idx in sample_indices(0.05):
        current = df.at[idx, "stock_status"]
        df.at[idx, "stock_status"] = (
            "available" if current == "In Stock" else "outofstock"
        )

    # Missing values that must not be invented.
    for column, rate in [
        ("product_name", 0.015),
        ("category", 0.018),
        ("price", 0.025),
        ("brand", 0.025),
        ("supplier", 0.015),
        ("product_id", 0.008),
    ]:
        for idx in sample_indices(rate):
            df.at[idx, column] = rng.choice([None, "", "N/A", "NULL"])

    # Invalid or ambiguous values requiring review.
    for idx in sample_indices(0.012):
        df.at[idx, "price"] = -round(float(rng.uniform(1, 200)), 2)

    for idx in sample_indices(0.012):
        df.at[idx, "price"] = str(rng.choice(["contact supplier", "TBD", "12,34"]))

    for idx in sample_indices(0.008):
        df.at[idx, "price"] = "EUR 49.99"
        df.at[idx, "currency"] = "CAD"

    for idx in sample_indices(0.012):
        df.at[idx, "quantity"] = int(rng.integers(-30, 0))

    for idx in sample_indices(0.008):
        df.at[idx, "quantity"] = 2.5

    for idx in sample_indices(0.008):
        df.at[idx, "product_id"] = "INVALID ID!"

    for idx in sample_indices(0.012):
        df.at[idx, "category"] = "Unclassified Merchandise"

    for idx in sample_indices(0.01):
        df.at[idx, "unit"] = "unknown"

    for idx in sample_indices(0.008):
        df.at[idx, "currency"] = "XYZ"

    for idx in sample_indices(0.008):
        df.at[idx, "stock_status"] = "Pending Confirmation"

    # High-value statistical outliers.
    for idx in sample_indices(0.006):
        df.at[idx, "price"] = round(float(rng.uniform(5000, 20000)), 2)

    # Duplicate identifiers with potentially different attributes.
    for idx in sample_indices(0.018):
        source = int(rng.integers(0, rows))
        df.at[idx, "product_id"] = df.at[source, "product_id"]

    # Exact duplicate records are appended, never silently removed.
    duplicate_count = int(rows * 0.025)

    if duplicate_count:
        duplicates = df.iloc[
            rng.choice(
                rows,
                size=duplicate_count,
                replace=False,
            )
        ].copy()

        df = pd.concat([df, duplicates], ignore_index=True)

    return df.reset_index(drop=True)


def supplier_sample():
    """Small fictional shipment. Only offered as a user-initiated download."""
    return pd.DataFrame(
        [
            [
                "00017",
                "  Travel mug  ",
                "North Finch",
                "Home",
                "CAD 18.50",
                "cad",
                "8",
                "Available",
                "Slate",
            ],
            [
                "00018",
                "Desk lamp",
                "Linden",
                "Electronics",
                "32.00",
                "CAD",
                "4",
                "In Stock",
                "White",
            ],
            [
                "00019",
                "USB hub",
                "Linden",
                "Electronics",
                "€24.95",
                "CAD",
                "2",
                "In Stock",
                "Black",
            ],
            [
                "00020",
                "Canvas bag",
                "Cove",
                "Accessories",
                "15",
                "USD",
                "0",
                "Out of Stock",
                "Olive",
            ],
            [
                "00020",
                "Canvas tote",
                "Cove",
                "Accessories",
                "21",
                "USD",
                "6",
                "In Stock",
                "Navy",
            ],
            [
                "00021",
                "Notebook",
                "Fern",
                "Office Supplies",
                None,
                "CAD",
                "10",
                "In Stock",
                "Sage",
            ],
            [
                "00022",
                "Desk mat",
                "Fern",
                "Office Supplies",
                "12,50",
                "CAD",
                "3",
                "In Stock",
                "Stone",
            ],
            [
                "00023",
                "Trail cap",
                "Cove",
                "Apparel",
                "19.99",
                "USD",
                "7",
                "In Stock",
                "Sand",
            ],
        ],
        columns=[
            "Supplier SKU",
            "Item Title",
            "Brand Name",
            "Department",
            "Unit Price",
            "Currency Code",
            "Units On Hand",
            "Availability",
            "Swatch",
        ],
        dtype=object,
    )
