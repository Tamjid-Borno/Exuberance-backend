from __future__ import annotations

from django.shortcuts import get_object_or_404
from django.db.models import Sum
from django.db.models.functions import Coalesce
from django.db import transaction

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAdminUser
from rest_framework import status
from rest_framework.exceptions import ValidationError

from store.models import Product, Category
from store.services.product_service import (
    create_product,
    update_product,
    update_product_description,
    toggle_product_active,
)

# ==================================================
# CONSTANTS — SINGLE SOURCE OF TRUTH
# ==================================================

DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 100


# ==================================================
# ADMIN PRODUCT LIST + CREATE
# ==================================================

class AdminProductListView(APIView):
    """
    Admin-only product list & creation endpoint.

    Guarantees:
    - Paginated
    - Stock-safe aggregation
    - Read-only listing logic
    """

    permission_classes = [IsAdminUser]

    def get(self, request):
        qs = (
            Product.objects
            .annotate(
                total_stock=Coalesce(Sum("variants__stock"), 0)
            )
            .order_by("-created_at")
        )

        try:
            page = int(request.query_params.get("page", 1))
            page_size = int(
                request.query_params.get("page_size", DEFAULT_PAGE_SIZE)
            )
        except (TypeError, ValueError):
            raise ValidationError({
                "message": "Invalid pagination parameters."
            })

        page = max(page, 1)
        page_size = min(max(page_size, 1), MAX_PAGE_SIZE)

        total = qs.count()
        start = (page - 1) * page_size
        end = start + page_size

        products = qs[start:end]

        return Response(
            {
                "meta": {
                    "page": page,
                    "page_size": page_size,
                    "total": total,
                    "has_next": end < total,
                    "has_prev": start > 0,
                },
                "items": [
                    {
                        "id": p.id,
                        "name": p.name,
                        "price": str(p.price),
                        "is_active": p.is_active,
                        "total_stock": int(p.total_stock),
                        "created_at": p.created_at.isoformat(),
                    }
                    for p in products
                ],
            },
            status=status.HTTP_200_OK,
        )

    def post(self, request):
        """
        Create a product (minimal v1).

        Explicitly excludes:
        - categories
        - variants
        - images
        - attributes
        - description
        """

        data = request.data or {}

        try:
            product = create_product(
                name=data.get("name"),
                slug=data.get("slug"),
                price=data.get("price"),
                is_active=data.get("is_active", True),
                actor_type="admin",
                actor_identifier=f"admin:{request.user.pk}",
            )
        except ValidationError:
            raise
        except Exception:
            raise ValidationError({
                "message": "Failed to create product."
            })

        return Response(
            {
                "id": product.id,
                "name": product.name,
                "slug": product.slug,
                "price": str(product.price),
                "is_active": product.is_active,
                "created_at": product.created_at.isoformat(),
            },
            status=status.HTTP_201_CREATED,
        )


# ==================================================
# ADMIN PRODUCT DETAIL + CORE UPDATE
# ==================================================

