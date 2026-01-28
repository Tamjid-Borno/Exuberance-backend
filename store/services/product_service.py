from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Optional, Iterable

from django.db import transaction
from django.utils.text import slugify
from django.core.exceptions import ValidationError

import bleach

from store.models import Product, Category

# ==================================================
# PRODUCT SERVICE
# --------------------------------------------------
# Business logic ONLY
# - No views
# - No serializers
# - No permissions
# - No request/response objects
# ==================================================


# ==================================================
# HTML SANITIZATION CONFIG (RICH CONTENT)
# ==================================================
# NOTE:
# - Admin is trusted, but HTML must still be sanitized
# - We allow STRUCTURE + STYLE, not scripts or embeds
# - Fonts should be controlled globally via CSS
# ==================================================

ALLOWED_HTML_TAGS = [
    "p", "br",
    "strong", "em", "u", "s",
    "ul", "ol", "li",
    "h1", "h2", "h3", "h4",
    "blockquote",
    "span", "div",
]

ALLOWED_HTML_ATTRIBUTES = {
    "*": ["class", "style"],
}

ALLOWED_HTML_STYLES = [
    "color",
    "background-color",
    "text-align",
    "margin",
    "margin-left",
    "margin-right",
    "margin-top",
    "margin-bottom",
    "padding",
    "padding-left",
    "padding-right",
    "padding-top",
    "padding-bottom",
    "font-weight",
    "font-style",
    "text-decoration",
    "line-height",
]


def sanitize_html(html: str) -> str:
    """
    Sanitize rich HTML content written by admin editors.

    Guarantees:
    - No scripts
    - No event handlers
    - No unsafe attributes
    - Clean, render-safe HTML
    """
    return bleach.clean(
        html or "",
        tags=ALLOWED_HTML_TAGS,
        attributes=ALLOWED_HTML_ATTRIBUTES,
        styles=ALLOWED_HTML_STYLES,
        strip=True,
    )


# ==================================================
# PRODUCT STATUS TOGGLE
# ==================================================

@transaction.atomic
def toggle_product_active(
    *,
    product: Product,
    actor_type: str,
    actor_identifier: str,
) -> bool:
    if not isinstance(product, Product):
        raise ValidationError("Invalid product instance.")

    product.is_active = not product.is_active
    product.save(update_fields=["is_active"])

    return True


# ==================================================
# PRODUCT CREATION (MINIMAL V1)
# ==================================================

@transaction.atomic
def create_product(
    *,
    name: str,
    slug: Optional[str],
    price,
    is_active: bool = True,
    actor_type: str,
    actor_identifier: str,
) -> Product:
    if not name or not name.strip():
        raise ValidationError({"name": "Product name is required."})

    name = name.strip()

    try:
        price = Decimal(price)
    except (InvalidOperation, TypeError):
        raise ValidationError({"price": "Invalid price value."})

    if price < 0:
        raise ValidationError({"price": "Price cannot be negative."})

    base_slug = slug or name
    slug = slugify(base_slug)

    if not slug:
        raise ValidationError({"slug": "Unable to generate a valid slug."})

    if Product.objects.filter(slug=slug).exists():
        raise ValidationError({
            "slug": "A product with this slug already exists."
        })

    product = Product.objects.create(
        name=name,
        slug=slug,
        price=price,
        is_active=bool(is_active),
    )

    return product


# ==================================================
# PRODUCT BASIC INFO UPDATE (NAME / SLUG)
# ==================================================

@transaction.atomic
def update_product_basic_info(
    *,
    product: Product,
    name: str,
    slug: str,
    actor_type: str,
    actor_identifier: str,
) -> Product:
    if not isinstance(product, Product):
        raise ValidationError("Invalid product instance.")

    if not name or not name.strip():
        raise ValidationError({"name": "Product name is required."})

    if not slug or not slug.strip():
        raise ValidationError({"slug": "Product slug is required."})

    name = name.strip()
    slug = slugify(slug.strip())

    if Product.objects.exclude(pk=product.pk).filter(slug=slug).exists():
        raise ValidationError({
            "slug": "Another product already uses this slug."
        })

    product.name = name
    product.slug = slug
    product.save(update_fields=["name", "slug"])

    return product


# ==================================================
# PRODUCT CATEGORY ASSIGNMENT (ADMIN)
# ==================================================

@transaction.atomic
def update_product_categories(
    *,
    product: Product,
    category_ids: Iterable[int],
    actor_type: str,
    actor_identifier: str,
) -> Product:
    if not isinstance(product, Product):
        raise ValidationError("Invalid product instance.")

    ids = set(int(cid) for cid in category_ids)

    categories = list(
        Category.objects.filter(
            id__in=ids,
            is_active=True,
        )
    )

    if len(categories) != len(ids):
        raise ValidationError({
            "categories": "One or more categories are invalid or inactive."
        })

    product.categories.set(categories)

    return product


# ==================================================
# PRODUCT UPDATE (ADMIN PATCH — PRICE / FLAGS)
# ==================================================

@transaction.atomic
def update_product(
    *,
    product: Product,
    price: Optional[Decimal | str] = None,
    old_price: Optional[Decimal | str | None] = None,
    is_active: Optional[bool] = None,
    is_featured: Optional[bool] = None,
    actor_type: str,
    actor_identifier: str,
) -> Product:
    if not isinstance(product, Product):
        raise ValidationError("Invalid product instance.")

    updated_fields: list[str] = []

    if price is not None:
        try:
            price = Decimal(price)
        except (InvalidOperation, TypeError):
            raise ValidationError({"price": "Invalid price value."})

        if price < 0:
            raise ValidationError({"price": "Price cannot be negative."})

        product.price = price
        updated_fields.append("price")

    if old_price is not None:
        if old_price in ("", None):
            product.old_price = None
            updated_fields.append("old_price")
        else:
            try:
                old_price = Decimal(old_price)
            except (InvalidOperation, TypeError):
                raise ValidationError({
                    "old_price": "Invalid old price value."
                })

            if old_price < 0:
                raise ValidationError({
                    "old_price": "Old price cannot be negative."
                })

            effective_price = price if price is not None else product.price

            if old_price <= effective_price:
                raise ValidationError({
                    "old_price": "Old price must be greater than price."
                })

            product.old_price = old_price
            updated_fields.append("old_price")

    if is_active is not None:
        product.is_active = bool(is_active)
        updated_fields.append("is_active")

    if is_featured is not None:
        product.is_featured = bool(is_featured)
        updated_fields.append("is_featured")

    if updated_fields:
        product.save(update_fields=updated_fields)

    return product


# ==================================================
# PRODUCT DESCRIPTION UPDATE (RICH HTML)
# ==================================================

@transaction.atomic
def update_product_description(
    *,
    product: Product,
    description: str,
    actor_type: str,
    actor_identifier: str,
) -> Product:
    """
    Update rich HTML product description.

    Rules:
    - HTML is sanitized
    - No scripts or unsafe attributes
    - Fonts controlled globally (CSS), not per-product
    """

    if not isinstance(product, Product):
        raise ValidationError("Invalid product instance.")

    clean_description = sanitize_html(description)

    product.description = clean_description
    product.save(update_fields=["description"])

    return product
