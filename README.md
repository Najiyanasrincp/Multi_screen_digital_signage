# SignageOS: Multi-Screen Digital Signage Platform

Admins build playlists and themes and upload media (single files or ZIP bundles). Screens run a Live Player page that plays the playlist, updates instantly through WebSockets, and keeps playing from the browser cache (IndexedDB) if the network goes down.

**Roles:** ADMIN creates and assigns content. OPERATOR can only view their screens and launch the player.

**Stack:** React (Vite) | Django + Django REST Framework + Channels | PostgreSQL | Redis | Docker Compose | Pytest

---

## 1. Setup

### Option A: Docker

```bash
cp .env.example .env        # Windows Command Prompt: copy .env.example .env
docker compose up --build
```

- App: http://localhost:5173
- API: http://localhost:8000/api
- WebSocket: `ws://localhost:8000/ws/screens/<screen_code>/`

The backend runs migrations and loads demo data automatically.

### Option B: Without Docker (SQLite, no Redis needed)

**Backend** (Python 3.12):

```bash
cd backend
python -m venv .venv
.\.venv\Scripts\activate          # Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

Create `backend/.env`:

```
SECRET_KEY=dev-secret-key
DEBUG=True
USE_SQLITE=True
CHANNEL_LAYER=inmemory
ALLOWED_HOSTS=localhost,127.0.0.1,backend
CORS_ALLOWED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
MAX_UPLOAD_SIZE_MB=50
```

```bash
python manage.py migrate
python manage.py seed_data
daphne -b 0.0.0.0 -p 8000 config.asgi:application
```

Use `daphne` (not `runserver`) so WebSockets work.

**Frontend** (new terminal):

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173

### Demo logins

| Role | Email | Password |
|---|---|---|
| ADMIN | admin@signage.local | admin123 |
| OPERATOR | operator@signage.local | operator123 |

Demo screens: `LOBBY-01` and `CAFE-02`. A playlist called "Lobby Loop" is already assigned to both.
Sample ZIP for testing: `demo_bundle.zip` (project root).

---

## 2. How to test

### Automated tests

```bash
cd backend
python -m pytest -v
```

Expected: `4 passed` (operator blocked from admin actions, valid vs invalid ZIP with rollback, playlist assignment, screen heartbeat).

### Manual test (about 10 minutes)

1. **Roles.** Log in as OPERATOR. There is no "Playlist Builder" menu, and screens only have "Launch Player". Opening `/playlists` redirects to the dashboard. Then log in as ADMIN and the builder and "Assign Playlist" appear.
2. **Dashboard.** As ADMIN, the Fleet page shows 4 KPI cards and a screens table (status badge, orientation, playlist, filters).
3. **ZIP upload.** Playlist Builder, then "Upload ZIP Bundle", then choose `demo_bundle.zip`. Expected: success message and 3 new items in the Media Library. Upload a text file renamed `bad.zip`. Expected: error `INVALID_ZIP_BUNDLE` and nothing added.
4. **Builder.** Click media cards to add them to the timeline. Change durations and reorder with the arrows. Change background colour, font, transition and ticker text. The preview on the right updates instantly. Click "Save Playlist & Push Live".
5. **Assign.** On Fleet, click "Assign Playlist" on `LOBBY-01` and choose your playlist.
6. **Player.** Open http://localhost:5173/player/LOBBY-01. Slides loop using each item's duration, with the theme and a scrolling ticker.
7. **Live sync.** Keep the player open in one tab. In another tab, edit the playlist (for example the ticker text or colour) and save. The player updates within a second or two, with no refresh.
8. **Offline mode.** With the player open, press F12, then Network, set "Offline", and refresh. The slideshow keeps playing and shows the badge "Offline Mode — Playing from Local Cache". (F12, Application, IndexedDB, `signage-player-cache` shows the saved data.)
9. **Online status.** With the player open, `LOBBY-01` shows Online on the Fleet page. Close the player and it goes back to Offline.
10. **Error page.** Open `/player/WRONG-CODE`. A "Player unavailable" message shows.

---

## 3. Frontend architecture

**Components:** `PlaylistBuilder` (media library, timeline, theme controls), `ThemePreview` (live preview), `ScreenPlayer` (the player at `/player/:screenCode`), `OfflineBadge`, `ZipUploadModal`.

### IndexedDB caching strategy

1. After every successful load of `/api/screens/by-code/<code>`, the player saves the playlist JSON and downloads each image as a blob.
2. Database `signage-player-cache` has two stores: `playlists` (key: screen code) and `assets` (key: asset id, value: image blob).
3. If the API cannot be reached, the player loads from IndexedDB, plays from local `blob:` URLs, and shows the "Offline Mode — Playing from Local Cache" badge.
4. When the connection returns, the next successful load refreshes the cache.

### WebSocket sync

1. The player connects to `ws://<host>/ws/screens/<screen_code>/`. Each screen has its own group on the server (`screen_<code>`).
2. When an ADMIN saves a playlist (`PUT /api/playlists/{id}`) or assigns one (`PATCH /api/screens/{id}/assign-playlist`), the backend sends a `PLAYLIST_UPDATED` event to the affected screens.
3. The player receives it, reloads the playlist, refreshes the cache, and restarts from the first slide, without a page refresh.
4. The player sends a `PING` every 20 seconds to stay marked online. If the socket closes, it shows offline mode and retries every 3 seconds.

---

## 4. API endpoints

All routes start with `/api`.

| Method | Endpoint | Access | Purpose |
|---|---|---|---|
| POST | `/auth/register` | Anyone | Create a user |
| POST | `/auth/login` | Anyone | Get JWT tokens |
| GET | `/auth/me` | Logged in | Current user |
| GET | `/dashboard/stats` | Logged in | KPI numbers |
| GET | `/media` | Logged in | List media |
| POST | `/media` | ADMIN | Upload one asset or create a text banner/ticker |
| POST | `/media/upload-bundle` | ADMIN | Upload a ZIP bundle |
| GET | `/playlists` | Logged in | List playlists |
| POST | `/playlists` | ADMIN | Create a playlist |
| PUT | `/playlists/{id}` | ADMIN | Update items, durations, theme (pushes a live update) |
| GET | `/screens` | Logged in | ADMIN sees all, OPERATOR sees assigned screens |
| POST | `/screens` | ADMIN | Register a screen |
| PATCH | `/screens/{id}/assign-playlist` | ADMIN | Assign a playlist (pushes a live update) |
| POST | `/screens/{id}/ping` | Public | Heartbeat |
| GET | `/screens/by-code/{code}` | Public | Playlist and assets for the player |

**Error format:** `{ "error": { "code": "...", "message": "..." } }`
**Error codes:** `INVALID_ZIP_BUNDLE`, `UNSUPPORTED_MEDIA_TYPE`, `SCREEN_NOT_FOUND`, `UNAUTHORIZED_ROLE`, `PLAYLIST_EMPTY`

### ZIP bundle format

A `.zip` with the image files plus a `manifest.json`. Only items listed in the manifest are imported. Allowed image types: jpg, jpeg, png, gif, webp, bmp. Unsafe paths, a missing manifest, bad file types, or any invalid entry cancels the whole upload (all or nothing).

```json
{
  "assets": [
    { "title": "Hero Banner", "file": "hero.png", "file_type": "IMAGE", "duration_seconds": 8 },
    { "title": "Lobby Ticker", "file_type": "TICKER_TEXT", "text": "Scrolling message", "duration_seconds": 5 }
  ]
}
```