class AdminProductDetailView(APIView):
    """
    Admin-only product detail & mutation endpoint.

    Backend is SINGLE SOURCE OF TRUTH.
    """

    permission_classes = [IsAdminUser]

    def get(self, request, pk: int):
        product = get_object_or_404(
            Product.objects.prefetch_related(
                "variants",
                "attribute_values__attribute",
                "images",
                "categories",
            ),
            pk=pk,
        )

        primary_image = (
            product.images
            .filter(is_primary=True)
            .order_by("ordering", "id")
            .first()
        )

        return Response(
            {
                # CORE
                "id": product.id,
                "name": product.name,
                "slug": product.slug,
                "description": product.description,
                "price": str(product.price),
                "old_price": (
                    str(product.old_price)
                    if product.old_price is not None
                    else None
                ),
                "is_active": product.is_active,
                "is_featured": product.is_featured,

                # CATEGORIES
                "categories": [
                    {
                        "id": c.id,
                        "name": c.name,
                        "slug": c.slug,
                        "parent_id": c.parent_id,
                    }
                    for c in product.categories.all()
                ],

                "created_at": product.created_at.isoformat(),
                "updated_at": product.updated_at.isoformat(),

                # PRIMARY IMAGE
                "main_image": (
                    request.build_absolute_uri(primary_image.image.url)
                    if primary_image
                    else None
                ),

                # GALLERY
                "images": [
                    {
                        "id": img.id,
                        "image": request.build_absolute_uri(img.image.url),
                        "alt_text": img.alt_text,
                        "is_primary": img.is_primary,
                        "ordering": img.ordering,
                        "created_at": img.created_at.isoformat(),
                    }
                    for img in product.images.all().order_by("ordering", "id")
                ],

                # VARIANTS
                "variants": [
                    {
                        "id": v.id,
                        "size": v.size,
                        "color": v.color,
                        "stock": v.stock,
                    }
                    for v in product.variants.all()
                ],

                # ATTRIBUTES
                "attributes": [
                    {
                        "id": av.id,
                        "name": av.attribute.name,
                        "value": av.value,
                        "ordering": av.ordering,
                    }
                    for av in product.attribute_values.all().order_by("ordering", "id")
                ],
            },
            status=status.HTTP_200_OK,
        )

    def patch(self, request, pk: int):
        """
        PATCH semantics:
        - Safe partial updates
        - Price / flags
        - Category assignment
        """

        product = get_object_or_404(Product, pk=pk)
        data = request.data or {}

        # --------------------------------------------
        # CORE PRODUCT UPDATE
        # --------------------------------------------
        try:
            product = update_product(
                product=product,
                price=data.get("price"),
                old_price=data.get("old_price"),
                is_active=data.get("is_active"),
                is_featured=data.get("is_featured"),
                actor_type="admin",
                actor_identifier=f"admin:{request.user.pk}",
            )
        except ValidationError:
            raise
        except Exception:
            raise ValidationError({
                "message": "Failed to update product."
            })

        # --------------------------------------------
        # CATEGORY ASSIGNMENT
        # --------------------------------------------
        if "category_ids" in data:
            category_ids = data.get("category_ids")

            if not isinstance(category_ids, list):
                raise ValidationError({
                    "category_ids": "Must be a list of category IDs."
                })

            categories = list(
                Category.objects.filter(
                    id__in=category_ids,
                    is_active=True,
                )
            )

            if len(categories) != len(set(category_ids)):
                raise ValidationError({
                    "category_ids": "One or more categories are invalid or inactive."
                })

            with transaction.atomic():
                product.categories.set(categories)

        product.refresh_from_db()

        return Response(
            {
                "id": product.id,
                "price": str(product.price),
                "old_price": (
                    str(product.old_price)
                    if product.old_price is not None
                    else None
                ),
                "is_active": product.is_active,
                "is_featured": product.is_featured,
                "updated_at": product.updated_at.isoformat(),
            },
            status=status.HTTP_200_OK,
        )


# ==================================================
# ADMIN PRODUCT DESCRIPTION UPDATE (RICH HTML)
# ==================================================

class AdminProductDescriptionUpdateView(APIView):
    """
    Dedicated endpoint for updating rich product description.

    Reason:
    - Long HTML content
    - Independent save cycle
    - Avoids bloating core PATCH
    """

    permission_classes = [IsAdminUser]

    def patch(self, request, pk: int):
        product = get_object_or_404(Product, pk=pk)
        description = request.data.get("description")

        if not isinstance(description, str):
            raise ValidationError({
                "description": "Description must be a string."
            })

        try:
            product = update_product_description(
                product=product,
                description=description,
                actor_type="admin",
                actor_identifier=f"admin:{request.user.pk}",
            )
        except ValidationError:
            raise
        except Exception:
            raise ValidationError({
                "message": "Failed to update product description."
            })

        return Response(
            {
                "id": product.id,
                "updated_at": product.updated_at.isoformat(),
            },
            status=status.HTTP_200_OK,
        )


# ==================================================
# ADMIN PRODUCT STATUS TOGGLE
# ==================================================

class AdminProductStatusToggleView(APIView):
    """
    Explicit active/inactive toggle endpoint.
    """

    permission_classes = [IsAdminUser]

    def post(self, request, pk: int):
        product = get_object_or_404(Product, pk=pk)

        success = toggle_product_active(
            product=product,
            actor_type="admin",
            actor_identifier=f"admin:{request.user.pk}",
        )

        if not success:
            raise ValidationError({
                "message": "Failed to update product status."
            })

        product.refresh_from_db()

        return Response(
            {
                "id": product.id,
                "is_active": product.is_active,
            },
            status=status.HTTP_200_OK,
        )
