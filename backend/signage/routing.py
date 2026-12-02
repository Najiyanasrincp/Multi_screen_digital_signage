from django.urls import re_path

from .consumers import ScreenPlayerConsumer

websocket_urlpatterns = [
    re_path(r"ws/screens/(?P<screen_code>[^/]+)/$", ScreenPlayerConsumer.as_asgi()),
]