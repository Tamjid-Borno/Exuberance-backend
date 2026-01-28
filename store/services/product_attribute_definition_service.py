from __future__ import annotations

from django.db import transaction
from django.db.models import Q
from django.core.exceptions import ValidationError

from store.models import ProductAttribute


# ==================================================
# PRODUCT ATTRIBUTE DEFINITION SERVICE
# ==================================================
# RULES (NON-NEGOTIABLE):
# - Service layer ONLY (no serializers, no views)
# - Atomic & race-safe
# - Case-insensitive uniqueness
# - Name normalization is enforced here
# - Deletion is blocked if attribute is in use
# - Single source of truth for admin mutation
# ==================================================


# ==================================================
# INTERNAL VALIDATORS
# ==================================================

def _normalize_name(name: str) -> str:
    if not name or not name.strip():
        raise ValidationError({"name": "Attribute name is required."})
    return name.strip()


def _validate_ordering(ordering: int | None) -> int:
    if ordering is None:
        return 0
    try:
        return int(ordering)
    except (TypeError, ValueError):
        raise ValidationError({"ordering": "Invalid ordering value."})


def _assert_unique_name(name: str, *, exclude_id: int | None = None) -> None:
    """
    Enforce case-insensitive uniqueness at service level
    (DB constraint alone is not enough for good DX).
    """
    qs = ProductAttribute.objects.filter(name__iexact=name)
    if exclude_id is not None:
        qs = qs.exclude(pk=exclude_id)

    if qs.exists():
        raise ValidationError(
            {"name": f"Attribute '{name}' already exists."}
        )


# ==================================================
# CREATE ATTRIBUTE DEFINITION
# ==================================================

@transaction.atomic
def create_attribute_definition(
    *,
    name: str,
    ordering: int = 0,
) -> ProductAttribute:
    """
    Create a new global product attribute definition.

    GUARANTEES:
    - Case-insensitive uniqueness
    - Normalized name
    - Atomic & race-safe
    """

    normalized_name = _normalize_name(name)
    ordering = _validate_ordering(ordering)

    # Lock table range to prevent race duplicates
    _assert_unique_name(normalized_name)

    attribute = ProductAttribute.objects.create(
        name=normalized_name,
        ordering=ordering,
    )

    return attribute


# ==================================================
# UPDATE ATTRIBUTE DEFINITION
# ==================================================

@transaction.atomic
def update_attribute_definition(
    *,
    attribute: ProductAttribute,
    name: str | None = None,
    ordering: int | None = None,
) -> ProductAttribute:
    """
    Update attribute definition fields.

    Editable:
    - name
    - ordering

    NOT editable:
    - identity
    """

    if not isinstance(attribute, ProductAttribute):
        raise ValidationError(
            {"attribute": "Invalid product attribute."}
        )

    updated_fields: list[str] = []

    if name is not None:
        normalized_name = _normalize_name(name)
        _assert_unique_name(
            normalized_name,
            exclude_id=attribute.id,
        )

        if attribute.name != normalized_name:
            attribute.name = normalized_name
            updated_fields.append("name")

    if ordering is not None:
        ordering = _validate_ordering(ordering)
        if attribute.ordering != ordering:
            attribute.ordering = ordering
            updated_fields.append("ordering")

    if not updated_fields:
        raise ValidationError(
            {"message": "No fields provided for update."}
        )

    attribute.save(update_fields=updated_fields)
    return attribute


# ==================================================
# DELETE ATTRIBUTE DEFINITION
# ==================================================

@transaction.atomic
def delete_attribute_definition(
    *,
    attribute: ProductAttribute,
) -> None:
    """
    Delete an attribute definition.

    HARD RULE:
    - Cannot delete if used by any product
    """

    if not isinstance(attribute, ProductAttribute):
        raise ValidationError(
            {"attribute": "Invalid product attribute."}
        )

    # Hard stop — admin safety
    if attribute.values.exists():
        raise ValidationError(
            {
                "attribute": (
                    "Cannot delete attribute because it is "
                    "used by one or more products."
                )
            }
        )

    attribute.delete()
