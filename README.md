# WeatherAware — Weather-Aware Truck Routing

WeatherAware is a web application that helps truck drivers compare alternative driving routes using forecast weather conditions, truck cargo weight, and traffic-aware travel times. It generates route alternatives, samples weather along each route, evaluates checkpoint-level risk, and presents a route recommendation together with an interactive map and a 48-hour forecast explorer.

> **Live application:** [WeatherAware frontend](https://weather-aware-truck-routing-app-ud66.onrender.com/)
>
> **Backend API host:** [WeatherAware Django backend](https://weather-aware-truck-routing-app-backend.onrender.com/)

## Contents

- [Features](#features)
- [Application architecture](#application-architecture)
- [Technology stack](#technology-stack)
- [Repository structure](#repository-structure)
- [How route analysis works](#how-route-analysis-works)
- [Weather risk model](#weather-risk-model)
- [Route recommendation](#route-recommendation)
- [Interactive weather explorer](#interactive-weather-explorer)
- [API reference](#api-reference)
- [Local development](#local-development)
- [Google Maps Platform configuration](#google-maps-platform-configuration)
- [Deployment on Render](#deployment-on-render)
- [Performance and concurrency](#performance-and-concurrency)
- [Current limitations](#current-limitations)
- [Security and production considerations](#security-and-production-considerations)

## Features

- **Alternative route generation:** Requests driving routes and available alternatives from Google Routes API.
- **Traffic-aware travel times:** Uses Google's traffic-aware route duration when estimating checkpoint arrival times.
- **Configurable weather sampling:** Samples weather at 10-, 25-, or 50-mile intervals along each route.
- **Checkpoint arrival estimates:** Estimates when the truck is expected to reach each weather checkpoint.
- **Weather risk classification:** Evaluates forecast wind, rain, and snow against the application's risk thresholds and cargo-weight rules.
- **Route-level risk summaries:** Reports mileage by risk category and separates complete, partial, and unavailable weather assessment coverage.
- **Route recommendation:** Ranks the available alternatives using risk mileage and traffic-aware journey duration.
- **Interactive Google Map:** Displays alternative routes and checkpoint markers coloured according to the selected forecast hour.
- **48-hour forecast explorer:** Lets users move a slider from departure (hour 0) through hour 48 without making another backend request for every slider movement.
- **Responsive React interface:** Provides trip configuration, recommendation, route summaries, and weather visualisation in a responsive dashboard.

Google may return fewer alternatives than requested; the application analyses the routes actually returned by the Routes API rather than assuming that three will always be available.

## Application architecture

The project is maintained as a monorepo: the React frontend and Django backend are in separate directories in the same Git repository and are deployed as separate Render services.

```mermaid
flowchart TD
    User[User] --> UI[React + Vite frontend]
    UI -->|POST /api/route-analysis/| API[Django API]
    API --> Routes[Google Routes API]
    API --> Prepare[Decode geometry, generate checkpoints, estimate ETAs]
    Routes --> Prepare
    Prepare --> Pool[Shared checkpoint thread pool]
    Pool --> Weather[Google Weather API]
    Weather --> Assess[Weather risk and heatmap assessment]
    Assess --> Aggregate[Route mileage aggregation]
    Aggregate --> Rank[Route recommendation]
    Rank --> Response[JSON route-analysis response]
    Response --> UI
    UI --> Map[Google Maps JavaScript API]
```

### Frontend/backend responsibilities

**Frontend (React)**

- Collects origin, destination, departure date and time, origin UTC offset, cargo weight, and checkpoint interval.
- Sends one route-analysis request to Django.
- Displays the recommendation, route summaries, assessment coverage, and risk mileage.
- Displays the interactive map and updates existing map overlays when the forecast slider changes.

**Backend (Django)**

- Validates the request and obtains driving route alternatives.
- Generates checkpoints and estimates checkpoint arrival times.
- Retrieves hourly weather forecasts for checkpoint coordinates.
- Evaluates weather risk and builds the departure-relative heatmap data.
- Aggregates checkpoint assessments into route-level mileage and ranks routes.
- Returns the complete result to the frontend as JSON.

The application does not currently persist users, trips, or route-analysis results in an application database. A database is not required for the current route-analysis workflow.

## Technology stack

| Area | Technology |
|---|---|
| Frontend | React, TypeScript, Vite |
| Styling | Tailwind CSS v4 |
| UI components | shadcn/ui (Base UI component implementation) |
| Icons | Lucide React |
| Maps | Google Maps JavaScript API, Advanced Markers, Geometry library |
| Backend | Python, Django |
| HTTP client | `requests` |
| Concurrency | `concurrent.futures.ThreadPoolExecutor` |
| Production application server | Gunicorn |
| Routing provider | Google Routes API |
| Weather provider | Google Weather API |
| Hosting | Render Static Site and Render Web Service |

## Repository structure

The following shows the main application areas. Generated shadcn UI components and supporting files are grouped for readability.

```text
weather_aware_truck_routing_app/
├── backend/
│   ├── config/
│   │   ├── settings.py
│   │   ├── urls.py
│   │   └── wsgi.py
│   ├── routing/
│   │   ├── services/
│   │   │   ├── google_routes.py
│   │   │   ├── google_weather.py
│   │   │   ├── geometry.py
│   │   │   ├── eta.py
│   │   │   ├── weather_risk.py
│   │   │   ├── assessment.py
│   │   │   └── route_analysis.py
│   │   ├── exceptions.py
│   │   ├── urls.py
│   │   └── views.py
│   ├── requirements.txt
│   └── manage.py
│
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   ├── ui/                  # shadcn components
│   │   │   ├── RouteMap/
│   │   │   │   ├── RouteMap.tsx
│   │   │   │   ├── mapHelpers.ts
│   │   │   │   └── checkpointInfoContent.ts
│   │   │   ├── AnalysisResults.tsx
│   │   │   ├── RecommendationPanel.tsx
│   │   │   ├── RouteCard.tsx
│   │   │   ├── TripDetailsForm.tsx
│   │   │   └── WeatherExplorer.tsx
│   │   ├── services/
│   │   │   └── routeAnalysis.ts
│   │   ├── lib/
│   │   │   ├── googleMaps.ts
│   │   │   └── formatters.ts
│   │   ├── App.tsx
│   │   └── index.css
│   ├── package.json
│   └── vite.config.ts
│
└── README.md
```

## How route analysis works

### 1. Route generation

The backend calls the Google Routes API `computeRoutes` endpoint using driving mode, traffic-aware routing, and alternative-route computation. It uses the provider's traffic-aware `duration` for journey-time calculations; `staticDuration` is retained as additional route information when supplied.

The provider may return fewer alternatives than requested. Routes shorter than the minimum supported sampling distance (10 miles) are excluded. If every returned route is shorter than the minimum, the API returns a `ROUTE_TOO_SHORT` validation response.

### 2. Checkpoint generation

The user selects one of three checkpoint intervals:

- 10 miles
- 25 miles
- 50 miles

The backend decodes each route's encoded polyline and generates checkpoints along the road geometry at the selected mileage interval. The origin is not added as a checkpoint. The destination is only a checkpoint when it falls exactly on a sampling interval; the remaining stretch after the final checkpoint is treated as unavailable for checkpoint-based weather assessment.

### 3. Checkpoint arrival-time estimation

Google provides a route-level traffic-aware duration. The application distributes that duration proportionally across the route's geometry distance to estimate arrival time at each checkpoint.

Conceptually:

```text
checkpoint elapsed time =
    (checkpoint distance / total route distance) * route duration

checkpoint arrival time =
    departure time + checkpoint elapsed time
```

This is a proportional, route-average estimate. It does **not** model individual road-segment speeds or calculate a separate traffic-aware ETA for every checkpoint.

### 4. Forecast retrieval

For each checkpoint, the backend requests an hourly forecast for its latitude and longitude from Google Weather API. The forecast horizon is calculated to cover:

1. The time from the current forecast window to the planned departure.
2. The full departure-relative heatmap window (48 hours by default).
3. The later checkpoint arrival time when the route takes longer than the heatmap window.
4. An additional hour to cover the hourly interval containing the final required time.

The Google hourly forecast endpoint returns paginated results. The backend follows the returned page token until it has retrieved the requested forecast horizon. The current implementation requests up to 24 forecast records per page and supports a maximum requested horizon of 240 hours.

The slider data is fetched during the initial route analysis. Moving the frontend slider does not issue another weather API request.

### 5. Checkpoint assessment and route aggregation

For each checkpoint, the backend:

- Finds the forecast interval containing the estimated arrival time (`startTime <= arrival < endTime`).
- Evaluates the relevant wind and precipitation measurements.
- Builds the hourly forecast/risk data used by the frontend heatmap.
- Records whether the assessment is complete, partial, or unavailable.

Each checkpoint represents the route stretch immediately preceding it, up to the selected sampling interval. Only complete assessments contribute to the classified risk-mile totals. Partial and unavailable mileage are tracked separately. The tail after the final checkpoint is counted as unavailable.

## Weather risk model

The backend classifies sustained wind speed and hourly precipitation quantities using the thresholds below. Measurements are evaluated using the units expected by the backend; the Google Weather request is configured for imperial units.

### Wind speed

| Risk category | Wind speed |
|---|---:|
| LOW | Below 25 mph |
| MODERATE | 25 to below 35 mph |
| HIGH | 35 to below 45 mph |
| SEVERE | 45 to below 55 mph |
| NO_TRAVEL | 55 mph or higher |

### Rainfall rate

| Risk category | Rainfall quantity |
|---|---:|
| LOW | Below 0.10 in/hr |
| MODERATE | 0.10 to below 0.25 in/hr |
| HIGH | 0.25 to below 0.50 in/hr |
| SEVERE | 0.50 to 1.00 in/hr, inclusive |
| NO_TRAVEL | Above 1.00 in/hr |

### Snowfall rate

| Risk category | Snowfall quantity |
|---|---:|
| LOW | Below 0.50 in/hr |
| MODERATE | 0.50 to below 1.00 in/hr |
| HIGH | 1.00 to below 2.00 in/hr |
| SEVERE | 2.00 to 3.00 in/hr, inclusive |
| NO_TRAVEL | Above 3.00 in/hr |

### Cargo-weight wind rules

Additional wind rules can increase the risk based on cargo weight:

| Sustained wind speed | Cargo weight | Result |
|---|---:|---|
| 55 mph or higher | Any load | NO_TRAVEL |
| 45 to below 55 mph | Above 30,000 lb | NO_TRAVEL |
| 35 to below 45 mph | Above 40,000 lb | SEVERE |

The wind rules are applied in addition to the base wind classification. The `NO_TRAVEL` threshold at 55 mph applies regardless of cargo weight.

### Precipitation types and incomplete assessments

The current risk model explicitly handles `RAIN`, `SNOW`, and `NONE` precipitation types. Other or mixed types—including values such as `LIGHT_RAIN`, `HEAVY_RAIN`, `RAIN_AND_SNOW`, `SLEET`, `FREEZING_RAIN`, and hail—are not currently assigned rain or snow thresholds. They are treated as **unmodelled**, rather than being silently classified as LOW risk.

Google Weather provides precipitation probability/type information as well as quantities. The application bases its rain/snow quantity classification on the precipitation quantity fields, not on precipitation probability alone. The liquid-water-equivalent precipitation quantity and snowfall quantity have different meanings and are not interchangeable.

Assessment statuses:

- **COMPLETE:** All required modelled weather inputs were assessed without outstanding issues.
- **PARTIAL:** Some weather information was usable, but one or more inputs were unmodelled or otherwise incomplete.
- **UNAVAILABLE:** No usable risk classification could be produced for the checkpoint, for example when no forecast interval covers its estimated arrival.

The overall checkpoint risk is based on the highest known modelled risk. An unmodelled precipitation type is reported as an issue and can make an otherwise usable assessment PARTIAL; it is not treated as proof of safe conditions.

## Route recommendation

The backend ranks route alternatives using the following priorities:

1. Routes containing known `NO_TRAVEL` mileage are ineligible for recommendation and are placed behind routes without known `NO_TRAVEL` mileage.
2. Fewest `SEVERE` miles.
3. Fewest `HIGH` miles.
4. Lowest average weighted risk score across completely classified mileage.
5. Shortest traffic-aware route duration.

The average risk score uses these weights:

| Category | Score |
|---|---:|
| LOW | 1 |
| MODERATE | 2 |
| HIGH | 3 |
| SEVERE | 4 |
| NO_TRAVEL | 5 |

Incomplete and unavailable mileage is not included in the weighted average. Therefore, a route with incomplete coverage must not be interpreted as safe merely because it has fewer classified high-risk miles.

Recommendation statuses:

- **READY:** The route assessments have complete coverage across the evaluated alternatives.
- **PROVISIONAL:** At least one route has partial or unavailable assessment coverage. The response includes warnings explaining the limitation.
- **NO_SAFE_ROUTE_BASED_ON_KNOWN_DATA:** Every available route contains known `NO_TRAVEL` mileage, so no route is recommended.

A provisional recommendation is not a guarantee of safety. Users should consider the coverage information and warnings alongside the risk ranking.

## Interactive weather explorer

The frontend provides a departure-relative slider from hour 0 through hour 48, inclusive. Each checkpoint's hourly forecast and risk assessments are included in the original route-analysis response.

When the selected hour changes:

1. React updates the selected forecast hour.
2. The map component finds the matching hourly assessment already held in memory.
3. Existing route-segment polylines and checkpoint markers are updated with the selected risk appearance.

The slider does not call Django or Google Weather API. This keeps forecast exploration responsive and avoids repeated requests while the user moves the slider.

The map distinguishes LOW, MODERATE, HIGH, SEVERE, NO_TRAVEL, PARTIAL, and UNAVAILABLE conditions. Checkpoint info windows show the checkpoint number, distance from origin, weather assessment details, and estimated arrival time.

## API reference

### Route analysis

**Endpoint**

```http
POST /api/route-analysis/
Content-Type: application/json
```

The live endpoint is:

```text
https://weather-aware-truck-routing-app-backend.onrender.com/api/route-analysis/
```

**Example request**

```json
{
  "origin": "New York, NY, USA",
  "destination": "Chicago, IL, USA",
  "departure_time": "2026-12-10T08:00:00-05:00",
  "load_weight_lbs": 45000,
  "checkpoint_interval_miles": 25,
  "slider_hours": 48
}
```

Request fields:

| Field | Type | Description |
|---|---|---|
| `origin` | string | Starting location supplied to Google Routes API. |
| `destination` | string | Destination supplied to Google Routes API. |
| `departure_time` | ISO 8601 string | Planned departure timestamp; must include a timezone offset. |
| `load_weight_lbs` | number | Cargo weight in pounds. |
| `checkpoint_interval_miles` | integer | Must be `10`, `25`, or `50`. |
| `slider_hours` | integer | Departure-relative heatmap window, from 1 to 48 hours. Defaults to 48 when omitted by the backend view. |

**Response overview**

A successful response includes:

- `request`: validated request parameters and the calculated forecast horizon.
- `route_count`: number of eligible routes analysed.
- `routes`: route geometry, duration, checkpoint assessments, hourly forecasts, route risk mileage, and assessment coverage.
- `recommendation`: recommendation status, recommended route (when available), ranked alternatives, and warnings.

Each route includes fields such as `route_id`, `route_label`, `distance_miles`, `duration_seconds`, `encoded_polyline`, checkpoint counts, `checkpoints`, and `summary`.

**Error responses**

| HTTP status | Meaning |
|---|---|
| 400 | Invalid request data, timestamp, weight, interval, or slider value. |
| 422 | All returned routes are shorter than the minimum 10-mile sampling distance (`ROUTE_TOO_SHORT`). |
| 502 | An upstream Google API request failed or returned an error. |
| 500 | An unexpected backend error occurred. |

A short-route response contains an `error` object with a code, user-facing message, minimum distance, and shortest returned route distance.

## Local development

### Prerequisites

- Python installed for the Django backend.
- Node.js and npm installed for the React frontend.
- A Google Cloud project with the required Google Maps Platform APIs enabled.
- API keys configured as described in [Google Maps Platform configuration](#google-maps-platform-configuration).

### 1. Clone the repository

```bash
git clone <YOUR_GITHUB_REPOSITORY_URL>
cd weather_aware_truck_routing_app
```

Replace the placeholder with the repository URL.

### 2. Configure and run the backend

Open a terminal in `backend/`.

**Windows PowerShell**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

**macOS / Linux**

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Create `backend/.env` with the backend environment variables:

```env
SECRET_KEY=replace-with-a-long-random-secret
DEBUG=True
GOOGLE_MAPS_SERVER_API_KEY=your-server-side-google-api-key
```

Run Django's system check and start the development server:

```bash
python manage.py check
python manage.py runserver 127.0.0.1:8000
```

The backend API will be available at:

```text
http://127.0.0.1:8000/api/route-analysis/
```

The current route-analysis workflow does not require an application database. If Django's default built-in apps are enabled, Django may still report unapplied built-in migrations in a fresh local environment; those migrations are separate from route-analysis persistence.

### 3. Configure and run the frontend

Open another terminal in `frontend/`:

```bash
npm install
```

Create `frontend/.env`:

```env
VITE_API_BASE_URL=http://127.0.0.1:8000
VITE_GOOGLE_MAPS_API_KEY=your-browser-google-maps-api-key
VITE_GOOGLE_MAP_ID=your-google-map-id
```

Start the Vite development server:

```bash
npm run dev
```

Vite will print the local frontend URL, normally:

```text
http://localhost:5173
```

### 4. Useful development commands

From `frontend/`:

```bash
# TypeScript project check
npx tsc -b --pretty

# Production frontend build
npm run build
```

From `backend/`:

```bash
# Django configuration check
python manage.py check

# Run Django tests
python manage.py test
```

## Google Maps Platform configuration

The application uses three Google Maps Platform APIs:

1. **Routes API** — calculates driving routes and alternatives, including traffic-aware duration.
2. **Weather API** — retrieves hourly forecasts for checkpoint coordinates.
3. **Maps JavaScript API** — renders the browser map, route polylines, and interactive checkpoint markers.

Enable the required APIs in the Google Cloud project associated with the keys.

### Browser key (frontend)

`VITE_GOOGLE_MAPS_API_KEY` is included in the built frontend because Vite exposes variables prefixed with `VITE_` to browser code. It is not a secret.

Restrict the browser key using website HTTP referrer restrictions and API restrictions. Allow the deployed frontend domain and the local development origins you use, and restrict the key to the Maps JavaScript API where appropriate.

### Server key (backend)

`GOOGLE_MAPS_SERVER_API_KEY` is read by Django and must remain on the server. Do not prefix it with `VITE_`, place it in frontend source code, or expose it in the browser bundle.

Restrict the server key to the Routes API and Weather API as appropriate for the Google Cloud project.

### Map ID

`VITE_GOOGLE_MAP_ID` supplies the map ID used by the frontend map component. Configure a valid map ID in Google Cloud for the deployed application. The code may use `DEMO_MAP_ID` as a development fallback, but a configured map ID should be used for the deployed map.

## Deployment on Render

The frontend and backend are deployed as two services connected to the same Git repository.

### Frontend: Render Static Site

| Setting | Value |
|---|---|
| Root directory | `frontend` |
| Build command | `npm install && npm run build` |
| Publish directory | `dist` |

Configure these environment variables in the Static Site settings:

```env
VITE_API_BASE_URL=https://weather-aware-truck-routing-app-backend.onrender.com
VITE_GOOGLE_MAPS_API_KEY=your-browser-google-maps-api-key
VITE_GOOGLE_MAP_ID=your-google-map-id
```

Because Vite embeds environment variables at build time, rebuild and redeploy the Static Site after changing these values.

### Backend: Render Web Service

| Setting | Value |
|---|---|
| Root directory | `backend` |
| Build command | `pip install -r requirements.txt` |
| Start command | `gunicorn config.wsgi:application --bind 0.0.0.0:$PORT` |

Configure the backend environment variables in the Web Service settings:

```env
SECRET_KEY=replace-with-a-strong-production-secret
DEBUG=False
GOOGLE_MAPS_SERVER_API_KEY=your-server-side-google-api-key
```

The Django deployment configuration must also allow the backend's Render hostname in `ALLOWED_HOSTS` and the deployed frontend origin in `CORS_ALLOWED_ORIGINS`.

### Live service URLs

- Frontend: https://weather-aware-truck-routing-app-ud66.onrender.com/
- Backend: https://weather-aware-truck-routing-app-backend.onrender.com/
- Route-analysis endpoint: https://weather-aware-truck-routing-app-backend.onrender.com/api/route-analysis/

## Performance and concurrency

Weather requests are network-bound. The backend uses a shared, bounded `ThreadPoolExecutor` so checkpoint weather requests from all prepared alternative routes can run concurrently instead of creating a separate sequential route-level pool.

The current route-analysis orchestration uses a shared pool configured with up to 16 workers. The `evaluate_route_weather()` helper remains available as a single-route wrapper for compatibility and testing.

The Google Weather client uses a `requests.Session` during pagination for a checkpoint so successive page requests can reuse the HTTP connection where supported.

Performance instrumentation records information such as:

- Number of routes and checkpoints evaluated.
- Configured worker count.
- Total Google Weather HTTP page requests.
- Elapsed weather-evaluation wall time.
- Cumulative HTTP time across checkpoint workers.
- Total worker time and slowest checkpoint worker time.

Cumulative HTTP time is the sum of HTTP durations across concurrent workers; it is not the same as end-to-end elapsed time. The wall-time metric is the elapsed duration for the complete shared weather evaluation.

The current detailed performance log covers the shared weather-evaluation stage. Additional timing around route retrieval, route preparation, route aggregation, and total orchestration can be added when profiling those stages is needed.

Concurrency is bounded deliberately. Increasing the worker count without measurement can increase pressure on the application instance and upstream APIs, and does not guarantee lower latency.

## Current limitations

- **No persistent application storage:** Users, trips, and analysis results are not saved between sessions.
- **No user accounts:** The current application does not provide user registration or saved trip history.
- **Provider-dependent alternatives:** Google Routes API may return fewer alternative routes than expected.
- **Approximate checkpoint ETAs:** Route-level traffic-aware duration is distributed proportionally over route distance. Actual speeds can vary substantially along a route.
- **Sampled weather:** Weather is evaluated at checkpoints, not continuously at every point along the route. The selected interval affects spatial resolution.
- **Unassessed route tail:** The route stretch after the final checkpoint is marked unavailable unless the destination itself falls exactly on a checkpoint interval.
- **Forecast horizon:** The backend is limited by the forecast horizon supported by the Google Weather API. If the required horizon exceeds the supported maximum, the request cannot produce the full requested assessment.
- **Unmodelled precipitation types:** Mixed and other unsupported precipitation types are marked unmodelled/partial rather than assigned an invented risk category.
- **Forecast uncertainty:** Weather forecasts are predictions and may change. A route recommendation is based on the forecast data returned at analysis time.
- **No per-slider API refresh:** The frontend uses the forecast data returned by the initial analysis. Moving the slider does not fetch updated forecasts.
- **Payload size:** Hourly forecasts are included for checkpoint locations so the browser can update the map without repeated requests. This can make route-analysis responses relatively large.

## Security and production considerations

- Keep the backend Google API key and Django `SECRET_KEY` in server-side environment variables. Never commit `.env` files.
- Treat all `VITE_` variables as public browser configuration, not secrets.
- Apply API-key restrictions and monitor Google Maps Platform usage and billing.
- Configure `DEBUG=False`, `ALLOWED_HOSTS`, and `CORS_ALLOWED_ORIGINS` appropriately for the deployed environment.
- The current application is a demonstration/assessment-style route-analysis service. Before exposing it to broader public or commercial use, add suitable authentication where required, rate limiting, request and cost controls, production monitoring, and an operational policy for upstream API failures.
- Do not interpret a READY or PROVISIONAL status as a guarantee that a route is safe. The output is a decision-support assessment based on available forecast data and the modelled rules described above.

---

## Acknowledgements and API documentation

- [Google Routes API](https://developers.google.com/maps/documentation/routes)
- [Google Weather API](https://developers.google.com/maps/documentation/weather)
- [Google Maps JavaScript API](https://developers.google.com/maps/documentation/javascript)
- [Django documentation](https://docs.djangoproject.com/)
- [React documentation](https://react.dev/)
- [Tailwind CSS documentation](https://tailwindcss.com/docs)
- [shadcn/ui documentation](https://ui.shadcn.com/)
- [Render documentation](https://render.com/docs)
