import json

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.utils import timezone
from rest_framework import generics, status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from .exceptions import APIError
from .models import MediaAsset, Playlist, ScreenDevice, User
from .permissions import IsAdminOrReadOnly, IsAdminRole
from .realtime import notify_screen_reload, notify_screens_for_playlist
from .serializers import (
    AssignPlaylistSerializer,
    LoginSerializer,
    MediaAssetSerializer,
    PlaylistSerializer,
    RegisterSerializer,
    ScreenDeviceSerializer,
    UserSerializer,
)
from .services.zip_bundle import process_zip_bundle


def tokens_for_user(user):
    refresh = RefreshToken.for_user(user)
    return {"refresh": str(refresh), "access": str(refresh.access_token)}


class RegisterView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(
            {"user": UserSerializer(user).data, "tokens": tokens_for_user(user)},
            status=status.HTTP_201_CREATED,
        )


class LoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]
        return Response({"user": UserSerializer(user).data, "tokens": tokens_for_user(user)})


class MeView(APIView):
    def get(self, request):
        return Response(UserSerializer(request.user).data)


class DashboardStatsView(APIView):
    def get(self, request):
        return Response(
            {
                "total_screens": ScreenDevice.objects.count(),
                "online_screens": ScreenDevice.objects.filter(is_online=True).count(),
                "active_playlists": Playlist.objects.count(),
                "total_media_assets": MediaAsset.objects.count(),
            }
        )


class MediaListCreateView(generics.ListCreateAPIView):
    queryset = MediaAsset.objects.all()
    serializer_class = MediaAssetSerializer
    permission_classes = [IsAuthenticated, IsAdminOrReadOnly]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def create(self, request, *args, **kwargs):
        if request.user.role != User.Role.ADMIN:
            raise APIError("UNAUTHORIZED_ROLE", "ADMIN role required", status.HTTP_403_FORBIDDEN)

        title = request.data.get("title") or "Untitled"
        file_type = (request.data.get("file_type") or "IMAGE").upper()
        duration = int(request.data.get("duration_seconds") or 10)
        upload = request.FILES.get("file")
        text_content = request.data.get("text") or request.data.get("content")

        if file_type not in MediaAsset.FileType.values:
            raise APIError("UNSUPPORTED_MEDIA_TYPE", f"Unsupported type: {file_type}")

        stamp = timezone.now().strftime("%Y%m%d%H%M%S")

        if file_type == MediaAsset.FileType.TICKER_TEXT:
            if not text_content:
                raise APIError("VALIDATION_ERROR", "text is required for TICKER_TEXT")
            saved = default_storage.save(
                f"tickers/{stamp}_{title}.json",
                ContentFile(json.dumps({"text": text_content}).encode("utf-8")),
            )
            file_url = default_storage.url(saved)
        elif file_type == MediaAsset.FileType.BANNER_JSON:
            if upload:
                saved = default_storage.save(f"banners/{stamp}_{upload.name}", upload)
            elif text_content:
                if isinstance(text_content, str):
                    try:
                        json.loads(text_content)
                        raw = text_content.encode("utf-8")
                    except json.JSONDecodeError:
                        raw = json.dumps({"headline": text_content}).encode("utf-8")
                else:
                    raw = json.dumps(text_content).encode("utf-8")
                saved = default_storage.save(
                    f"banners/{stamp}_{title}.json",
                    ContentFile(raw),
                )
            else:
                raise APIError("VALIDATION_ERROR", "file or text content is required")
            file_url = default_storage.url(saved)
        elif upload:
            ext = "." + upload.name.rsplit(".", 1)[-1].lower() if "." in upload.name else ""
            if file_type == MediaAsset.FileType.IMAGE and ext not in settings.ALLOWED_IMAGE_EXTENSIONS:
                raise APIError("UNSUPPORTED_MEDIA_TYPE", f"Unsupported image extension: {ext}")
            saved = default_storage.save(f"uploads/{stamp}_{upload.name}", upload)
            file_url = default_storage.url(saved)
        else:
            raise APIError("VALIDATION_ERROR", "file or text content is required")

        asset = MediaAsset.objects.create(
            uploaded_by=request.user,
            title=title,
            file_type=file_type,
            file_url=file_url,
            duration_seconds=duration,
        )
        return Response(MediaAssetSerializer(asset).data, status=status.HTTP_201_CREATED)


class MediaBundleUploadView(APIView):
    permission_classes = [IsAuthenticated, IsAdminRole]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        uploaded = request.FILES.get("file") or request.FILES.get("bundle")
        if not uploaded:
            raise APIError("INVALID_ZIP_BUNDLE", "ZIP file is required (field: file)")
        assets = process_zip_bundle(uploaded, request.user)
        return Response(
            {
                "created": len(assets),
                "assets": MediaAssetSerializer(assets, many=True).data,
            },
            status=status.HTTP_201_CREATED,
        )


