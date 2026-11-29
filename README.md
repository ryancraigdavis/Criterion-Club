# Criterion Club

The movie club: what we're watching next, who's coming, what to watch after that.

Members sign in with their Emby account, RSVP and suggest films. Two admins schedule screenings,
read the guest list and run polls. The site talks to Emby for sign-in and to look films up, and
keeps everything else in its own SQLite database.

`HISTORY.md` records where the project came from, the decisions behind it and what is still to do.

## Layout

```
backend/   FastAPI + SQLite: sessions, screenings, RSVPs, suggestions, polls, cached poster art
frontend/  React: the club page (/), an invite (/i/{code}) and the admin dashboard (/admin)
```

## Running locally

Secrets come from Doppler (`criterion-club` / `dev`); every command goes through `doppler run --`.

```
just api     # backend on :8100
just web     # frontend on :5273, proxies /api to :8100
just test    # pytest + vitest
just lint    # ruff + biome
```

Without `just`:

```
cd backend && doppler run -- uv run uvicorn --factory criterion.main:create_app --reload --port 8100
cd frontend && npm run dev
```

`API_PROXY_TARGET` points the Vite dev proxy at a backend on another port.

## How it works

**Sign-in** is optional. Anyone can RSVP or suggest a film with just a name; signing in prefills it,
ties the entry to an account, and is what unlocks the dashboard. The password goes straight to Emby
— the site keeps only a signed 30-day cookie holding the account id and name. Admins are the Emby
usernames listed in `CLUB_ADMINS`; that is checked on every request, never trusted from the cookie.
Sign-in stays switched off until `SESSION_SECRET` is set, and changing that secret signs everyone
out. Eight wrong passwords in ten minutes earns a rest.

**Films** come from Emby live: the picker searches the library as you type, showing each film's
poster, and saving a screening snapshots its title, year, synopsis, runtime and trailer link. Put a
title in double quotes (`"M"`) to match exactly that title, which is the only way to find very short
ones. Nothing here reads the video store's catalog. A
film that isn't in the library can be typed in by hand with a link to its poster.

**Poster art** is downloaded once and kept in `club-art/`, named by a hash of its source, so a
screening keeps its poster even if the film later leaves Emby. Screenings, suggestions and poll
options all share the same cached image.

**Screenings** show on the club page from the moment they're published until four hours after they
start. RSVPs are private: no names and no counts on the public side, the full list on the dashboard.

**The poster mosaic** behind the top of the club page is every poster in the Emby collection named
by `MOSAIC_COLLECTION`, blurred and drifting slowly upwards (it holds still for anyone who has asked
their device to reduce motion). A background job builds it 30 seconds after the API starts and checks
again daily; it only downloads posters when the collection has actually changed, and the page itself
never waits on Emby. **What we've watched** lists the screenings that have finished.

**Sharing and calendars.** A link to the site pasted into a chat previews the next screening — its
title, date and poster — or the club card when nothing is scheduled. nginx fills those tags in from
`/api/club/og` on every page load (server-side includes), so they are right without JavaScript; if
the API is down the page still loads without them. Posters get a JPEG copy for this, since chat
apps are unevenly happy with WebP. The next screening has an "Add to calendar" menu: an `.ics` file
for Apple Calendar and Outlook, or a Google Calendar link. A screening that came from the library can
be refreshed from the dashboard to pick up a corrected title or a new poster; the hosts' message and
description are left alone.

**Invites.** Each screening can have one invite link, `/i/{code}`, made from the Invite button on
its row in the dashboard. The panel writes a message for the group text that ends with the link,
because phones only unfurl a link at the end of a text. The link's preview is that screening's own
("You're invited: Magnolia · Fri, Sep 20 · 7:30 PM", the date in the title because iMessage shows
the title and picture but not the description), not whatever is next on the schedule. The page shows
the film, the trailer, add-to-calendar and the RSVP form. A finished or cancelled screening still
answers its link, saying so; a draft's link works once it is published. Replacing the link kills the
old one. A preview a phone has already fetched does not update.

