import json
import sqlite3
from pathlib import Path

import requests
from bs4 import BeautifulSoup
from translate import Translator

from .schemas import ProductOut, TranslatedField

MISWAG_DB_PATH = Path(__file__).resolve().parent.parent / "miswag.db"


def search_miswag(barcode: str) -> dict | None:
    """
    Layer 1: Search the local miswag.db for a product by its SKU.
    Returns a raw dict if found, otherwise None.
    """
    if not MISWAG_DB_PATH.exists():
        return None

    try:
        conn = sqlite3.connect(str(MISWAG_DB_PATH))
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT sku, name, description, primary_image, gallery_images,
                   merchant_name, brand, original_price, category
            FROM products
            WHERE sku = ?
            LIMIT 1
            """,
            (barcode,),
        )
        row = cursor.fetchone()
    except sqlite3.DatabaseError:
        return None
    finally:
        conn.close()

    if row is None:
        return None

    # Parse gallery_images JSON string into a list
    other_images = None
    if row["gallery_images"]:
        try:
            other_images = json.loads(row["gallery_images"])
            if not isinstance(other_images, list):
                other_images = None
        except (json.JSONDecodeError, TypeError):
            other_images = None

    # Extract only the first word of the category
    category = None
    if row["category"] and isinstance(row["category"], str):
        category = row["category"].split()[0] if row["category"].strip() else None

    return {
        "name": row["name"] or "",
        "sku": row["sku"],
        "description": row["description"],
        "primary_image": row["primary_image"],
        "other_images": other_images,
        "price": row["original_price"],
        "brand": row["brand"],
        "category": category,
        "merchant": row["merchant_name"],
    }


GO_UPC_URL = "https://go-upc.com/search"
GO_UPC_HEADERS = {
    "Accept": (
        "text/html,application/xhtml+xml,application/xml;"
        "q=0.9,image/avif,image/webp,image/apng,*/*;"
        "q=0.8,application/signed-exchange;v=b3;q=0.7"
    ),
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
}


def search_go_upc(barcode: str) -> dict | None:
    """
    Layer 2: Scrape product info from go-upc.com by barcode.
    Returns a raw dict if found, otherwise None.
    """
    try:
        resp = requests.get(
            GO_UPC_URL,
            params={"q": barcode},
            headers=GO_UPC_HEADERS,
            timeout=10,
        )
        resp.raise_for_status()
    except requests.RequestException:
        return None

    soup = BeautifulSoup(resp.text, "html.parser")

    # Product name
    name_tag = soup.select_one("h1.product-name")
    if not name_tag:
        return None
    name = name_tag.get_text(strip=True)

    # Product image
    primary_image = None
    img_tag = soup.select_one(".product-image img")
    if img_tag and img_tag.get("src"):
        primary_image = img_tag["src"]

    # Description
    description = None
    for h2 in soup.find_all("h2"):
        if "Description" in h2.get_text():
            span = h2.find_next_sibling("span")
            if span:
                description = span.get_text(strip=True) or None
            break

    # Metadata table (Brand, Category, etc.)
    brand = None
    category = None
    for td in soup.find_all("td", class_="metadata-label"):
        label = td.get_text(strip=True)
        value_td = td.find_next_sibling("td")
        if not value_td:
            continue
        value = value_td.get_text(strip=True)

        if label == "Brand":
            brand = value or None
        elif label == "Category":
            category = value.split()[0] if value.strip() else None

    return {
        "name": name,
        "sku": barcode,
        "description": description,
        "primary_image": primary_image,
        "other_images": None,
        "price": None,
        "brand": brand,
        "category": category,
        "merchant": None,
    }


def _translate_text(translator: Translator, text: str | None) -> TranslatedField | None:
    """Translate a single text field, returning both en and ar."""
    if not text:
        return None
    try:
        ar = translator.translate(text)
    except Exception:
        ar = text  # Fallback to original if translation fails
    return TranslatedField(en=text, ar=ar)


def translate_product(data: dict) -> ProductOut:
    """
    Build a ProductOut with TranslatedField for name, description, category.
    Translates English text to Arabic, keeping both versions.
    """
    translator = Translator(from_lang="en", to_lang="ar")

    name_field = _translate_text(translator, data.get("name") or "")
    if name_field is None:
        name_field = TranslatedField(en="", ar="")

    return ProductOut(
        name=name_field,
        sku=data.get("sku"),
        description=_translate_text(translator, data.get("description")),
        primary_image=data.get("primary_image"),
        other_images=data.get("other_images"),
        price=data.get("price"),
        brand=data.get("brand"),
        category=_translate_text(translator, data.get("category")),
        merchant=data.get("merchant"),
    )
