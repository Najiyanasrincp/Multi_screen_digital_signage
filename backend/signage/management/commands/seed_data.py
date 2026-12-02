from django.core.management.base import BaseCommand
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage

from signage.models import MediaAsset, Playlist, ScreenDevice, User


class Command(BaseCommand):
    help = "Seed demo users, media, playlists, and screens"

    def handle(self, *args, **options):
        admin, _ = User.objects.get_or_create(
            email="admin@signage.local",
            defaults={"name": "Content Admin", "role": User.Role.ADMIN},
        )
        if not admin.has_usable_password():
            admin.set_password("admin123")
            admin.save()
        else:
            admin.set_password("admin123")
            admin.role = User.Role.ADMIN
            admin.save()

        operator, _ = User.objects.get_or_create(
            email="operator@signage.local",
            defaults={"name": "Screen Operator", "role": User.Role.OPERATOR},
        )
        operator.set_password("operator123")
        operator.role = User.Role.OPERATOR
        operator.save()

        # Simple SVG placeholders as media assets
        assets = []
        colors = [
            ("#0B3D4A", "Lobby Welcome"),
            ("#C45C26", "Promo Flash"),
            ("#1F6F5B", "Wayfinding"),
        ]
        for color, title in colors:
            svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="720">
  <rect width="100%" height="100%" fill="{color}"/>
  <text x="50%" y="50%" fill="#F4EFE6" font-size="64" font-family="Georgia, serif"
        text-anchor="middle" dominant-baseline="middle">{title}</text>
</svg>"""
            path = default_storage.save(
                f"seed/{title.lower().replace(' ', '_')}.svg",
                ContentFile(svg.encode("utf-8")),
            )
            asset = MediaAsset.objects.create(
                uploaded_by=admin,
                title=title,
                file_type=MediaAsset.FileType.IMAGE,
                file_url=default_storage.url(path),
                duration_seconds=8,
            )
            assets.append(asset)

        ticker = MediaAsset.objects.create(
            uploaded_by=admin,
            title="Campus Ticker",
            file_type=MediaAsset.FileType.TICKER_TEXT,
            file_url="",
            duration_seconds=5,
        )
        assets.append(ticker)

        playlist, _ = Playlist.objects.get_or_create(
            name="Lobby Loop",
            defaults={
                "theme_config": {
                    "background_color": "#0B3D4A",
                    "font_style": "serif",
                    "transition_effect": "fade",
                    "ticker_message": "Welcome — Multi-Screen Digital Signage demo",
                },
                "items": [
                    {"media_asset_id": str(a.id), "duration_seconds": a.duration_seconds}
                    for a in assets[:3]
                ],
            },
        )

        ScreenDevice.objects.get_or_create(
            screen_code="LOBBY-01",
            defaults={
                "name": "Main Lobby Display",
                "location": "Building A Lobby",
                "orientation": ScreenDevice.Orientation.LANDSCAPE,
                "operator": operator,
                "active_playlist": playlist,
            },
        )
        ScreenDevice.objects.get_or_create(
            screen_code="CAFE-02",
            defaults={
                "name": "Cafe Portrait Kiosk",
                "location": "Building B Cafe",
                "orientation": ScreenDevice.Orientation.PORTRAIT,
                "operator": operator,
                "active_playlist": playlist,
            },
        )

        self.stdout.write(self.style.SUCCESS("Seed complete."))
        self.stdout.write("  ADMIN: admin@signage.local / admin123")
        self.stdout.write("  OPERATOR: operator@signage.local / operator123")
        self.stdout.write("  Screens: LOBBY-01, CAFE-02")