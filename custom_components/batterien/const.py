"""Konstanten der Batterien-Integration."""

DOMAIN = "batterien"

CONF_EMPTY_BELOW = "empty_below"
CONF_HALF_BELOW = "half_below"
CONF_BATTERIES = "batteries"
CONF_TYPE = "type"
CONF_QUANTITY = "quantity"
CONF_HIDDEN = "hidden"

DEFAULT_EMPTY_BELOW = 10
DEFAULT_HALF_BELOW = 50

TYPE_RECHARGEABLE = "Akku"
TYPE_BUILT_IN = "Fest eingebaut"
TYPE_SOLAR = "Solar"
# Diese Typen kauft und wechselt man nicht.
NOT_REPLACEABLE = {TYPE_RECHARGEABLE, TYPE_BUILT_IN, TYPE_SOLAR}

COMMON_TYPES = [
    "AA", "AAA", "C", "D", "9V",
    "CR2032", "CR2450", "CR2477", "CR2430", "CR2025", "CR2016", "CR1632",
    "CR123A", "CR2", "LR44", "A23", "LS14250", "18650",
    TYPE_RECHARGEABLE, TYPE_BUILT_IN,
]
