from ninja import Router

from .schemas import BarcodeIn, ErrorOut, ProductOut
from .services import search_go_upc, search_miswag, translate_product

router = Router()


@router.post("/check/", response={200: ProductOut, 404: ErrorOut})
def check_barcode(request, payload: BarcodeIn):
    """
    Look up a product by barcode number.

    Searches through multiple layers:
    1. Local miswag.db database
    2. go-upc.com web scraping
    3. (Coming soon)

    Name and description are translated to Arabic.
    """
    # Layer 1: Search miswag.db
    result = search_miswag(payload.barcode)
    if result:
        return 200, translate_product(result)

    # Layer 2: Scrape go-upc.com
    result = search_go_upc(payload.barcode)
    if result:
        return 200, translate_product(result)

    return 404, {"error": f"Product not found for barcode: {payload.barcode}"}
