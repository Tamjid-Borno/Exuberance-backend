from django.shortcuts import get_object_or_404

from rest_framework.views import APIView
from rest_framework.permissions import IsAdminUser
from rest_framework.response import Response
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import JSONParser

from store.models import Product


class AdminProductDescriptionUpdateView(APIView):
    """
    Admin-only endpoint for updating product description (HTML).

    PATCH /api/admin/products/<pk>/description/

    Contract:
    - Accepts JSON body: { "description": "<html>" }
    - Description may be empty string
    - Returns minimal mutation confirmation
    """

    permission_classes = [IsAdminUser]
    parser_classes = [JSONParser]  # 🔥 CRITICAL FIX

    def patch(self, request, pk: int):
        product = get_object_or_404(Product, pk=pk)

        if not isinstance(request.data, dict):
            raise ValidationError({
                "detail": "Invalid JSON payload."
            })

        description = request.data.get("description", "")

        if not isinstance(description, str):
            raise ValidationError({
                "description": "Must be a string."
            })

        # Normalize (important for editors)
        description = description.strip()

        # Save
        product.description = description
        product.save(update_fields=["description"])

        return Response(
            {
                "id": product.id,
                "updated_at": product.updated_at.isoformat(),
            },
            status=status.HTTP_200_OK,
        )
