from django.urls import path

from .views import (
    DashboardStatsView,
    LoginView,
    MediaBundleUploadView,
    MediaListCreateView,
    MeView,
    PlaylistDetailView,
    PlaylistListCreateView,
    RegisterView,
    ScreenAssignPlaylistView,
    ScreenByCodeView,
    ScreenListCreateView,
    ScreenPingView,
)

urlpatterns = [
    path("auth/register", RegisterView.as_view(), name="auth-register"),
    path("auth/login", LoginView.as_view(), name="auth-login"),
    path("auth/me", MeView.as_view(), name="auth-me"),
    path("dashboard/stats", DashboardStatsView.as_view(), name="dashboard-stats"),
    path("media", MediaListCreateView.as_view(), name="media-list"),
    path("media/upload-bundle", MediaBundleUploadView.as_view(), name="media-bundle"),
    path("playlists", PlaylistListCreateView.as_view(), name="playlist-list"),
    path("playlists/<uuid:pk>", PlaylistDetailView.as_view(), name="playlist-detail"),
    path("screens", ScreenListCreateView.as_view(), name="screen-list"),
    path("screens/<uuid:pk>/assign-playlist", ScreenAssignPlaylistView.as_view(), name="screen-assign"),
    path("screens/<uuid:pk>/ping", ScreenPingView.as_view(), name="screen-ping"),
    path("screens/by-code/<str:screen_code>", ScreenByCodeView.as_view(), name="screen-by-code"),
]