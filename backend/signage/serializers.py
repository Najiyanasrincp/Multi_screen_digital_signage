from django.contrib.auth import authenticate
from rest_framework import serializers

from .models import MediaAsset, Playlist, ScreenDevice, User


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("id", "name", "email", "role", "created_at")
        read_only_fields = fields


class RegisterSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, min_length=6)
    role = serializers.ChoiceField(choices=User.Role.choices, default=User.Role.OPERATOR)

    def validate_email(self, value):
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("Email already registered")
        return value.lower()

    def create(self, validated_data):
        return User.objects.create_user(**validated_data)


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        email = attrs["email"].lower()
        user = authenticate(username=email, password=attrs["password"])
        if not user:
            raise serializers.ValidationError("Invalid email or password")
        attrs["user"] = user
        return attrs


class MediaAssetSerializer(serializers.ModelSerializer):
    uploaded_by_name = serializers.CharField(source="uploaded_by.name", read_only=True, default=None)

    class Meta:
        model = MediaAsset
        fields = (
            "id",
            "title",
            "file_type",
            "file_url",
            "duration_seconds",
            "uploaded_by",
            "uploaded_by_name",
            "created_at",
        )
        read_only_fields = ("id", "uploaded_by", "uploaded_by_name", "created_at", "file_url")


class PlaylistItemSerializer(serializers.Serializer):
    media_asset_id = serializers.UUIDField()
    duration_seconds = serializers.IntegerField(min_value=1, max_value=3600)


class PlaylistSerializer(serializers.ModelSerializer):
    class Meta:
        model = Playlist
        fields = ("id", "name", "theme_config", "items", "created_at", "updated_at")
        read_only_fields = ("id", "created_at", "updated_at")

    def validate_items(self, value):
        if not isinstance(value, list):
            raise serializers.ValidationError("items must be a list")
        for item in value:
            ser = PlaylistItemSerializer(data=item)
            ser.is_valid(raise_exception=True)
            if not MediaAsset.objects.filter(id=ser.validated_data["media_asset_id"]).exists():
                raise serializers.ValidationError(
                    f"Media asset {ser.validated_data['media_asset_id']} not found"
                )
        return value

    def validate_theme_config(self, value):
        if value is None:
            return {}
        if not isinstance(value, dict):
            raise serializers.ValidationError("theme_config must be an object")
        return value


class ScreenDeviceSerializer(serializers.ModelSerializer):
    active_playlist_name = serializers.CharField(
        source="active_playlist.name", read_only=True, default=None
    )
    operator_name = serializers.CharField(source="operator.name", read_only=True, default=None)

    class Meta:
        model = ScreenDevice
        fields = (
            "id",
            "screen_code",
            "name",
            "location",
            "orientation",
            "operator",
            "operator_name",
            "active_playlist",
            "active_playlist_name",
            "is_online",
            "last_ping_at",
            "created_at",
        )
        read_only_fields = ("id", "is_online", "last_ping_at", "created_at")


class AssignPlaylistSerializer(serializers.Serializer):
    playlist_id = serializers.UUIDField(allow_null=True)