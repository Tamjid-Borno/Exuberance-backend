from django.shortcuts import get_object_or_404

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAdminUser
from rest_framework import status
from rest_framework.exceptions import ValidationError

from store.models import ProductAttribute
from store.services.product_attribute_definition_service import (
    create_attribute_definition,
    update_attribute_definition,
    delete_attribute_definition,
)

# ==================================================
# ADMIN ATTRIBUTE DEFINITIONS — LIST & CREATE
# ==================================================

class AdminProductAttributeDefinitionListView(APIView):
    """
    Global product attribute definitions (ADMIN).

    GET:
    - List all attribute definitions (ordered)

    POST:
    - Create new attribute definition
    """

    permission_classes = [IsAdminUser]

    # -----------------------------
    # LIST DEFINITIONS
    # -----------------------------
    def get(self, request):
        attributes = (
            ProductAttribute.objects
            .all()
            .order_by("ordering", "name")
        )

        return Response(
            {
                "items": [
                    {
                        "id": attr.id,
                        "name": attr.name,
                        "ordering": attr.ordering,
                    }
                    for attr in attributes
                ]
            },
            status=status.HTTP_200_OK,
        )

    # -----------------------------
    # CREATE DEFINITION
    # -----------------------------
    def post(self, request):
        data = request.data or {}

        try:
            attr = create_attribute_definition(
                name=data.get("name"),
                ordering=data.get("ordering", 0),
            )
        except ValidationError:
            raise
        except Exception:
            # Defensive fallback — should never happen
            raise ValidationError(
                {"message": "Failed to create attribute definition."}
            )

        return Response(
            {
                "id": attr.id,
                "name": attr.name,
                "ordering": attr.ordering,
            },
            status=status.HTTP_201_CREATED,
        )


# ==================================================
# ADMIN ATTRIBUTE DEFINITIONS — UPDATE & DELETE
# ==================================================

class AdminProductAttributeDefinitionDetailView(APIView):
    """
    Global product attribute definition mutation (ADMIN).

    PATCH:
    - Update attribute name and/or ordering

    DELETE:
    - Delete attribute definition
      (blocked if used by any product)
    """

    permission_classes = [IsAdminUser]

    # -----------------------------
    # UPDATE DEFINITION
    # -----------------------------
    def patch(self, request, pk: int):
        attribute = get_object_or_404(ProductAttribute, pk=pk)
        data = request.data or {}

        try:
            attribute = update_attribute_definition(
                attribute=attribute,
                name=data.get("name"),
                ordering=data.get("ordering"),
            )
        except ValidationError:
            raise
        except Exception:
            raise ValidationError(
                {"message": "Failed to update attribute definition."}
            )

        return Response(
            {
                "id": attribute.id,
                "name": attribute.name,
                "ordering": attribute.ordering,
            },
            status=status.HTTP_200_OK,
        )

    # -----------------------------
    # DELETE DEFINITION
    # -----------------------------
    def delete(self, request, pk: int):
        attribute = get_object_or_404(ProductAttribute, pk=pk)

        try:
            delete_attribute_definition(attribute=attribute)
        except ValidationError:
            raise
        except Exception:
            raise ValidationError(
                {"message": "Failed to delete attribute definition."}
            )

        return Response(
            status=status.HTTP_204_NO_CONTENT
        )
