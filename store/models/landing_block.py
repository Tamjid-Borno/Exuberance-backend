from django.db import models
from django.utils.translation import gettext_lazy as _

from store.models.landing_comfort import ComfortCategoryRail
from store.models.landing import HotCategoryBlock


class LandingBlock(models.Model):
    """
    CMS-driven landing page layout block.

    Each row represents ONE block on the landing page.
    Admin controls:
    - which block appears
    - in what order
    - whether it is active
    """

    # ==================================================
    # BLOCK TYPES (STRICT, CMS-CONTROLLED)
    # ==================================================
    class BlockType(models.TextChoices):
        HERO = "hero", _("Hero Banner")
        MENU = "menu", _("Landing Menu")
        FEATURED = "featured", _("Featured Categories")
        HOT = "hot", _("Hot Categories Block")  # 🔥 COLLECTIVE
        COMFORT_BLOCK = "comfort_block", _("Comfort Editorial Block")
        COMFORT_RAIL = "comfort_rail", _("Comfort Rail")

    # ==================================================
    # CORE CMS FIELDS
    # ==================================================
    block_type = models.CharField(
        max_length=32,
        choices=BlockType.choices,
        db_index=True,
        help_text=_("Type of block to render on landing page"),
    )

    ordering = models.PositiveIntegerField(
        default=0,
        help_text=_("Lower numbers appear first on the page"),
    )

    is_active = models.BooleanField(
        default=True,
        help_text=_("Uncheck to temporarily hide this block"),
    )

    # ==================================================
    # BLOCK-SPECIFIC RELATIONS (CMS-CONTROLLED)
    # ==================================================

    # 🔥 HOT CATEGORY BLOCK (COLLECTIVE)
    hot_category_block = models.ForeignKey(
        HotCategoryBlock,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="landing_blocks",
        help_text=_(
            "Required ONLY when block type is 'hot'. "
            "Must be empty for all other block types."
        ),
    )

    # 🔥 COMFORT RAIL (UNCHANGED & STABLE)
    comfort_rail = models.ForeignKey(
        ComfortCategoryRail,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="landing_blocks",
        help_text=_(
            "Required ONLY when block type is 'comfort_rail'. "
            "Must be empty for all other block types."
        ),
    )

    # ==================================================
    # SYSTEM FIELDS
    # ==================================================
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("ordering", "id")
        verbose_name = _("Landing Block")
        verbose_name_plural = _("Landing Blocks")

    def __str__(self) -> str:
        return f"{self.get_block_type_display()} — order {self.ordering}"
