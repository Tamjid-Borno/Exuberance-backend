from django.contrib import admin
from django.utils.translation import gettext_lazy as _

from store.models import LandingBlock
from store.models.landing import HotCategoryBlock


@admin.register(LandingBlock)
class LandingBlockAdmin(admin.ModelAdmin):
    """
    CMS controller for landing page layout.

    RESPONSIBILITY:
    - Control WHICH blocks appear on landing page
    - Control ORDER of blocks
    - Enforce block-specific configuration strictly
    """

    list_display = (
        "ordering",
        "block_type",
        "hot_category_block",
        "comfort_rail",
        "is_active",
        "created_at",
    )

    list_display_links = ("block_type",)

    list_editable = ("ordering", "is_active")

    list_filter = ("block_type", "is_active")

    ordering = ("ordering", "id")

    readonly_fields = ("created_at",)

    fieldsets = (
        (
            _("Block Configuration"),
            {
                "fields": (
                    "block_type",
                    "ordering",
                    "is_active",
                ),
            },
        ),
        (
            _("Hot Categories Block Settings"),
            {
                "fields": ("hot_category_block",),
                "description": _(
                    "Required ONLY when block type is 'hot'. "
                    "Select a Hot Category Block (which contains multiple hot categories)."
                ),
            },
        ),
        (
            _("Comfort Rail Settings"),
            {
                "fields": ("comfort_rail",),
                "description": _(
                    "Required ONLY when block type is 'comfort_rail'."
                ),
            },
        ),
        (
            _("System Metadata"),
            {
                "fields": ("created_at",),
            },
        ),
    )

    def save_model(self, request, obj, form, change):
        """
        🔒 HARD CMS GUARD

        Enforces:
        - Correct relation per block type
        - No cross-contamination between block configurations
        """

        if obj.block_type == LandingBlock.BlockType.COMFORT_RAIL:
            if not obj.comfort_rail:
                raise ValueError(
                    "Comfort Rail block requires a Comfort Rail."
                )
            obj.hot_category_block = None

        elif obj.block_type == LandingBlock.BlockType.HOT:
            if not obj.hot_category_block:
                raise ValueError(
                    "Hot block requires a Hot Category Block."
                )
            obj.comfort_rail = None

        else:
            # All other block types must not have block-specific relations
            obj.hot_category_block = None
            obj.comfort_rail = None

        super().save_model(request, obj, form, change)
