from rest_framework import generics
from rest_framework.response import Response

from store.models import Category, Product
from store.serializers import (
    CategoryTreeSerializer,
    CategoryCardSerializer,
    ProductListSerializer,
)


# ==================================================
# CATEGORY TREE (NAVBAR / MENUS / FILTERS)
# ==================================================
class CategoryListAPIView(generics.ListAPIView):
    """
    Hierarchical category tree (NO image).

    Used for:
    - Navbar
    - Menus
    - Filters
    """
    serializer_class = CategoryTreeSerializer

    queryset = (
        Category.objects
        .filter(parent__isnull=True)
        .prefetch_related("children__children")
    )


# ==================================================
# CATEGORY DETAIL (CATEGORY PAGE)
# ==================================================
class CategoryDetailAPIView(generics.RetrieveAPIView):
    """
    Category detail endpoint.

    Returns:
    - category info
    - child categories (cards)
    - products directly under this category
    """

    queryset = Category.objects.all()
    lookup_field = "slug"

    def retrieve(self, request, *args, **kwargs):
        category = self.get_object()

        # -----------------------------
        # Child categories (cards)
        # -----------------------------
        child_categories = (
            Category.objects
            .filter(parent=category, image__isnull=False)
        )

        # -----------------------------
        # Products directly in category
        # -----------------------------
        products = (
            Product.objects
            .filter(
                categories=category,
                is_active=True,
            )
            .select_related()
            .distinct()
        )

        return Response({
            "category": {
                "id": category.id,
                "name": category.name,
                "slug": category.slug,
            },
            "children": CategoryCardSerializer(
                child_categories,
                many=True,
                context={"request": request},
            ).data,
            "products": ProductListSerializer(
                products,
                many=True,
                context={"request": request},
            ).data,
        })


# ==================================================
# CATEGORY CARDS (LANDING PAGE ONLY)
# ==================================================
class CategoryCardListAPIView(generics.ListAPIView):
    """
    Flat category list WITH image.

    Used ONLY for:
    - Landing page category cards
    """
    serializer_class = CategoryCardSerializer

    queryset = (
        Category.objects
        .filter(
            parent__isnull=True,
            image__isnull=False,
        )
    )
