from django.urls import path

from .views import route_analysis_view


urlpatterns = [
    path(
        "api/route-analysis/",
        route_analysis_view,
        name="route-analysis",
    ),
]