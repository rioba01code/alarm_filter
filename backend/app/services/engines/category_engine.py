import re


class CategoryEngine:
    """
    Categorise normalized SCADA alarms.

    Categories are used for operational grouping and
    response-team assignment.

    Supported alarm sources:

        1. Structured alarm datasets
        2. KPLC SOE Time/text datasets

    The engine recognizes electrical notation such as:

        110VDC
        48VDC
        220VDC
        110 VDC
        110 V DC
        VDC
        DCV
        AC/DC
        DC/AC
    """

    CATEGORY_RULES = {

        # =========================================================
        # DC SYSTEM
        # =========================================================

        "DC System": [

            "dc supply",
            "dc failure",
            "dc fail",
            "dc system",
            "dc bus",
            "dc voltage",
            "dc battery",
            "dc charger",

            "battery charger",
            "battery failure",
            "battery low",
            "battery voltage",
            "battery discharge",
            "battery bank",

            "charger failure",
            "charger fault",
            "charger alarm",

            "dc earth fault",
            "dc insulation fault",

            "mcb ac/dc",
            "ac/dc mcb",
            "ac/dc",
            "dc/ac",

        ],

        # =========================================================
        # PROTECTION
        # =========================================================

        "Protection": [

            "protection relay",
            "main protection",
            "backup protection",
            "protection operated",
            "protection trip",
            "protection failure",

            "earth fault",
            "overcurrent",
            "overvoltage",
            "undervoltage",

            "differential protection",
            "differential trip",

            "distance protection",
            "busbar protection",
            "busbar fault",

            "lockout",
            "lock out",

            "breaker failure",
            "breaker fail",

            "trip circuit",
            "trip coil",

        ],

        # =========================================================
        # CIRCUIT BREAKER / SWITCHGEAR
        # =========================================================

        "Switchgear": [

            "circuit breaker",
            "breaker",
            "switch",
            "isolator",
            "disconnector",
            "earth switch",

            "breaker open",
            "breaker closed",
            "breaker opened",

            "breaker close failure",
            "breaker open failure",

        ],

        # =========================================================
        # TRANSFORMER
        # =========================================================

        "Transformer": [

            "transformer",

            "tx ",
            "tx-",
            "tx1",
            "tx2",
            "tx3",

            "buchholz",
            "oil level",
            "oil temperature",
            "winding temperature",

            "transformer temperature",
            "transformer cooling",

            "cooling failure",
            "fan failure",

            "tap changer",
            "oltc",

            "pressure relief",
            "prv",

        ],

        # =========================================================
        # COMMUNICATION / SCADA
        # =========================================================

        "Communication": [

            "communication failure",
            "communication lost",
            "loss of communication",
            "communication timeout",
            "communication restored",

            "rtu",
            "scada communication",

            "iec 61850",
            "iec-61850",

            "iec 60870",
            "iec-60870",

            "telemetry",

            "link failure",
            "link lost",

            "data link",
            "network failure",

        ],

        # =========================================================
        # MEASUREMENT / INSTRUMENTATION
        # =========================================================

        "Instrumentation": [

            "ct failure",
            "ct fault",

            "vt failure",
            "vt fault",

            "cvt",

            "transducer",
            "measurement failure",
            "metering failure",

            "analog input",
            "analogue input",

            "signal failure",

        ],

        # =========================================================
        # TEMPERATURE / ENVIRONMENTAL
        # =========================================================

        "Temperature": [

            "temperature high",
            "temperature low",

            "high temperature",
            "low temperature",

            "overtemperature",
            "over temperature",

            "thermal alarm",

            "fan failure",
            "cooling failure",

        ],

        # =========================================================
        # FIRE / SAFETY
        # =========================================================

        "Safety": [

            "fire alarm",
            "fire",
            "smoke",

            "arc flash",

            "gas alarm",

            "intrusion",

            "door alarm",
            "door open",

        ],

        # =========================================================
        # AC / AUXILIARY POWER SUPPLY
        # =========================================================

        "Power Supply": [

            "ac supply",
            "ac failure",
            "ac fail",

            "auxiliary supply",
            "aux supply",

            "power supply failure",
            "power failure",

            "voltage low",
            "voltage high",

        ],
    }

    CATEGORY_ORDER = [

        # DC MUST COME FIRST.
        "DC System",

        # Protection before ordinary breaker/switchgear.
        "Protection",

        "Transformer",

        "Communication",

        "Instrumentation",

        "Power Supply",

        "Temperature",

        "Safety",

        "Switchgear",

    ]

    @staticmethod
    def _normalize(text):
        """
        Normalize alarm text while preserving electrical
        notation such as 110VDC and AC/DC.
        """

        text = str(text).lower()

        if text in {
            "nan",
            "none",
            "null",
        }:
            return ""

        text = text.replace("_", " ")

        # Preserve slash notation.
        text = re.sub(
            r"\s*/\s*",
            "/",
            text
        )

        # Normalize whitespace.
        text = re.sub(
            r"\s+",
            " ",
            text
        )

        return text.strip()

    @staticmethod
    def _contains(text, keyword):

        keyword = str(keyword).lower().strip()

        if not keyword:
            return False

        return keyword in text

    @staticmethod
    def _contains_dc_notation(text):
        """
        Detect DC even when it is embedded in electrical
        voltage notation.

        Examples:

            110VDC
            48VDC
            220VDC
            110 VDC
            110 V DC
            VDC
            kVDC
            DCV
            AC/DC
            DC/AC
        """

        patterns = [

            # Standalone DC
            r"(?<![a-z0-9])dc(?![a-z0-9])",

            # 110VDC / 48VDC / 220VDC
            r"\b\d+(?:\.\d+)?\s*v\s*dc\b",

            # VDC / kVDC / mVDC
            r"\b(?:k|m)?v\s*dc\b",

            # 110 V DC
            r"\b\d+(?:\.\d+)?\s*v\s+dc\b",

            # DCV
            r"\bdcv\b",

            # AC/DC
            r"\bac\s*/\s*dc\b",

            # DC/AC
            r"\bdc\s*/\s*ac\b",

            # MCB AC/DC
            r"\bmcb\s+ac\s*/\s*dc\b",
            r"\bac\s*/\s*dc\s+mcb\b",

        ]

        return any(
            re.search(
                pattern,
                text,
                flags=re.IGNORECASE
            )
            for pattern in patterns
        )

    @classmethod
    def _is_dc_category(cls, text):

        if cls._contains_dc_notation(text):
            return True

        dc_keywords = [

            "dc supply",
            "dc failure",
            "dc fail",
            "dc system",
            "dc bus",
            "dc voltage",
            "dc battery",
            "dc charger",

            "battery",
            "battery bank",

            "charger",

            "dc earth fault",
            "dc insulation fault",

        ]

        return any(
            cls._contains(
                text,
                keyword
            )
            for keyword in dc_keywords
        )

    @classmethod
    def classify(cls, alarm):

        text = cls._normalize(alarm)

        if not text:
            return "General"

        # =========================================================
        # DC SYSTEM
        # =========================================================

        if cls._is_dc_category(text):
            return "DC System"

        # =========================================================
        # REMAINING CATEGORIES
        # =========================================================

        for category in cls.CATEGORY_ORDER:

            # DC already handled explicitly.
            if category == "DC System":
                continue

            rules = cls.CATEGORY_RULES.get(
                category,
                []
            )

            for keyword in rules:

                if cls._contains(
                    text,
                    keyword
                ):
                    return category

        return "General"