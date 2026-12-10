# Fuel Route Planner

A Django API that takes a start and a finish city in the USA and returns:

- the driving route (as GeoJSON, plus a link to a map page),
- the cheapest places to buy fuel along that route, and
- the total money spent on fuel.

The truck has a 500-mile range and does 10 miles per gallon.

**One call to the routing API per trip, zero for a repeated trip.**
New York → Los Angeles (2,810 miles) takes 2 to 4 seconds the first time (almost all of it is the public routing
server) and about 0.06 s after that.

## Run it

Needs Python 3.12 or newer.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py load_stations      # one-time data load, about 1 second
python manage.py runserver
```

Then open or call:

```
GET http://127.0.0.1:8000/api/route/?start=New York, NY&finish=Los Angeles, CA
GET http://127.0.0.1:8000/map/?start=New York, NY&finish=Los Angeles, CA     (map in a browser)
```

`start` and `finish` are a US city and a two-letter state code.

A ready-made Postman collection is in `postman_collection.json` (Postman → Import).

## Example response (shortened)

```json
{
  "start":  {"name": "New York, NY", "latitude": 40.662712, "longitude": -73.938677},
  "finish": {"name": "Los Angeles, CA", "latitude": 34.019394, "longitude": -118.410825},
  "distance_miles": 2810.5,
  "duration_hours": 50.3,
  "fuel": {
    "total_cost": "706.77",
    "gallons_bought": "231.06",
    "number_of_stops": 11,
    "miles_per_gallon": 10.0,
    "tank_range_miles": 500.0,
    "assumption": "The truck starts with a full tank; the cost covers fuel bought on the way."
  },
  "fuel_stops": [
    {
      "stop": 1,
      "name": "SHEETZ #639",
      "address": "...",
      "city": "Youngstown",
      "state": "OH",
      "mile_on_route": 395.6,
      "miles_off_route": 3.9,
      "price_per_gallon": "3.059",
      "gallons": "36.54",
      "cost": "111.78",
      "latitude": 41.0,
      "longitude": -80.6
    }
  ],
  "route": {"type": "LineString", "coordinates": [[-73.93872, 40.6631], "..."]},
  "route_api_calls": 1,
  "map_url": "http://127.0.0.1:8000/map/?start=New+York%2C+NY&finish=Los+Angeles%2C+CA"
}
```

`route_api_calls` is `1` on the first request for a trip and `0` when the route came from the cache.

Errors are JSON with a clear message: `400` for a missing or unknown city, `422` when a stretch of the
route has no station within one tank, `502` when the routing service is unavailable.

## How it works

```
request
  └─► views/trip_route_view.py            validate input, call one interactor, shape the response
        └─► interactors/plan_trip_interactor.py      the four steps, in order
              1. services/location_service.py            city names ─► coordinates  (Place table, no external call)
              2. services/route_service.py               coordinates ─► route       (cache, else ONE external call)
                    └─► clients/route_api_client.py          the only code that calls OSRM
              3. services/stations_near_route_service.py route ─► stations near it  (database + numpy)
              4. services/fuel_stop_planner_service.py   stations ─► stops and cost
