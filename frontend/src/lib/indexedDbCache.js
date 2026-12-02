import { openDB } from "idb";

const DB_NAME = "signage-player-cache";
const DB_VERSION = 1;

async function db() {
  return openDB(DB_NAME, DB_VERSION, {
    upgrade(database) {
      if (!database.objectStoreNames.contains("playlists")) {
        database.createObjectStore("playlists", { keyPath: "screenCode" });
      }
      if (!database.objectStoreNames.contains("assets")) {
        database.createObjectStore("assets", { keyPath: "id" });
      }
    },
  });
}

/**
 * Cache strategy:
 * 1. Persist playlist JSON per screenCode.
 * 2. Download each IMAGE asset as a Blob and store in IndexedDB.
 * 3. On offline load, hydrate blob URLs from cached blobs.
 */
export async function cachePlaylistPayload(screenCode, payload) {
  const database = await db();
  const assets = payload.assets || [];
  const cachedAssets = [];

  for (const asset of assets) {
    let blobKey = null;
    if (asset.file_type === "IMAGE" && asset.file_url) {
      try {
        const absolute = asset.file_url.startsWith("http")
          ? asset.file_url
          : `${(import.meta.env.VITE_API_URL || "http://localhost:8000/api").replace(/\/api\/?$/, "")}${asset.file_url}`;
        const res = await fetch(absolute);
        if (res.ok) {
          const blob = await res.blob();
          await database.put("assets", {
            id: asset.id,
            mime: blob.type || "application/octet-stream",
            blob,
            updatedAt: Date.now(),
          });
          blobKey = asset.id;
        }
      } catch {
        // Keep going — partial cache is still useful offline
      }
    }
    cachedAssets.push({ ...asset, blobKey });
  }

  await database.put("playlists", {
    screenCode,
    screen: payload.screen,
    playlist: payload.playlist,
    assets: cachedAssets,
    cachedAt: Date.now(),
  });
}

export async function loadCachedPlaylist(screenCode) {
  const database = await db();
  const record = await database.get("playlists", screenCode);
  if (!record) return null;

  const assets = [];
  for (const asset of record.assets || []) {
    let localUrl = asset.file_url;
    if (asset.blobKey) {
      const cached = await database.get("assets", asset.blobKey);
      if (cached?.blob) {
        localUrl = URL.createObjectURL(cached.blob);
      }
    }
    assets.push({ ...asset, localUrl });
  }

  return {
    screen: record.screen,
    playlist: record.playlist,
    assets,
    cachedAt: record.cachedAt,
    fromCache: true,
  };
}

export async function clearScreenCache(screenCode) {
  const database = await db();
  await database.delete("playlists", screenCode);
}