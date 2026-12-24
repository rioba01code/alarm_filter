
import re


def _compile_phrase_rules(phrases):
    """Compile fixed phrase rules before PriorityEngine is created."""

    compiled = []

    for phrase in phrases:
        normalized = str(phrase).strip().casefold()
        normalized = normalized.replace("_", " ")
        normalized = normalized.replace("–", "-").replace("—", "-")
        normalized = re.sub(r"\s*/\s*", "/", normalized)
        normalized = re.sub(r"\s*-\s*", "-", normalized)
        normalized = re.sub(r"\s+", " ", normalized).strip()

        if not normalized:
            continue

        if " " in normalized or "/" in normalized:
            pattern = re.compile(
                r"(?<!\w)" + re.escape(normalized) + r"(?!\w)"
            )
        else:
            pattern = re.compile(re.escape(normalized))

        compiled.append(pattern)

    return tuple(compiled)


class PriorityEngine:
    """
    Optimized rule-based SCADA alarm priority classifier.

    Project policy:
        - DC-system alarms are Critical by default.
        - Explicit recovery, reset, and cleared events are Information.
        - Non-DC alarms use the rules below.
        - Classification supports alarm text and optional event state.

    These classifications are advisory decision support and must not
    replace approved substation operating and protection procedures.
    """

    CRITICAL_RULES = [
        "dc supply failure", "dc supply lost", "loss of dc supply",
        "dc bus undervoltage", "dc bus voltage low", "dc bus failure",
        "dc system failure", "dc system fault",
        "battery bank disconnected", "battery bank failure",
        "battery failure", "dc earth fault", "dc insulation fault",
        "dc charger failure", "dc charger fault",
        "mcb ac dc tripped", "mcb ac/dc tripped",
        "ac dc mcb tripped", "ac/dc mcb tripped",
        "busbar fault", "busbar differential trip",
        "transformer differential trip", "breaker failure protection",
        "breaker fail trip", "protection trip", "main protection trip",
        "main protection 1 trip", "main protection 2 trip",
        "overvoltage trip", "undervoltage trip", "earth fault trip",
        "lockout operated", "arc flash", "fire alarm",
    ]

    MAJOR_RULES = [
        "battery charger failure", "charger failure", "charger fault",
        "charger alarm", "dc supply low", "dc voltage low",
        "dc battery voltage low", "battery voltage low", "battery low",
        "battery discharge", "communication failure", "communication lost",
        "loss of communication", "breaker close failure",
        "breaker open failure", "breaker fail", "relay failure",
        "transformer alarm", "buchholz alarm", "gas alarm",
    ]

    MINOR_RULES = [
        "temperature high", "temperature low", "fan failure",
        "cooling failure", "door open", "door alarm", "heater failure",
        "oil level low", "service required",
    ]

    INFORMATION_RULES = [
        "breaker opened", "breaker closed", "breaker open",
        "breaker close", "circuit breaker on", "circuit breaker off",
        "switch opened", "switch closed", "switch open",
        "communication restored", "operator action", "acknowledged",
        "healthy", "login", "logout",
    ]

    RESET_PATTERNS = [
        "master trip reset", "trip reset", "protection reset",
        "lockout reset", "fault reset", "alarm reset",
    ]

    RESTORED_PATTERNS = [
        "dc supply restored", "dc system restored",
        "dc voltage restored", "dc bus restored",
        "battery restored", "charger restored",
        "communication restored",
    ]

    RECOVERY_STATES = {
        "normal", "restored", "cleared", "clear", "reset", "healthy",
    }

    DC_KEYWORDS = [
        "dc supply", "dc system", "dc bus", "dc battery",
        "dc charger", "dc voltage", "dc failure", "dc fail",
        "dc earth fault", "dc insulation fault", "battery",
        "battery bank", "charger", "charging failure",
    ]

    # Compile rule sets once at module import.
    _CRITICAL_PATTERNS = _compile_phrase_rules(CRITICAL_RULES)
    _MAJOR_PATTERNS = _compile_phrase_rules(MAJOR_RULES)
    _MINOR_PATTERNS = _compile_phrase_rules(MINOR_RULES)
    _INFORMATION_PATTERNS = _compile_phrase_rules(INFORMATION_RULES)
    _RESET_TEXT_PATTERNS = _compile_phrase_rules(RESET_PATTERNS)
    _RESTORED_TEXT_PATTERNS = _compile_phrase_rules(RESTORED_PATTERNS)
    _DC_KEYWORD_PATTERNS = _compile_phrase_rules(DC_KEYWORDS)

    DC_NOTATION_PATTERNS = [
        re.compile(r"(?<![a-z0-9])dc(?![a-z0-9])"),
        re.compile(r"\b\d+(?:\.\d+)?\s*v\s*dc\b"),
        re.compile(r"\b(?:k|m)?v\s*dc\b"),
        re.compile(r"\b\d+(?:\.\d+)?\s*v\s+dc\b"),
        re.compile(r"\bdcv\b"),
        re.compile(r"\bac\s*/\s*dc\b"),
        re.compile(r"\bdc\s*/\s*ac\b"),
        re.compile(r"\bac\s*/\s*dc\s+mcb\b"),
        re.compile(r"\bmcb\s+ac\s*/\s*dc\b"),
    ]

    RECOVERY_TEXT_PATTERNS = [
        re.compile(r"\b(restored|recovered|returned to normal)\b"),
        re.compile(r"\b(alarm|fault|failure)\s+cleared\b"),
        re.compile(r"\bcleared\s+(alarm|fault|failure)\b"),
        re.compile(r"\breset\s+(successful|completed)\b"),
    ]

    GENERIC_TRIP_PATTERN = re.compile(
        r"\b(trip|tripped|lockout)\b"
    )

    BREAKER_TRANSITION_PATTERN = re.compile(
        r"\b(breaker|cb)\b.*\b(opened|closed)\b"
    )

    @staticmethod
    def _normalize(value):
        """Normalize text without losing common electrical notation."""

        if value is None:
            return ""

        text = str(value).strip()

        if text.casefold() in {"", "nan", "none", "null", "nat"}:
            return ""

        text = text.casefold()
        text = text.replace("_", " ")
        text = text.replace("–", "-").replace("—", "-")
        text = re.sub(r"\s*/\s*", "/", text)
        text = re.sub(r"\s*-\s*", "-", text)
        text = re.sub(r"\s+", " ", text)

        return text.strip()

    @staticmethod
    def _matches_any(text, patterns):
        return any(pattern.search(text) for pattern in patterns)

    @classmethod
    def _contains_dc_notation(cls, text):
        return cls._matches_any(text, cls.DC_NOTATION_PATTERNS)

    @classmethod
    def _is_dc_alarm(cls, text):
        if not text:
            return False

        if cls._contains_dc_notation(text):
            return True

        return cls._matches_any(text, cls._DC_KEYWORD_PATTERNS)

    @classmethod
    def _is_recovery_event(cls, text, state):
        if state in cls.RECOVERY_STATES:
            return True

        if cls._matches_any(text, cls._RESTORED_TEXT_PATTERNS):
            return True

        if cls._matches_any(text, cls._RESET_TEXT_PATTERNS):
            return True

        return cls._matches_any(text, cls.RECOVERY_TEXT_PATTERNS)

    @classmethod
    def classify(cls, alarm, event_state=None):
        """
        Compatible with:
            PriorityEngine.classify(alarm)
            PriorityEngine.classify(alarm, event_state)
        """

        text = cls._normalize(alarm)

        if not text:
            return "Warning"

        state = cls._normalize(event_state)

        if cls._is_recovery_event(text, state):
            return "Information"

        if cls._is_dc_alarm(text):
            return "Critical"

        if cls._matches_any(text, cls._CRITICAL_PATTERNS):
            return "Critical"

        if cls._matches_any(text, cls._MAJOR_PATTERNS):
            return "Major"

        if cls._matches_any(text, cls._MINOR_PATTERNS):
            return "Minor"

        if cls.GENERIC_TRIP_PATTERN.search(text):
            return "Major"

        if cls._matches_any(text, cls._INFORMATION_PATTERNS):
            return "Information"

        if cls.BREAKER_TRANSITION_PATTERN.search(text):
            return "Information"

        return "Warning"
