import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";

export default function DashboardPage() {
  const { isAdmin } = useAuth();
  const { push } = useToast();
  const [stats, setStats] = useState(null);
  const [screens, setScreens] = useState([]);
  const [playlists, setPlaylists] = useState([]);
  const [filter, setFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [assigning, setAssigning] = useState(null);

  async function load() {
    try {
      const [s, sc, pl] = await Promise.all([
        api("/dashboard/stats"),
        api("/screens"),
        api("/playlists"),
      ]);
      setStats(s);
      setScreens(sc);
      setPlaylists(pl);
    } catch (err) {
      push(err.message, "error");
    }
  }

  useEffect(() => {
    load();
    const id = setInterval(load, 15000);
    return () => clearInterval(id);
  }, []);

  const filtered = useMemo(() => {
    return screens.filter((screen) => {
      const q = filter.trim().toLowerCase();
      const matchesText =
        !q ||
        screen.name.toLowerCase().includes(q) ||
        screen.screen_code.toLowerCase().includes(q) ||
        (screen.location || "").toLowerCase().includes(q);
      const matchesStatus =
        statusFilter === "ALL" ||
        (statusFilter === "ONLINE" && screen.is_online) ||
        (statusFilter === "OFFLINE" && !screen.is_online);
      return matchesText && matchesStatus;
    });
  }, [screens, filter, statusFilter]);

  async function assignPlaylist(screenId, playlistId) {
    try {
      await api(`/screens/${screenId}/assign-playlist`, {
        method: "PATCH",
        body: { playlist_id: playlistId || null },
      });
      push("Playlist assigned — live reload pushed", "success");
      setAssigning(null);
      load();
    } catch (err) {
      push(`${err.code}: ${err.message}`, "error");
    }
  }

  return (
    <div className="page">
      <section className="page-intro">
        <div>
          <h1>Fleet & Campaign Dashboard</h1>
          <p>Monitor screens, assign playlists, and launch the live player.</p>
        </div>
        {isAdmin && (
          <Link className="btn primary" to="/playlists">
            Open Playlist Builder
          </Link>
        )}
      </section>

      <section className="kpi-row">
        <Kpi label="Total Screens" value={stats?.total_screens ?? "—"} />
        <Kpi label="Online Screens" value={stats?.online_screens ?? "—"} accent />
        <Kpi label="Active Playlists" value={stats?.active_playlists ?? "—"} />
        <Kpi label="Total Media Assets" value={stats?.total_media_assets ?? "—"} />
      </section>

      <section className="panel">
        <div className="panel-head">
          <h2>Screens</h2>
          <div className="filters">
            <input
              placeholder="Filter by name, code, location"
              value={filter}
              onChange={(e) => setFilter(e.target.value)}
            />
            <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
              <option value="ALL">All statuses</option>
              <option value="ONLINE">Online</option>
              <option value="OFFLINE">Offline</option>
            </select>
          </div>
        </div>

        <div className="screens-table-wrap">
          <table className="screens-table">
            <thead>
              <tr>
                <th>Screen</th>
                <th>Status</th>
                <th>Orientation</th>
                <th>Playlist</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((screen) => (
                <tr key={screen.id}>
                  <td>
                    <strong>{screen.name}</strong>
                    <div className="muted">{screen.screen_code} · {screen.location || "—"}</div>
                  </td>
                  <td>
                    <span className={`badge ${screen.is_online ? "online" : "offline"}`}>
                      {screen.is_online ? "Online" : "Offline"}
                    </span>
                  </td>
                  <td>
                    <span className="tag">{screen.orientation}</span>
                  </td>
                  <td>{screen.active_playlist_name || "Unassigned"}</td>
                  <td className="actions">
                    {isAdmin && (
                      <button className="btn ghost" onClick={() => setAssigning(screen)}>
                        Assign Playlist
                      </button>
                    )}
                    <Link className="btn secondary" to={`/player/${screen.screen_code}`} target="_blank">
                      Launch Player
                    </Link>
                  </td>
                </tr>
              ))}
              {filtered.length === 0 && (
                <tr>
                  <td colSpan="5" className="empty">No screens match your filters.</td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>

      {assigning && (
        <div className="modal-backdrop" onClick={() => setAssigning(null)}>
          <div className="modal" onClick={(e) => e.stopPropagation()}>
            <h2>Assign playlist to {assigning.name}</h2>
            <div className="assign-list">
              {playlists.map((pl) => (
                <button
                  key={pl.id}
                  className="btn secondary wide"
                  onClick={() => assignPlaylist(assigning.id, pl.id)}
                >
                  {pl.name} ({pl.items?.length || 0} items)
                </button>
              ))}
            </div>
            <button className="btn ghost" onClick={() => setAssigning(null)}>Cancel</button>
          </div>
        </div>
      )}
    </div>
  );
}

function Kpi({ label, value, accent }) {
  return (
    <div className={`kpi ${accent ? "accent" : ""}`}>
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  );
}