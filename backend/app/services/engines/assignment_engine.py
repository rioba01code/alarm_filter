class AssignmentEngine:
    """
    Assign SCADA alarms to the most appropriate operational
    response team based on their normalized category.

    This mapping is used for dashboard routing and forms the
    foundation for personnel notification in the next stage.
    """

    TEAM_MAP = {

        # =====================================================
        # PRIMARY OPERATIONAL CATEGORIES
        # =====================================================

        "DC System": "Substation Maintenance",

        "Protection": "Protection Team",

        "Switchgear": "Protection Team",

        "Transformer": "Transformer Maintenance",

        "Communication": "SCADA Team",

        "Instrumentation": "Instrumentation Team",

        "Temperature": "Field Maintenance",

        "Safety": "Safety & Emergency Team",

        "Power Supply": "Electrical Team",

        # =====================================================
        # GENERAL / FALLBACK
        # =====================================================

        "General": "Operations",

    }

    @classmethod
    def assign(cls, category):

        if category is None:
            return "Operations"

        category = str(category).strip()

        if not category:
            return "Operations"

        return cls.TEAM_MAP.get(
            category,
            "Operations"
        )