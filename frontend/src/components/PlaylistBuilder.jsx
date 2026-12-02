import { useMemo, useState } from "react";
import { mediaUrl } from "../api/client";
import ThemePreview from "./ThemePreview";
import ZipUploadModal from "./ZipUploadModal";

const TRANSITIONS = ["fade", "slide", "zoom"];
const FONTS = [
  { value: "sans", label: "Sora Sans" },
  { value: "serif", label: "Fraunces Serif" },
];

export default function PlaylistBuilder({
  media,
  playlist,
  onChangePlaylist,
  onSave,
  onRefreshMedia,
  saving,
}) {
  const [zipOpen, setZipOpen] = useState(false);
  const [selectedPreviewId, setSelectedPreviewId] = useState(null);

  const theme = playlist.theme_config || {};
  const items = playlist.items || [];

  const assetMap = useMemo(() => {
    const map = {};
    for (const m of media) map[m.id] = m;
    return map;
  }, [media]);

  const previewAsset =
    assetMap[selectedPreviewId] ||
    (items[0] ? assetMap[items[0].media_asset_id] : null);

  function addToPlaylist(asset) {
    if (items.some((i) => i.media_asset_id === asset.id)) return;
    onChangePlaylist({
      ...playlist,
      items: [
        ...items,
        { media_asset_id: asset.id, duration_seconds: asset.duration_seconds || 8 },
      ],
    });
    setSelectedPreviewId(asset.id);
  }

  function moveItem(index, dir) {
    const next = [...items];
    const target = index + dir;
    if (target < 0 || target >= next.length) return;
    [next[index], next[target]] = [next[target], next[index]];
    onChangePlaylist({ ...playlist, items: next });
  }

  function updateDuration(index, value) {
    const next = items.map((item, i) =>
      i === index ? { ...item, duration_seconds: Math.max(1, Number(value) || 1) } : item
    );
    onChangePlaylist({ ...playlist, items: next });
  }

  function removeItem(index) {
    onChangePlaylist({
      ...playlist,
      items: items.filter((_, i) => i !== index),
    });
  }

  function updateTheme(patch) {
    onChangePlaylist({
      ...playlist,
      theme_config: { ...theme, ...patch },
    });
  }

  return (
    <div className="builder">
      <div className="builder-left pane">
        <div className="pane-head">
          <div>
            <h2>Media Library</h2>
            <p>Add assets into the playlist timeline</p>
          </div>
          <button className="btn secondary" onClick={() => setZipOpen(true)}>
            Upload ZIP Bundle
          </button>
        </div>

        <div className="field-row">
          <label>
            Playlist name
            <input
              value={playlist.name || ""}
              onChange={(e) => onChangePlaylist({ ...playlist, name: e.target.value })}
              placeholder="Lobby Loop"
            />
          </label>
        </div>

        <div className="media-grid">
          {media.map((asset) => (
            <button
              key={asset.id}
              type="button"
              className="media-card"
              onClick={() => addToPlaylist(asset)}
            >
              {asset.file_type === "IMAGE" ? (
                <img src={mediaUrl(asset.file_url)} alt={asset.title} />
              ) : (
                <div className="media-fallback">{asset.file_type}</div>
              )}
              <span>{asset.title}</span>
            </button>
          ))}
          {media.length === 0 && <p className="empty">No media yet — upload a ZIP or create an asset.</p>}
        </div>

        <div className="timeline">
          <h3>Playlist Timeline</h3>
          {items.length === 0 && <p className="empty">Timeline is empty.</p>}
          {items.map((item, index) => {
            const asset = assetMap[item.media_asset_id];
            return (
              <div
                key={`${item.media_asset_id}-${index}`}
                className="timeline-row"
                onClick={() => setSelectedPreviewId(item.media_asset_id)}
              >
                <strong>{index + 1}. {asset?.title || "Unknown asset"}</strong>
                <label>
                  Duration (s)
                  <input
                    type="number"
                    min="1"
                    value={item.duration_seconds}
                    onClick={(e) => e.stopPropagation()}
                    onChange={(e) => updateDuration(index, e.target.value)}
                  />
                </label>
                <div className="row-actions">
                  <button type="button" className="btn ghost" onClick={(e) => { e.stopPropagation(); moveItem(index, -1); }}>↑</button>
                  <button type="button" className="btn ghost" onClick={(e) => { e.stopPropagation(); moveItem(index, 1); }}>↓</button>
                  <button type="button" className="btn danger" onClick={(e) => { e.stopPropagation(); removeItem(index); }}>Remove</button>
                </div>
              </div>
            );
          })}
        </div>

        <div className="builder-actions">
          <button className="btn primary" disabled={saving} onClick={onSave}>
            {saving ? "Saving…" : "Save Playlist & Push Live"}
          </button>
        </div>
      </div>

      <div className="builder-right pane">
        <div className="pane-head">
          <div>
            <h2>Theme Customizer</h2>
            <p>Live miniature player preview</p>
          </div>
        </div>

        <div className="theme-controls">
          <label>
            Background
            <input
              type="color"
              value={theme.background_color || "#0B3D4A"}
              onChange={(e) => updateTheme({ background_color: e.target.value })}
            />
          </label>
          <label>
            Font style
            <select
              value={theme.font_style || "sans"}
              onChange={(e) => updateTheme({ font_style: e.target.value })}
            >
              {FONTS.map((f) => (
                <option key={f.value} value={f.value}>{f.label}</option>
              ))}
            </select>
          </label>
          <label>
            Transition
            <select
              value={theme.transition_effect || "fade"}
              onChange={(e) => updateTheme({ transition_effect: e.target.value })}
            >
              {TRANSITIONS.map((t) => (
                <option key={t} value={t}>{t}</option>
              ))}
            </select>
          </label>
          <label className="full">
            Ticker message
            <input
              value={theme.ticker_message || ""}
              onChange={(e) => updateTheme({ ticker_message: e.target.value })}
              placeholder="Scrolling announcement…"
            />
          </label>
        </div>

        <ThemePreview theme={theme} currentAsset={previewAsset} itemsCount={items.length} />
      </div>

      <ZipUploadModal
        open={zipOpen}
        onClose={() => setZipOpen(false)}
        onUploaded={onRefreshMedia}
      />
    </div>
  );
}