An invite takes its colours from the film's poster: a dark page tinted with the poster's main
colour, with its brightest colour for the labels and buttons (a black-and-white poster gets the
club's ochre). Every pairing is held to a contrast minimum, so no poster can make the page hard to
read. A screening without a poster keeps the site's usual light look. The picture in the link
preview is a 1200×630 card drawn the same way, with the poster, the title, the date and the place;
the dashboard shows it with a **Save image** button, for attaching to the text when a phone does
not unfurl the link. A new date, place or poster makes a new card.

Each invite has a **comment wall**. Anyone with the link can read it and post with a name, the
same way they RSVP; it says so under the box ("Visible to everyone with this link"), because the
note on an RSVP is private and the two sit on the same page. The wall takes comments until a week
after the screening and holds 200. Admins see every comment under the Invite button on the
dashboard and can remove any of them. Comments belong to the screening, so replacing the link keeps
them.

RSVPs stay private on an invite too: a guest sees only their own answer. Signed out, the browser is
remembered by a signed `club_guest` cookie set when they answer, so coming back to the link shows
what they said and lets them change it; it holds nothing but which answer is theirs, and it cannot
sign anyone in.

**Polls** are optional. One runs at a time; results appear once it's closed and stay for two weeks.
Signed-out votes are tied to a random id kept in the browser, which is an honour system.

**When Emby is down** the club keeps working: the page, the schedule, RSVPs and votes all come from
SQLite. Only sign-in and the film picker need Emby, and a screening that's already saved keeps its
poster and details.

## Production stack

`docker compose` runs the API (with Doppler) and an nginx container that serves the built frontend
and proxies `/api/` to it. Point the reverse proxy at port 8766.

Compose reads `DOPPLER_TOKEN` and `WEB_PORT` from a gitignored `.env` next to the compose file. The
token must be a **service token** for one config, never your personal CLI login:

```
doppler configs tokens create local-docker --project criterion-club --config dev --plain
echo "DOPPLER_TOKEN=dp.st.dev.…" > .env
just up        # docker compose up --build -d → http://localhost:8766
just down
```

The API runs as uid/gid 568 (TrueNAS's `apps` user) and keeps a Doppler fallback file in `/data`,
so it still starts if Doppler is unreachable after a reboot. Both containers have healthchecks; the
web container waits for the API to be healthy. The database and cached art live in the
`criterion-club-data` volume.

nginx tells the API which page was asked for (`X-Original-URI`), which is how the preview tags know
they are for an invite. The preview route answers with nothing, within a few seconds, when the API
fails or is away, so a page never waits long on it and never shows an error in its place.

nginx trusts `X-Forwarded-For` only from private addresses and passes the API a single client
address, which is what the sign-in, post and search throttles key on. The API must run as a single
worker: the throttles live in memory and there is one shared SQLite connection.

## Deploying to the NAS

The club runs on TrueNAS SCALE (24.10+) as a custom app, behind the Caddy that already serves Emby.
Images are built here and pulled from GHCR; the NAS never needs the source.

**Once**

1. Doppler: `criterion-club` → `prd` holds the production values (`SECURE_COOKIES=true`,
   `FRONTEND_ORIGIN=https://criterion.therewillbecinema.com`, `EMBY_PUBLIC_URL`, its own
   `SESSION_SECRET`, `CLUB_ADMINS`). Make a service token for it:
   `doppler configs tokens create truenas --project criterion-club --config prd --plain`.
2. `docker login ghcr.io` (a GitHub token with `write:packages`), commit, then `just release`.
   On first push, set both packages (`criterion-club-api`, `criterion-club-web`) to **Public** under
   GitHub → Packages → Package settings, so the NAS can pull without credentials.
3. TrueNAS: create the dataset `main_storage/criterion-club` (Generic preset, beside the other app datasets) and set its owner to user and
   group `apps` (568). Apps → Discover → ⋮ → **Install via YAML**, name it `criterion-club`, paste
   `deploy/truenas-app.yaml` with the service token in place of `dp.st.prd.REPLACE_ME`.
4. Check `http://192.168.10.108:8766/api/health` says `"emby_ok": true`. The poster mosaic appears
   about 30 seconds after start.
5. Add `deploy/Caddyfile.snippet` to the Caddyfile and reload Caddy.
6. DNS: at Cloudflare, replace the `criterion` record with a **DNS-only** CNAME to
   `emby.therewillbecinema.com` (so it follows the home IP); in OPNsense Unbound, add a host override
   `criterion.therewillbecinema.com` → 192.168.10.108, as Emby has.
7. Snapshot the dataset daily (Data Protection → Periodic Snapshot Tasks); SQLite in WAL mode is
   safe to snapshot.

**Every release:** commit, `just release`, then Stop and Start the app in TrueNAS (it pulls
`:latest`). **Roll back** by editing the app's YAML to a released commit tag, e.g.
`criterion-club-api:c935485`.

Sign-in only works over https (`SECURE_COOKIES=true`), so use the domain, not
`http://192.168.10.108:8766`, once it is live.

## API

| Method | Path | Auth | Notes |
|---|---|---|---|
| GET | `/api/health` | — | `{status, emby_ok}`; asks Emby live every time |
| GET | `/api/site` | — | Emby address for the outbound links, and the poster mosaic (`{url, width, height}` or `null`) |
| POST | `/api/club/login` | — | `{username, password}` → sets the cookie |
| POST | `/api/club/logout` | — | clears the cookie |
| GET | `/api/club/me` | — | `{name, admin}` |
| GET | `/api/club/films?q=` | — | live Emby search, 8 results, two-character minimum; `"title"` in quotes matches exactly (one character is enough) |
| GET | `/api/club/films/{id}/thumb?tag=&sig=` | — | a search result's poster, fetched once and cached; only the signed URLs from search are served |
| GET | `/api/club/next` | — | the next published screening, or `null` |
| GET | `/api/club/schedule` | — | the screenings after that one |
| GET | `/api/club/screenings/{id}/calendar.ics` | — | a published screening as a calendar event |
| GET | `/api/club/og` | — | link-preview `<meta>` tags for the next screening, or for the invite when the page is `/i/{code}` (nginx includes them in the page) |
| GET | `/api/club/invites/{code}` | — | the screening behind an invite link, its `state` (`open`, `past` or `cancelled`), its `theme` (colours from the poster, or `null`), its `comments` and whether it is still `commenting`; 404 for a draft or an unknown code |
| POST | `/api/club/invites/{code}/comments` | — | `{name, body}`: post to the wall; answers with the wall. 403 once it has closed, 409 when it is full |
| GET | `/api/club/past?limit=` | — | published screenings that have finished, newest first (24 by default, 60 at most) |
| GET | `/api/club/settings` | — | `{show_schedule}` |
| GET | `/api/club/poll` | — | the open poll, or a recently closed one with results |
| POST | `/api/club/votes` | — | one vote per person per poll |
| GET/POST | `/api/club/rsvp` | — | answer or change an answer; GET returns your own, by account or by the guest cookie |
| POST | `/api/club/suggestions` | — | suggest a film |
| GET | `/api/club/admin/overview` | admin | who you are |
| GET/POST | `/api/club/admin/events[/{id}][/delete]` | admin | schedule, edit, cancel |
| GET | `/api/club/admin/events/{id}/rsvps` | admin | the guest list with notes |
| POST | `/api/club/admin/events/{id}/invite[/reset]` | admin | the screening's invite link `{code, url, card_url}`, made on first ask; `/reset` replaces it |
| POST | `/api/club/admin/events/{id}/refresh` | admin | re-read a library film from Emby: title, year, runtime, poster (`changed` lists what moved) |
| POST | `/api/club/admin/rsvps/{id}/delete` | admin | remove an RSVP |
| GET | `/api/club/admin/events/{id}/comments` | admin | the invite's comments, with who was signed in |
| POST | `/api/club/admin/comments/{id}/delete` | admin | remove a comment |
| GET/POST | `/api/club/admin/suggestions[/{id}][/delete]` | admin | the inbox and its statuses |
| GET/POST | `/api/club/admin/polls[/{id}][/delete]` | admin | build, open and close polls |
| POST | `/api/club/admin/settings` | admin | `{show_schedule}`: the "Coming up" switch |
| GET | `/api/club-art/{version}.webp` | — | cached poster (`-t` for the thumb); invite cards are `invite-{hash}.jpg` |

## Configuration

| Variable | Default | Notes |
|---|---|---|
| `EMBY_SERVER_URL` | required | where the club signs people in and looks films up |
| `EMBY_SERVER_API` | required | admin key for search and poster art |
| `SESSION_SECRET` | empty | empty means sign-in is switched off |
| `CLUB_ADMINS` | empty | comma-separated Emby usernames |
| `SECURE_COOKIES` | `false` | `true` in production |
| `EMBY_PUBLIC_URL` | `EMBY_SERVER_URL` | what the "Emby" links point at |
| `DATA_DIR` | `./data` | holds `club.db` and `club-art/` |
| `FRONTEND_ORIGIN` | `http://localhost:5273` | CORS and the same-site check |
| `CLUB_TIMEZONE` | `America/Los_Angeles` | how link previews write the date; a typo fails startup |
| `MOSAIC_COLLECTION` | `The Criterion Collection` | the Emby collection behind the club page's poster mosaic; empty turns it off |
| `LOG_LEVEL` / `LOG_JSON` | `INFO` / `false` | level is case-insensitive; a typo fails startup |

## Screenshot tool

`npm run shoot` drives a headless browser and writes to `frontend/shots/`.

```
npm run shoot -- --shot=home
npm run shoot -- --cookie=club_session=<token> --goto=/admin --shot=dashboard
npm run shoot -- --mobile --shot=phone
```

Steps run in order: `--goto`, `--click-text`, `--click-selector`, `--click=x,y`, `--fill=sel::value`,
`--type`, `--press`, `--cookie=name=value`, `--await-text`, `--await-path`, `--wait=ms`, `--shot=name`.
`--await-text` reads `innerText`, which applies `text-transform`, so wait for what is drawn on
screen ("THE GODFATHER"), not the underlying text.