```

The code is layered, and each layer has one job:

| Layer | Folder | Job |
|---|---|---|
| View | `trips/views/` | HTTP only: validate, delegate to one interactor, return a response |
| Serializer | `trips/serializers/` | The shape of the request and of the JSON response |
| Interactor | `trips/interactors/` | One use case; calls the services in order |
| Service | `trips/services/` | The logic: locations, route + cache, geometry, the fuel algorithm |
| Repository | `trips/repositories/` | The only place that uses the ORM |
| Client | `trips/clients/` | The only place that calls an external API |
| Contract | `trips/contracts/` | Dataclasses passed between layers |
| Factory | `trips/factories/` | Builds every object once and injects dependencies |

No class creates its own dependencies; `factories/service_factory.py` builds them and `urls.py` hands the
interactor to the view. That is why `tests/test_plan_trip_interactor.py` can run the whole use case with
small hand-written fakes and no database, network or patching.

There is no strategy layer because nothing here has interchangeable implementations yet. Supporting a second
routing provider would be the place to add one, behind the same `fetch_route` method.

`management/commands/load_stations.py` is the one-time data load: it cleans the fuel file and gives every
station coordinates.

### Why it is fast

The supplied fuel file has **no coordinates**, only city and state. Looking those up on every request
would be slow and would need thousands of external calls. Instead `load_stations` does it once, offline,
using the US Census Bureau's public list of places. The same list turns the user's `start` and `finish`
into coordinates, so the only external call left is the route itself.

The route comes back as about 35,000 points. It is thinned to one point per mile, which is enough to
match stations and draw the map, and that thinned route is cached for a day.

### The fuel algorithm

The fuel needed is fixed by the distance, so the only saving is in *where* it is bought.
At every station on the route, in order, look ahead one tank (500 miles):

- if a cheaper station, or the finish, can be reached: buy just enough to get there;
- otherwise this is the cheapest fuel for the next tank: fill up.

This gives the lowest possible cost for a fixed route. On its own it can produce stops of one or two
gallons, so there is one practical limit, `MIN_PURCHASE_GALLONS` (default 10): a smaller top-up is
skipped when the tank still reaches the next station, and a smaller "just enough" purchase is rounded up.
Set it to `0` for the mathematically cheapest plan.

Measured on New York → Los Angeles: the cheapest plan is 15 stops for $705.19 (five of them under
5 gallons); with the limit it is 11 stops for $706.77.

## Assumptions

1. **The route is fixed.** It is the fastest route from the routing API. Comparing several routes by fuel
   price would need several routing calls and a longer route burns more fuel.
2. **The truck starts with a full tank.** The total is the cost of fuel bought on the way, so a trip under
   500 miles needs no stop and costs $0.00. The truck arrives with whatever is left, usually empty.
3. **A station sits at the centre of its city**, because the file gives no coordinates. Only stations within
   `MAX_DETOUR_MILES` (default 5) of the route are considered; further away, the fuel burned on the detour
   cancels the saving. The detour itself is not added to the distance or the cost.
4. **Duplicate rows:** when a station appears more than once in the file, its lowest price is used.
5. **USA only:** rows for Canadian provinces are dropped.

## The data

| | Count |
|---|---|
| Rows in the fuel file | 8,151 |
| Non-US rows dropped | 620 |
| Unique US stations | 6,626 |
| Stations loaded with coordinates | 6,298 (95%) |
| Skipped, city not in the Census list | 328 |

`data/us_places.txt` is the US Census Bureau 2025 Gazetteer "places" file (public domain).

## Known limits

- The 328 skipped stations are in small unincorporated communities that the Census place list does not include.
- City-centre coordinates can be a few miles from the real truck stop.
- `start` and `finish` must be `City, ST`; street addresses are not supported.
- The public OSRM demo server is for light use. Point `ROUTE_API_URL` at your own OSRM for real traffic.
- The default cache lives in the server's memory. Set `REDIS_URL` (and `pip install redis`) to share it
  between server processes.

## Settings

All optional, read from environment variables (see `.env.example`):

| Variable | Default | Meaning |
|---|---|---|
| `TANK_RANGE_MILES` | 500 | Distance on a full tank |
| `MILES_PER_GALLON` | 10 | Fuel economy |
| `MAX_DETOUR_MILES` | 5 | How far from the route a station may be |
| `MIN_PURCHASE_GALLONS` | 10 | Do not stop for less than this; `0` = cheapest possible plan |
| `ROUTE_CACHE_SECONDS` | 86400 | How long a route is cached |
| `ROUTE_API_URL` | `https://router.project-osrm.org` | OSRM server |
| `REDIS_URL` | not set | Use Redis for the cache instead of memory |

## Tests

```bash
python manage.py test
```

34 tests, no network needed:

- the fuel algorithm against hand-worked examples,
- the geometry on a made-up straight road,
- the interactor with fakes injected in place of the database, cache and routing client,
- the API end to end with the routing client mocked, including the cache and every error case.

## Built with

Django 6.1, Django REST Framework, numpy, requests, SQLite. Routing by [OSRM](https://project-osrm.org/),
map tiles by OpenStreetMap, map drawn with Leaflet.
