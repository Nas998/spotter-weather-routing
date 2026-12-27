M_TO_MI = 0.000621371
KM_TO_MI = 0.621371
MI_TO_M = 1609.344
LB_TO_KG = 0.45359237

TOMTOM_BASE = "https://api.tomtom.com"
TOMTOM_ROUTING_PATH = "/routing/1/calculateRoute"
TOMTOM_GEOCODE_PATH = "/search/2/geocode"
TOMTOM_SEARCH_PATH = "/search/2/search"

PLACES_AUTOCOMPLETE_LIMIT = 5
PLACES_MIN_QUERY_LEN = 3

# TomTom's maxAlternatives caps at 5. We want the brief's 3 total routes:
# the primary + 2 alternatives.
TOMTOM_MAX_ALTERNATIVES = 2

ROUTE_LABELS = ["Route A", "Route B", "Route C"]

TOMTOM_TIMEOUT_S = 30
