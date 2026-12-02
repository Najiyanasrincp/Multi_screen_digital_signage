export default function OfflineBadge({ visible }) {
  if (!visible) return null;
  return (
    <div className="offline-badge" role="status">
      Offline Mode — Playing from Local Cache
    </div>
  );
}