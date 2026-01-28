from rest_framework.views import APIView
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from django.utils.timezone import now

from store.models import LandingBlock
from store.services.landing_blocks import build_block_payload


class LandingCMSAPIView(APIView):
    """
    CMS Orchestrator for Landing Page

    PURPOSE:
    - Single source of truth for landing layout
    - Admin controls ORDER + VISIBILITY
    - Frontend hydrates heavy data separately

    HARD GUARANTEES:
    - NEVER embed heavy data
    - NEVER throw errors
    - NEVER break homepage
    """

    permission_classes = [AllowAny]

    def get(self, request):
        """
        Returns CMS block layout in admin-defined order.

        Payload rules:
        - Lightweight only (type + IDs)
        - Fully validated via resolver
        - Safe to consume by frontend blindly
        """

        blocks = (
            LandingBlock.objects
            .filter(is_active=True)
            # 🔥 CRITICAL: preload ALL FK-based blocks here
            .select_related(
                "comfort_rail",
                "hot_category_block",   # 🔥 FIXED
            )
            .order_by("ordering", "id")
        )

        items = []

        for block in blocks:
            try:
                payload = build_block_payload(block)
            except Exception as exc:
                # 🔥 Absolute fail-safe
                print(
                    "[CMS] Fatal block serialization error:",
                    {
                        "block_id": block.id,
                        "block_type": block.block_type,
                        "error": str(exc),
                    }
                )
                continue

            # Resolver intentionally skipped block
            if not payload:
                continue

            items.append(payload)

        return Response(
            {
                "meta": {
                    "page": "landing",
                    "section": "cms",
                    "generated_at": now().isoformat(),
                    "total_blocks": len(items),
                },
                "items": items,
            }
        )
