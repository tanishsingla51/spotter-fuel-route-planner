"""GET /map/?start=...&finish=...

Serves one HTML page. Its JavaScript calls GET /api/route/ with the same
start and finish, then draws the route and the fuel stops on a map.
"""

from django.views.generic import TemplateView


class TripMapView(TemplateView):
    template_name = "trips/map.html"
