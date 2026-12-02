import { mediaUrl } from "../api/client";

export default function ThemePreview({ theme, currentAsset, itemsCount }) {
  const bg = theme?.background_color || "#0B3D4A";
  const font = theme?.font_style === "serif" ? "Fraunces, Georgia, serif" : "Sora, sans-serif";
  const ticker = theme?.ticker_message || "Add a ticker message…";
  const transition = theme?.transition_effect || "fade";

  return (
    <div className="theme-preview" style={{ background: bg, fontFamily: font }}>
      <div className="theme-preview-stage">
        {currentAsset?.file_type === "IMAGE" && currentAsset?.file_url ? (
          <img
            key={currentAsset.id}
            src={mediaUrl(currentAsset.file_url)}
            alt={currentAsset.title}
            className={`preview-slide transition-${transition}`}
          />
        ) : (
          <div className={`preview-slide placeholder transition-${transition}`}>
            <p>{currentAsset?.title || "Drop media into the timeline"}</p>
            <small>{itemsCount} slide(s) queued</small>
          </div>
        )}
      </div>
      <div className="ticker-rail">
        <div className="ticker-track">{ticker}</div>
      </div>
    </div>
  );
}