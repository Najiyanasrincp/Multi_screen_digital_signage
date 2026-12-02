import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useParams } from "react-router-dom";
import { api, mediaUrl, wsUrl } from "../api/client";
import { cachePlaylistPayload, loadCachedPlaylist } from "../lib/indexedDbCache";
import OfflineBadge from "./OfflineBadge";

export default function ScreenPlayer() {
  const { screenCode } = useParams();
  const [payload, setPayload] = useState(null);
  const [offline, setOffline] = useState(false);
  const [index, setIndex] = useState(0);
  const [error, setError] = useState("");
  const timerRef = useRef(null);
  const wsRef = useRef(null);

  const hydrateFromNetwork = useCallback(async () => {
    const data = await api(`/screens/by-code/${screenCode}`);
    setPayload(data);
    setOffline(false);
    setError("");
    try {
      await cachePlaylistPayload(screenCode, data);
    } catch {
      // cache best-effort
    }
    if (data.screen?.id) {
      try {
        await api(`/screens/${data.screen.id}/ping`, { method: "POST" });
      } catch {
        // ignore ping failures
      }
    }
    return data;
  }, [screenCode]);

  const hydrateFromCache = useCallback(async () => {
    const cached = await loadCachedPlaylist(screenCode);
    if (cached) {
      setPayload(cached);
      setOffline(true);
      setError("");
      return cached;
    }
    setError("SCREEN_NOT_FOUND / no offline cache available");
    return null;
  }, [screenCode]);

  const load = useCallback(async () => {
    try {
      await hydrateFromNetwork();
    } catch {
      await hydrateFromCache();
    }
  }, [hydrateFromNetwork, hydrateFromCache]);

  useEffect(() => {
    load();
  }, [load]);

  // WebSocket live sync
  useEffect(() => {
    let closed = false;
    let heartbeat;

    function connect() {
      const socket = new WebSocket(wsUrl(screenCode));
      wsRef.current = socket;

      socket.onopen = () => {
        setOffline(false);
        heartbeat = setInterval(() => {
          if (socket.readyState === WebSocket.OPEN) {
            socket.send(JSON.stringify({ event: "PING" }));
          }
        }, 20000);
      };

      socket.onmessage = async (event) => {
        try {
          const msg = JSON.parse(event.data);
          if (msg.event === "PLAYLIST_UPDATED") {
            await hydrateFromNetwork().catch(() => hydrateFromCache());
            setIndex(0);
          }
        } catch {
          // ignore malformed
        }
      };

      socket.onclose = () => {
        clearInterval(heartbeat);
        if (!closed) {
          setOffline(true);
          setTimeout(connect, 3000);
        }
      };

      socket.onerror = () => {
        socket.close();
      };
    }

    connect();
    return () => {
      closed = true;
      clearInterval(heartbeat);
      wsRef.current?.close();
    };
  }, [screenCode, hydrateFromNetwork, hydrateFromCache]);

  const queue = useMemo(() => {
    if (!payload?.playlist?.items?.length) return [];
    const assetMap = Object.fromEntries((payload.assets || []).map((a) => [a.id, a]));
    return payload.playlist.items
      .map((item) => {
        const asset = assetMap[item.media_asset_id];
        if (!asset) return null;
        return {
          ...asset,
          duration_seconds: item.duration_seconds || asset.duration_seconds || 8,
        };
      })
      .filter(Boolean);
  }, [payload]);

  useEffect(() => {
    clearTimeout(timerRef.current);
    if (!queue.length) return undefined;
    const current = queue[index % queue.length];
    timerRef.current = setTimeout(() => {
      setIndex((i) => (i + 1) % queue.length);
    }, (current.duration_seconds || 8) * 1000);
    return () => clearTimeout(timerRef.current);
  }, [queue, index]);

  const theme = payload?.playlist?.theme_config || {};
  const slide = queue.length ? queue[index % queue.length] : null;
  const bg = theme.background_color || "#0B3D4A";
  const font = theme.font_style === "serif" ? "Fraunces, Georgia, serif" : "Sora, sans-serif";
  const transition = theme.transition_effect || "fade";
  const ticker = theme.ticker_message || "";

  if (error) {
    return (
      <div className="player player-error">
        <h1>Player unavailable</h1>
        <p>{error}</p>
      </div>
    );
  }

  if (!payload) {
    return <div className="player player-loading">Connecting screen {screenCode}…</div>;
  }

  return (
    <div className="player" style={{ background: bg, fontFamily: font }}>
      <OfflineBadge visible={offline} />
      <div className="player-meta">
        <span>{payload.screen?.name || screenCode}</span>
        <span>{payload.screen?.orientation}</span>
      </div>

      <div className="player-stage">
        {!slide && (
          <div className="player-empty">
            <h1>PLAYLIST_EMPTY</h1>
            <p>Assign a playlist with media to this screen.</p>
          </div>
        )}
        {slide?.file_type === "IMAGE" && (
          <img
            key={`${slide.id}-${index}`}
            className={`player-slide transition-${transition}`}
            src={slide.localUrl || mediaUrl(slide.file_url)}
            alt={slide.title}
          />
        )}
        {slide?.file_type === "BANNER_JSON" && (
          <div key={`${slide.id}-${index}`} className={`player-slide banner transition-${transition}`}>
            <h1>{slide.title}</h1>
            <p>Banner content</p>
          </div>
        )}
        {slide?.file_type === "TICKER_TEXT" && (
          <div key={`${slide.id}-${index}`} className={`player-slide banner transition-${transition}`}>
            <h1>{slide.title}</h1>
          </div>
        )}
      </div>

      {ticker && (
        <div className="ticker-rail player-ticker">
          <div className="ticker-track">{ticker}</div>
        </div>
      )}
    </div>
  );
}