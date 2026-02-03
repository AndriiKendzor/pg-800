from django.urls import include, path

from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("servers/", views.servers, name="servers"),
    path("<slug:server_name>/agent/", include("agent.urls")),
    path("<slug:server_name>/", views.server_detail, name="server_detail"),
    path("<slug:server_name>/embeddings/status/", views.embeddings_status, name="embeddings_status"),
    path("<slug:server_name>/embeddings/start/", views.embeddings_start, name="embeddings_start"),
]