class PlaylistListCreateView(generics.ListCreateAPIView):
    queryset = Playlist.objects.all()
    serializer_class = PlaylistSerializer
    permission_classes = [IsAuthenticated, IsAdminOrReadOnly]

    def perform_create(self, serializer):
        if self.request.user.role != User.Role.ADMIN:
            raise APIError("UNAUTHORIZED_ROLE", "ADMIN role required", status.HTTP_403_FORBIDDEN)
        serializer.save()


class PlaylistDetailView(generics.RetrieveUpdateAPIView):
    queryset = Playlist.objects.all()
    serializer_class = PlaylistSerializer
    permission_classes = [IsAuthenticated, IsAdminOrReadOnly]

    def perform_update(self, serializer):
        if self.request.user.role != User.Role.ADMIN:
            raise APIError("UNAUTHORIZED_ROLE", "ADMIN role required", status.HTTP_403_FORBIDDEN)
        playlist = serializer.save()
        notify_screens_for_playlist(playlist)


class ScreenListCreateView(generics.ListCreateAPIView):
    serializer_class = ScreenDeviceSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        qs = ScreenDevice.objects.select_related("active_playlist", "operator")
        user = self.request.user
        if user.role == User.Role.OPERATOR:
            return qs.filter(operator=user)
        return qs

    def create(self, request, *args, **kwargs):
        if request.user.role != User.Role.ADMIN:
            raise APIError("UNAUTHORIZED_ROLE", "ADMIN role required", status.HTTP_403_FORBIDDEN)
        return super().create(request, *args, **kwargs)


class ScreenAssignPlaylistView(APIView):
    permission_classes = [IsAuthenticated, IsAdminRole]

    def patch(self, request, pk):
        try:
            screen = ScreenDevice.objects.get(pk=pk)
        except ScreenDevice.DoesNotExist as exc:
            raise APIError("SCREEN_NOT_FOUND", "Screen not found", status.HTTP_404_NOT_FOUND) from exc

        serializer = AssignPlaylistSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        playlist_id = serializer.validated_data["playlist_id"]

        if playlist_id is None:
            screen.active_playlist = None
        else:
            try:
                playlist = Playlist.objects.get(pk=playlist_id)
            except Playlist.DoesNotExist as exc:
                raise APIError("PLAYLIST_EMPTY", "Playlist not found", status.HTTP_404_NOT_FOUND) from exc
            if not playlist.items:
                raise APIError("PLAYLIST_EMPTY", "Cannot assign an empty playlist")
            screen.active_playlist = playlist

        screen.save(update_fields=["active_playlist"])
        notify_screen_reload(screen)
        return Response(ScreenDeviceSerializer(screen).data)


class ScreenPingView(APIView):
    permission_classes = [AllowAny]

    def post(self, request, pk):
        try:
            screen = ScreenDevice.objects.get(pk=pk)
        except ScreenDevice.DoesNotExist as exc:
            raise APIError("SCREEN_NOT_FOUND", "Screen not found", status.HTTP_404_NOT_FOUND) from exc

        screen.is_online = True
        screen.last_ping_at = timezone.now()
        screen.save(update_fields=["is_online", "last_ping_at"])
        return Response(
            {
                "id": str(screen.id),
                "is_online": screen.is_online,
                "last_ping_at": screen.last_ping_at,
            }
        )


class ScreenByCodeView(APIView):
    """Public endpoint used by the live player to load screen + playlist."""

    permission_classes = [AllowAny]

    def get(self, request, screen_code):
        try:
            screen = ScreenDevice.objects.select_related("active_playlist").get(
                screen_code=screen_code
            )
        except ScreenDevice.DoesNotExist as exc:
            raise APIError("SCREEN_NOT_FOUND", "Screen not found", status.HTTP_404_NOT_FOUND) from exc

        playlist = screen.active_playlist
        playlist_data = None
        assets = []
        if playlist:
            playlist_data = PlaylistSerializer(playlist).data
            asset_ids = [item.get("media_asset_id") for item in (playlist.items or [])]
            media_map = {
                str(a.id): MediaAssetSerializer(a).data
                for a in MediaAsset.objects.filter(id__in=asset_ids)
            }
            assets = [media_map[str(aid)] for aid in asset_ids if str(aid) in media_map]

        return Response(
            {
                "screen": ScreenDeviceSerializer(screen).data,
                "playlist": playlist_data,
                "assets": assets,
            }
        )