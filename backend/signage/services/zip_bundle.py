import json
import os
import uuid
import zipfile
from pathlib import Path

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db import transaction

from signage.exceptions import APIError
from signage.models import MediaAsset


ALLOWED_MANIFEST_TYPES = {"IMAGE", "BANNER_JSON", "TICKER_TEXT"}


def _safe_member_path(member_name: str, dest_root: Path) -> Path:
    """Prevent zip-slip by resolving path under dest_root."""
    target = (dest_root / member_name).resolve()
    if not str(target).startswith(str(dest_root.resolve())):
        raise APIError("INVALID_ZIP_BUNDLE", "Zip path traversal detected")
    return target


def process_zip_bundle(uploaded_file, uploaded_by) -> list[MediaAsset]:
    """
    Extract a media bundle ZIP, validate manifest.json, save assets,
    and create MediaAsset rows in one atomic transaction.
    """
    if not uploaded_file.name.lower().endswith(".zip"):
        raise APIError("INVALID_ZIP_BUNDLE", "Only .zip archives are accepted")

    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if uploaded_file.size > max_bytes:
        raise APIError("INVALID_ZIP_BUNDLE", f"ZIP exceeds {settings.MAX_UPLOAD_SIZE_MB}MB limit")

    bundle_id = uuid.uuid4().hex
    extract_rel = Path("bundles") / bundle_id
    extract_abs = Path(settings.MEDIA_ROOT) / extract_rel
    extract_abs.mkdir(parents=True, exist_ok=True)

    created_assets: list[MediaAsset] = []
    stored_paths: list[str] = []

    try:
        with zipfile.ZipFile(uploaded_file) as zf:
            # Reject absolute paths / traversal early
            for info in zf.infolist():
                if info.is_dir():
                    continue
                name = info.filename.replace("\\", "/")
                if name.startswith("/") or ".." in Path(name).parts:
                    raise APIError("INVALID_ZIP_BUNDLE", f"Unsafe path in archive: {info.filename}")

            names = {n.replace("\\", "/") for n in zf.namelist()}
            manifest_name = next((n for n in names if n.endswith("manifest.json")), None)
            if not manifest_name:
                raise APIError("INVALID_ZIP_BUNDLE", "manifest.json is required in the ZIP")

            try:
                manifest = json.loads(zf.read(manifest_name).decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise APIError("INVALID_ZIP_BUNDLE", f"Invalid manifest.json: {exc}") from exc

            assets_spec = manifest.get("assets")
            if not isinstance(assets_spec, list) or not assets_spec:
                raise APIError("INVALID_ZIP_BUNDLE", "manifest.assets must be a non-empty list")

            with transaction.atomic():
                for entry in assets_spec:
                    title = entry.get("title") or entry.get("file")
                    file_type = (entry.get("file_type") or "IMAGE").upper()
                    rel_file = entry.get("file")
                    duration = int(entry.get("duration_seconds") or 10)

                    if file_type not in ALLOWED_MANIFEST_TYPES:
                        raise APIError(
                            "UNSUPPORTED_MEDIA_TYPE",
                            f"Unsupported file_type: {file_type}",
                        )

                    if file_type == "TICKER_TEXT":
                        text = entry.get("text") or entry.get("content") or ""
                        if not text:
                            raise APIError("INVALID_ZIP_BUNDLE", f"Ticker entry '{title}' missing text")
                        # Persist ticker as a small JSON file for uniform file_url handling
                        content = json.dumps({"text": text}).encode("utf-8")
                        storage_name = f"{extract_rel.as_posix()}/{uuid.uuid4().hex}_ticker.json"
                        saved = default_storage.save(storage_name, ContentFile(content))
                        stored_paths.append(saved)
                        asset = MediaAsset.objects.create(
                            uploaded_by=uploaded_by,
                            title=title or "Ticker",
                            file_type=MediaAsset.FileType.TICKER_TEXT,
                            file_url=default_storage.url(saved),
                            duration_seconds=duration,
                        )
                        created_assets.append(asset)
                        continue

                    if not rel_file:
                        raise APIError("INVALID_ZIP_BUNDLE", f"Asset '{title}' missing file path")

                    # Find member (manifest paths may be relative to zip root)
                    member = None
                    for n in names:
                        if n == rel_file or n.endswith("/" + rel_file) or n.endswith(rel_file):
                            member = n
                            break
                    if member is None:
                        raise APIError("INVALID_ZIP_BUNDLE", f"File not found in ZIP: {rel_file}")

                    ext = Path(member).suffix.lower()
                    if file_type == "IMAGE" and ext not in settings.ALLOWED_IMAGE_EXTENSIONS:
                        raise APIError(
                            "UNSUPPORTED_MEDIA_TYPE",
                            f"Unsupported image extension: {ext}",
                        )
                    if file_type == "BANNER_JSON" and ext != ".json":
                        raise APIError(
                            "UNSUPPORTED_MEDIA_TYPE",
                            "BANNER_JSON assets must be .json files",
                        )

                    data = zf.read(member)
                    safe_name = f"{uuid.uuid4().hex}_{Path(member).name}"
                    storage_name = f"{extract_rel.as_posix()}/{safe_name}"
                    saved = default_storage.save(storage_name, ContentFile(data))
                    stored_paths.append(saved)

                    asset = MediaAsset.objects.create(
                        uploaded_by=uploaded_by,
                        title=title or Path(member).stem,
                        file_type=file_type,
                        file_url=default_storage.url(saved),
                        duration_seconds=duration,
                    )
                    created_assets.append(asset)

        return created_assets

    except APIError:
        for p in stored_paths:
            try:
                default_storage.delete(p)
            except Exception:
                pass
        raise
    except zipfile.BadZipFile as exc:
        raise APIError("INVALID_ZIP_BUNDLE", "Corrupted or invalid ZIP file") from exc
    except Exception as exc:
        for p in stored_paths:
            try:
                default_storage.delete(p)
            except Exception:
                pass
        raise APIError("INVALID_ZIP_BUNDLE", f"Failed to process ZIP: {exc}") from exc
    finally:
        if extract_abs.exists() and not any(extract_abs.iterdir()):
            try:
                os.rmdir(extract_abs)
            except OSError:
                pass