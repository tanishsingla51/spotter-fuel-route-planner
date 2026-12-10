"""Every way a trip request can fail. The view turns each one into an HTTP status."""


class InvalidLocation(Exception):
    """The start or finish text is not a US city we know. -> 400"""


class NoReachableStation(Exception):
    """There is a stretch of road longer than one tank with no station on it. -> 422"""


class RouteApiError(Exception):
    """The routing API failed, timed out, or found no drivable route. -> 502"""
