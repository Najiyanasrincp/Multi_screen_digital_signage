from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer


def broadcast_playlist_updated(screen_code: str, payload: dict) -> None:
    """Push PLAYLIST_UPDATED to a screen's WebSocket group."""
    channel_layer = get_channel_layer()
    if channel_layer is None:
        return
    async_to_sync(channel_layer.group_send)(
        f"screen_{screen_code}",
        {
            "type": "playlist.updated",
            "payload": {
                "event": "PLAYLIST_UPDATED",
                "screen_code": screen_code,
                **payload,
            },
        },
    )


def notify_screens_for_playlist(playlist, extra: dict | None = None) -> None:
    """Notify every screen currently assigned to this playlist."""
    from .models import ScreenDevice
    from .serializers import PlaylistSerializer

    data = PlaylistSerializer(playlist).data
    payload = {"playlist": data}
    if extra:
        payload.update(extra)

    for screen in ScreenDevice.objects.filter(active_playlist=playlist):
        broadcast_playlist_updated(screen.screen_code, payload)


def notify_screen_reload(screen) -> None:
    from .serializers import PlaylistSerializer

    playlist_data = None
    if screen.active_playlist_id:
        playlist_data = PlaylistSerializer(screen.active_playlist).data

    broadcast_playlist_updated(
        screen.screen_code,
        {
            "playlist": playlist_data,
            "reason": "ASSIGN_PLAYLIST",
        },
    )