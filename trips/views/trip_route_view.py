"""Thin view for GET /api/route/?start=New York, NY&finish=Los Angeles, CA

It validates the input, delegates to exactly one interactor, and turns the
result (or the error) into an HTTP response. No database access and no
business logic here. The interactor is injected from urls.py.
"""

from urllib.parse import urlencode

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from trips.exceptions import InvalidLocation, NoReachableStation, RouteApiError
from trips.interactors.plan_trip_interactor import PlanTripInteractor
from trips.serializers.trip_plan_serializer import TripPlanSerializer
from trips.serializers.trip_query_serializer import TripQuerySerializer


class TripRouteView(APIView):
    plan_trip_interactor: PlanTripInteractor = None  # set by as_view(...) in urls.py

    def get(self, request):
        query = TripQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)  # missing/empty input -> 400 with field errors

        try:
            plan = self.plan_trip_interactor.execute(query.validated_data["start"], query.validated_data["finish"])
        except InvalidLocation as error:
            return Response({"error": str(error)}, status=status.HTTP_400_BAD_REQUEST)
        except NoReachableStation as error:
            return Response({"error": str(error)}, status=status.HTTP_422_UNPROCESSABLE_ENTITY)
        except RouteApiError as error:
            return Response({"error": str(error)}, status=status.HTTP_502_BAD_GATEWAY)

        body = dict(TripPlanSerializer(plan).data)
        body["map_url"] = request.build_absolute_uri("/map/?" + urlencode(query.validated_data))
        return Response(body)
