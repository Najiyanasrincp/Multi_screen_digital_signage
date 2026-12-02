import json

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer

from .models import ScreenDevice


class ScreenPlayerConsumer(AsyncJsonWebsocketConsumer):
    """WebSocket endpoint for live screen players: /ws/screens/<screen_code>/"""

    async def connect(self):
        self.screen_code = self.scope["url_route"]["kwargs"]["screen_code"]
        self.group_name = f"screen_{self.screen_code}"

        exists = await self._screen_exists(self.screen_code)
        if not exists:
            await self.close(code=4404)
            return

        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()
        await self._set_online(True)
        await self.send_json(
            {
                "event": "CONNECTED",
                "screen_code": self.screen_code,
                "message": "WebSocket connected",
            }
        )

    async def disconnect(self, close_code):
        if hasattr(self, "group_name"):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)
            await self._set_online(False)

    async def receive_json(self, content, **kwargs):
        event = content.get("event")
        if event == "PING":
            await self._set_online(True)
            await self.send_json({"event": "PONG"})

    async def playlist_updated(self, event):
        await self.send_json(event["payload"])

    @database_sync_to_async
    def _screen_exists(self, screen_code: str) -> bool:
        return ScreenDevice.objects.filter(screen_code=screen_code).exists()

    @database_sync_to_async
    def _set_online(self, online: bool) -> None:
        from django.utils import timezone

        ScreenDevice.objects.filter(screen_code=self.screen_code).update(
            is_online=online,
            last_ping_at=timezone.now() if online else None,
        )