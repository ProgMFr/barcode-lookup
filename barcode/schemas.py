from ninja import Schema


class BarcodeIn(Schema):
    barcode: str


class TranslatedField(Schema):
    en: str
    ar: str


class ProductOut(Schema):
    name: TranslatedField
    sku: str | None = None
    description: TranslatedField | None = None
    primary_image: str | None = None
    other_images: list[str] | None = None
    price: float | None = None
    brand: str | None = None
    category: TranslatedField | None = None
    merchant: str | None = None


class ErrorOut(Schema):
    error: str
