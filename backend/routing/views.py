"""GET /api/places/?q=... — typeahead-friendly place search, US-only.

Proxies TomTom Search so the API key stays off the browser. On any provider
error we return an empty results list instead of surfacing a 5xx, since the
frontend treats the suggestions as best-effort and falls back to freeSolo text.
"""

from rest_framework import generics
from rest_framework.response import Response

from routing.utils.constants import PLACES_AUTOCOMPLETE_LIMIT, PLACES_MIN_QUERY_LEN
from routing.utils.services import search_places, TomTomConfigError, TomTomError


class PlacesView(generics.GenericAPIView):
    def get(self, request):
        q = (request.query_params.get("q") or "").strip()
        if len(q) < PLACES_MIN_QUERY_LEN:
            return Response({"results": []})
        try:
            results = search_places(q, limit=PLACES_AUTOCOMPLETE_LIMIT)
        except TomTomConfigError as e:
            # Config misses need to be loud so ops fixes them; still return
            # 200 with empty so the form keeps working as plain text.
            return Response({"results": [], "error": "config", "detail": str(e)})
        except TomTomError:
            return Response({"results": []})
        return Response({"results": results})
