"""Catalogue conventions and selectable transformations."""

DEMO_SEED = 42
DEMO_ROWS = 2500
MAX_UPLOAD_MB = 5
MAX_ROWS = 10_000
MAX_COLUMNS = 50
MAX_CELLS = 120_000
MAX_LENGTH = 1024

DIMENSIONS = [
    "Completeness",
    "Validity",
    "Uniqueness",
    "Consistency",
]

DIMENSION_WEIGHTS = {
    "Completeness": 0.25,
    "Validity": 0.25,
    "Uniqueness": 0.25,
    "Consistency": 0.25,
}

EXPECTED_COLUMNS = [
    "product_id",
    "product_name",
    "category",
    "brand",
    "price",
    "currency",
    "quantity",
    "weight",
    "unit",
    "supplier",
    "stock_status",
]

REQUIRED_FIELDS = [
    "product_id",
    "product_name",
    "category",
    "price",
    "currency",
    "quantity",
]

MISSING_TOKENS = {
    "",
    "n/a",
    "na",
    "null",
    "none",
    "nan",
    "missing",
    "not available",
    "-",
    "--",
}

COLUMN_ALIASES = {
    "supplier_sku": "product_id",
    "vendor_sku": "product_id",
    "item_sku": "product_id",
    "title": "product_name",
    "product_title": "product_name",
    "item_title": "product_name",
    "brand_name": "brand",
    "department": "category",
    "regular_price": "price",
    "retail_price": "price",
    "on_hand": "quantity",
    "units_on_hand": "quantity",
    "stock_state": "stock_status",
    "sku": "product_id",
    "id": "product_id",
    "item_id": "product_id",
    "item_code": "product_id",
    "product_code": "product_id",
    "productid": "product_id",
    "product": "product_name",
    "name": "product_name",
    "item_name": "product_name",
    "productname": "product_name",
    "product_category": "category",
    "manufacturer": "brand",
    "unit_price": "price",
    "selling_price": "price",
    "cost": "price",
    "currency_code": "currency",
    "qty": "quantity",
    "stock_quantity": "quantity",
    "inventory": "quantity",
    "product_weight": "weight",
    "weight_unit": "unit",
    "measurement_unit": "unit",
    "vendor": "supplier",
    "supplier_name": "supplier",
    "availability": "stock_status",
    "status": "stock_status",
}

CATEGORY_MAP = {
    "electronics": "Electronics",
    "electronic": "Electronics",
    "tech": "Electronics",
    "home and kitchen": "Home & Kitchen",
    "home & kitchen": "Home & Kitchen",
    "home kitchen": "Home & Kitchen",
    "home": "Home & Kitchen",
    "kitchen": "Home & Kitchen",
    "apparel": "Apparel",
    "clothing": "Apparel",
    "fashion": "Apparel",
    "beauty": "Beauty",
    "cosmetics": "Beauty",
    "personal care": "Beauty",
    "sports": "Sports",
    "sport": "Sports",
    "fitness": "Sports",
    "office supplies": "Office Supplies",
    "office": "Office Supplies",
    "stationery": "Office Supplies",
    "accessories": "Accessories",
    "accessory": "Accessories",
}

UNIT_MAP = {
    "kg": ("kg", 1.0),
    "kilogram": ("kg", 1.0),
    "kilograms": ("kg", 1.0),
    "kgs": ("kg", 1.0),
    "g": ("kg", 0.001),
    "gram": ("kg", 0.001),
    "grams": ("kg", 0.001),
    "mg": ("kg", 0.000001),
    "lb": ("kg", 0.45359237),
    "lbs": ("kg", 0.45359237),
    "pound": ("kg", 0.45359237),
    "pounds": ("kg", 0.45359237),
    "oz": ("kg", 0.028349523125),
    "ounce": ("kg", 0.028349523125),
    "ounces": ("kg", 0.028349523125),
}

SUPPORTED_CURRENCIES = {
    "CAD",
    "USD",
    "EUR",
    "GBP",
    "AUD",
    "JPY",
    "CHF",
    "INR",
    "AED",
    "CNY",
    "NZD",
    "SGD",
    "HKD",
    "MXN",
}

CURRENCY_SYMBOLS = {
    "€": "EUR",
    "£": "GBP",
    "CA$": "CAD",
    "C$": "CAD",
    "US$": "USD",
    "A$": "AUD",
}

STOCK_MAP = {
    "in stock": "In Stock",
    "instock": "In Stock",
    "available": "In Stock",
    "out of stock": "Out of Stock",
    "outofstock": "Out of Stock",
    "unavailable": "Out of Stock",
    "backorder": "Backorder",
    "back order": "Backorder",
    "backordered": "Backorder",
}

PRODUCT_ID_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$"

FINDING_COLUMNS = [
    "row",
    "product_id",
    "column",
    "dimension",
    "severity",
    "rule",
    "value",
    "message",
]

AUDIT_COLUMNS = [
    "row",
    "product_id",
    "column",
    "original_value",
    "corrected_value",
    "operation",
]

CLEANING_OPTIONS = {
    "missing": "Normalize missing-value representations",
    "whitespace": "Trim whitespace from text fields",
    "categories": "Standardize recognized categories",
    "currencies": "Standardize currency codes",
    "prices": "Parse unambiguous price formats",
    "quantities": "Convert valid quantities to numbers",
    "units": "Convert supported weight units to kilograms",
    "stock": "Standardize recognized stock statuses",
}
