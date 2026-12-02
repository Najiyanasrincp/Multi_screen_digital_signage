import { useEffect, useState } from "react";
import { api } from "../api/client";
import PlaylistBuilder from "../components/PlaylistBuilder";
import { useToast } from "../context/ToastContext";

const EMPTY = {
  name: "New Campaign Playlist",
  theme_config: {
    background_color: "#0B3D4A",
    font_style: "sans",
    transition_effect: "fade",
    ticker_message: "Welcome to SignageOS",
  },
  items: [],
};

export default function PlaylistBuilderPage() {
  const { push } = useToast();
  const [media, setMedia] = useState([]);
  const [playlists, setPlaylists] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [playlist, setPlaylist] = useState(EMPTY);
  const [saving, setSaving] = useState(false);

  async function refresh() {
    const [m, p] = await Promise.all([api("/media"), api("/playlists")]);
    setMedia(m);
    setPlaylists(p);
    if (!selectedId && p[0]) {
      setSelectedId(p[0].id);
      setPlaylist(p[0]);
    }
  }

  useEffect(() => {
    refresh().catch((err) => push(err.message, "error"));
  }, []);

  function selectPlaylist(id) {
    const found = playlists.find((p) => p.id === id);
    if (found) {
      setSelectedId(id);
      setPlaylist(found);
    }
  }

  async function save() {
    setSaving(true);
    try {
      if (!playlist.name?.trim()) {
        push("Playlist name is required", "error");
        return;
      }
      let saved;
      if (selectedId) {
        saved = await api(`/playlists/${selectedId}`, {
          method: "PUT",
          body: {
            name: playlist.name,
            theme_config: playlist.theme_config,
            items: playlist.items,
          },
        });
        push("Playlist updated — WebSocket push sent to assigned screens", "success");
      } else {
        saved = await api("/playlists", {
          method: "POST",
          body: {
            name: playlist.name,
            theme_config: playlist.theme_config,
            items: playlist.items,
          },
        });
        setSelectedId(saved.id);
        push("Playlist created", "success");
      }
      setPlaylist(saved);
      const p = await api("/playlists");
      setPlaylists(p);
    } catch (err) {
      push(`${err.code}: ${err.message}`, "error");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="page">
      <section className="page-intro">
        <div>
          <h1>Interactive Playlist & Theme Builder</h1>
          <p>Compose timelines, tune themes, and push live updates to screens.</p>
        </div>
        <div className="intro-actions">
          <select value={selectedId || ""} onChange={(e) => selectPlaylist(e.target.value)}>
            <option value="" disabled>
              Select playlist
            </option>
            {playlists.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>
          <button
            className="btn secondary"
            onClick={() => {
              setSelectedId(null);
              setPlaylist({ ...EMPTY });
            }}
          >
            New Playlist
          </button>
        </div>
      </section>

      <PlaylistBuilder
        media={media}
        playlist={playlist}
        onChangePlaylist={setPlaylist}
        onSave={save}
        onRefreshMedia={async () => {
          const m = await api("/media");
          setMedia(m);
        }}
        saving={saving}
      />
    </div>
  );
}