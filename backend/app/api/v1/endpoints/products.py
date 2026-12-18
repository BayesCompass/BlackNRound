from fastapi import APIRouter, Depends, File, UploadFile
from sqlalchemy.orm import Session

from app.auth.dependencies import require_module, require_roles
from app.db.session import get_db
from app.models.access import User
from app.schemas.products import (
    Catalogue,
    DiscountListWrite,
    GstRateUpdate,
    PriceListSave,
    PriceUpdate,
    ProductCreate,
    ProductDiscountCreate,
    ProductDiscountUpdate,
    SchemeCreate,
    ServicesUpdate,
)
from app.services import products_admin

router = APIRouter()

_PRICE_ROLES = ("owner", "manager")
_GST_ROLES = ("owner", "accounts")


@router.get("/products/catalogue", response_model=Catalogue, response_model_exclude_none=True)
def read_catalogue(db: Session = Depends(get_db), actor: User = Depends(require_module("products"))) -> dict:
    return products_admin.read_catalogue(db, actor)


@router.post("/products", response_model=Catalogue, status_code=201, response_model_exclude_none=True)
def create_product(
    payload: ProductCreate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(*_PRICE_ROLES)),
) -> dict:
    return products_admin.create_product(db, actor, payload)


@router.post("/products/import/preview")
async def preview_product_import(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(*_PRICE_ROLES)),
) -> dict:
    return products_admin.preview_product_import(db, actor, await file.read(1_000_001))


@router.post("/products/import", response_model=Catalogue, response_model_exclude_none=True)
async def confirm_product_import(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(*_PRICE_ROLES)),
) -> dict:
    return products_admin.confirm_product_import(db, actor, await file.read(1_000_001))


@router.patch("/products/{product_id}/prices", response_model=Catalogue, response_model_exclude_none=True)
def update_prices(
    product_id: int,
    payload: PriceUpdate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(*_PRICE_ROLES)),
) -> dict:
    return products_admin.update_prices(db, actor, product_id, payload)


@router.post("/products/brands/{brand_code}/price-lists", response_model=Catalogue, status_code=201, response_model_exclude_none=True)
def save_price_list(
    brand_code: str,
    payload: PriceListSave,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(*_PRICE_ROLES)),
) -> dict:
    return products_admin.save_price_list(db, actor, brand_code, payload)


@router.put("/products/brands/{brand_code}/discounts", response_model=Catalogue, response_model_exclude_none=True)
def update_discounts(
    brand_code: str,
    payload: DiscountListWrite,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(*_PRICE_ROLES)),
) -> dict:
    return products_admin.update_discounts(db, actor, brand_code, payload)


@router.post("/products/discounts", response_model=Catalogue, status_code=201, response_model_exclude_none=True)
def add_product_discount(
    payload: ProductDiscountCreate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(*_PRICE_ROLES)),
) -> dict:
    return products_admin.add_product_discount(db, actor, payload)


@router.patch("/products/discounts/{discount_id}", response_model=Catalogue, response_model_exclude_none=True)
def update_product_discount(
    discount_id: int,
    payload: ProductDiscountUpdate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(*_PRICE_ROLES)),
) -> dict:
    return products_admin.update_product_discount(db, actor, discount_id, payload)


@router.delete("/products/discounts/{discount_id}", response_model=Catalogue, response_model_exclude_none=True)
def remove_product_discount(
    discount_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(*_PRICE_ROLES)),
) -> dict:
    return products_admin.remove_product_discount(db, actor, discount_id)


@router.post("/products/schemes", response_model=Catalogue, status_code=201, response_model_exclude_none=True)
def create_scheme(
    payload: SchemeCreate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(*_PRICE_ROLES)),
) -> dict:
    return products_admin.create_scheme(db, actor, payload)


@router.patch("/products/gst/{code}", response_model=Catalogue, response_model_exclude_none=True)
def update_gst(
    code: str,
    payload: GstRateUpdate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(*_GST_ROLES)),
) -> dict:
    return products_admin.update_gst(db, actor, code, payload)


@router.put("/products/services", response_model=Catalogue, response_model_exclude_none=True)
def update_services(
    payload: ServicesUpdate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(*_PRICE_ROLES)),
) -> dict:
    return products_admin.update_services(db, actor, payload)
