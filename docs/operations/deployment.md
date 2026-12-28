# Deployment · running Acervo on a shared host

Acervo is one Python service, an installable PWA served by it, a native macOS host around the same web
build, and three companion containers: the Anki sync server, the spoken-usage corpus and the loop
generator. `./deploy.sh`, run from the laptop, builds a release archive, streams it to the server and
runs `deploy/acervo/install.sh` there. The design behind the service is
[`../architecture/server.md`](../architecture/server.md).

The service serves both the website and the Acervo API from one listener. Acervo always coexists
with other applications on a shared host; it never assumes ownership of the host's default HTTP/HTTPS
endpoints or unrelated proxy configuration. The default backend port is `27702`, deliberately separate from the
Anki sync listener on `27701`. Override it when either port is already assigned:

```bash
./deploy.sh --local --app-port 27802
./deploy.sh --target user@server.example.com --app-port 27802
```

The installer rejects using the same port for the Acervo server and Anki. Before choosing an
override, check the server's existing container port assignments. The app listener binds to
`127.0.0.1` by default so it can sit behind an HTTPS reverse proxy; use `--app-bind-address` only
when the network design requires a different interface.

## Browser and PWA

Point an HTTPS reverse proxy at the configured Acervo app port, then open the public address, for
example `https://acervo.example.com`. `/` is the interface and PWA, `/api/acervo/v1/health` reports the
deployed application and schema version, and every route is listed in
[`../architecture/server.md`](../architecture/server.md), "The wire contract".

There is no administration interface and no generic CRUD surface over the vocabulary: the graph
routes are the only way in or out.

HTTPS is required for service workers and PWA installation outside local development. Install the
site through the browser's normal **Add to Home Screen** or **Install App** command. The cached shell
and IndexedDB replica open offline. When a new build has downloaded, a dot appears on the gear; the
new worker activates only after **Update Acervo** is selected. Browser Settings also offers **Download Acervo for macOS**
when the server has a native release; a server packaged without one says that no release is
currently published.

## HTTPS with a Tailscale service (recommended for a private tailnet)

Use Tailscale when Acervo should be reachable only by devices in the same tailnet. Serve terminates
browser-trusted HTTPS and proxies it to Acervo's localhost HTTP backend. Do not browse directly to
the backend before the mapping exists.

Give Acervo its **own service**, which means its own hostname and its own port 443, rather than a
port on the machine's shared hostname. This is not cosmetic. Android mints a WebAPK — a real
installed app — only for a site on the default port; on a non-standard port Chrome silently falls
back to a home-screen shortcut, and that fallback does not distinguish two apps that share a
hostname. Hosting Acervo and another self-hosted PWA as ports on one hostname therefore makes them
collide: installing one makes the other's page offer "Open <the first app>" instead of "Install
app", and only one of the two can be installed at a time. Separate hostnames fix it; separate paths
on one origin do not, and would additionally put both apps' browser storage in one bucket, where
uninstalling either offers to erase the other's data.

A service's 443 is bound on the service's own virtual IP, so it is not the host's 443 and cannot
collide with another application, another service, or an unrelated Serve mapping.

### Two server prerequisites

**Tailscale 1.86.0 or later.** Earlier clients have no `--service` flag at all and answer it with
their usage screen; `--configure-https` refuses with this requirement rather than letting that
happen. Check with `tailscale version`. Synology's Package Center channel lags far behind — it may
still offer 1.58 — so install the current package by hand from
[pkgs.tailscale.com](https://pkgs.tailscale.com/stable/#spks), choosing the `-dsm7` file matching
the architecture that `uname -m` reports (`x86_64`, `aarch64` → `armv8`, `armv7l` → `armv7`). Use
**Package Center > Manual Install** *over* the running package. Do not uninstall first: that drops
the node key, so the NAS leaves the tailnet and every existing Serve mapping goes with it. An
in-place upgrade keeps them. `tailscale set --auto-update` is not supported on Synology, so this
stays a manual step to repeat.

**A tag-based identity for the server.** Tailscale refuses a service host that is authenticated as
a person — `tailscale serve --service=…` answers `service hosts must be tagged nodes`. Tagging
*replaces* the device's user authentication: the Tailscale IP stays the same and a new node key is
issued, but the machine stops belonging to the account that logged it in. On a shared host this
affects everything else that machine serves, so grant the tag access before applying it:

1. Declare who may own the tag. A tag cannot be created from any form: the visual policy editor
   writes access rules only, so this has to go in the policy file itself. In the admin console
   sidebar expand **Access controls** and open the **JSON editor**, then merge a `tagOwners`
   section into the existing document rather than replacing it:

   ```json
   "tagOwners": {
     "tag:service-host": ["autogroup:admin"]
   }
   ```

2. Make sure a rule still admits the machine under its new identity. A tailnet left with the
   default "all users and devices, all ports" rule already covers tagged devices and needs nothing
   here. Where that rule has been narrowed, add this *before* tagging, or every application on the
   host becomes unreachable at once:

   ```json
   {
     "src": ["autogroup:member"],
     "dst": ["tag:service-host"],
     "ip": ["*"]
   }
   ```

3. On the **Machines** page, open the server's `⋯` menu, choose **Edit ACL tags**, add
   `tag:service-host`, and save. The tag must already exist in the policy file, and this needs
   Owner, Admin, or Network admin. Confirm the machine's other addresses still answer afterwards.

Then:

1. Keep the default backend bind address `127.0.0.1` and app port `27702`, or save host-specific
   choices in the ignored `.acervo-deploy` profile.
2. In the Tailscale admin console's **DNS** page, enable **MagicDNS** and **HTTPS Certificates** if
   needed. Enabling certificates publishes the generated machine and tailnet DNS names to the
   public certificate-transparency ledger, although access remains private to the tailnet.
3. On the admin console's **Services** page, **Advertised** tab, choose **Define a Service**:

   - **Service name**: `acervo` — the bare name, with no `svc:` prefix. The field accepts only
     letters, digits and dashes, and its contents become the hostname, so naming it `svc-acervo`
     would publish `svc-acervo.<tailnet-name>.ts.net` and have to be referenced as
     `svc:svc-acervo`. The `svc:` prefix belongs only in the policy file and the CLI.
   - **Ports**: `443`, in the field already prefixed with `tcp:`. Not `433`.
   - **Description** and **Service tags** are optional

4. Grant access to the service. Without a grant the name resolves but nothing connects. On the
   **Access Controls** page choose **Add rule** and set:

   - **Source**: `autogroup:member`
   - **Destination**: `svc:acervo` — here the `svc:` prefix is correct, and the console adds it to
     the bare name from the previous step
   - **Port and protocol**: `443` only. Remove **All ports and protocols** if the form offers it;
     leaving it in grants every port on the service, which the app does not need.

   The form's JSON preview is the rule it will save, and the policy file can be edited directly
   instead if you prefer:

   ```json
   {
     "src": ["autogroup:member"],
     "dst": ["svc:acervo"],
     "ip": ["443"]
   }
   ```

5. Install the restricted Acervo launcher once. This is the only routine setup command that asks
   for the NAS account's sudo password, and it is also how the launcher is refreshed after its
   protocol changes:

   ```bash
   ./deploy.sh --install-helper
   ```

6. Add only Acervo's own service listener, and remember the choice:

   ```bash
   ./deploy.sh --service acervo --configure-https --remember-target
   ```

   The command touches nothing but `svc:acervo` and never resets the Serve configuration. It
   reports that nothing changed when the mapping already exists. Unless an auto-approval policy
   covers the host, approve it once from the **Services** page; the service then reads
   **Connected**.

7. Verify the application and API on the service's own hostname, with no port:

   ```text
   https://acervo.<tailnet-name>.ts.net/
   https://acervo.<tailnet-name>.ts.net/api/acervo/v1/health
   ```

8. On the Mac, enter the address, without `/api/...`, as the server on Acervo's sign-in screen.
   Signing in stores it, and the native updater derives its manifest and download addresses from it.

Inspect what the host is serving, including every other service, with:

```bash
sudo /var/packages/Tailscale/target/bin/tailscale serve status
```

### Alternative: a port on the machine's own hostname

Where Tailscale Services is unavailable, Acervo can still take a dedicated port on the machine's
hostname. Use `--https-port PORT` instead of `--service NAME`; the default mapping is HTTPS `27702`
to HTTP `127.0.0.1:27702`, and using the same number is safe because the listeners bind different
addresses and speak different protocols. The command inspects every existing Serve listener first,
does nothing when the exact mapping exists, and refuses to replace a port used by another service.
Port 443 is accepted only when explicitly selected and currently free (or already mapped to this
exact Acervo backend); it is never Acervo's default. A configured `--service` takes precedence, and
the remembered HTTPS port is then left unused rather than mapped as well.

Expect the Android installation limitation described above when two PWAs on this machine are
separated only by port.

Serve mappings configured in the background persist across Tailscale restarts. Inspect the complete
shared-host configuration before making changes:

```bash
sudo /var/packages/Tailscale/target/bin/tailscale serve status
```

Never use a global reset or an unqualified disable command on a shared host. If Acervo's listener
must be removed manually, target only its configured port with `tailscale serve --https=PORT off`.

Every phone, tablet, and computer opening this address must be connected to the tailnet and allowed
to reach the NAS by the tailnet access policy. Use **Serve**, not **Funnel**; Funnel would publish the
service to the public internet.

See Tailscale's current [Serve command reference](https://tailscale.com/docs/reference/tailscale-cli/serve),
[HTTPS setup](https://tailscale.com/docs/how-to/set-up-https-certificates), and
[Synology integration guide](https://tailscale.com/docs/integrations/synology).

## Alternative: HTTPS through the DSM 7 reverse proxy

Keep Acervo's container listener as HTTP on `127.0.0.1:27702` and let DSM terminate HTTPS. This
keeps the application port private and gives the browser, PWA, API, and native downloads one secure
origin.

1. Choose a DNS name such as `acervo.example.com` and make it resolve to the NAS through the network
   path you intend to use.
2. In **Control Panel > Security > Certificate**, add or import a certificate whose name matches
   that DNS name. Assign it to the new reverse-proxy service after the rule has been created.
3. In **Control Panel > Login Portal > Advanced > Reverse Proxy**, create a rule with:
   - Source protocol: `HTTPS`
   - Source hostname: `acervo.example.com`
   - Source port: `443` (or a different unused HTTPS port)
   - Destination protocol: `HTTP`
   - Destination hostname: `127.0.0.1`
   - Destination port: `27702`
4. In the rule's **Custom Header** tab, select **Create > WebSocket**. The current shell does not
   require a WebSocket, but this prepares the same origin for a live channel later.
5. Open `https://acervo.example.com/` and check both `/api/acervo/v1/health` and
   `/api/acervo/v1/mac-release`. Enable HSTS only after the certificate and proxy rule work.

Do not publish port `27702` directly through the router or NAS firewall. Only the explicitly chosen
HTTPS reverse-proxy listener needs to be reachable. Certificates validate DNS names, so use the
certified hostname rather than an address when opening the application. As with Tailscale Serve,
create an Acervo-specific rule and leave every unrelated virtual host and listener unchanged.

The DSM locations and reverse-proxy fields are documented by Synology in its
[Reverse Proxy help](https://kb.synology.com/en-id/DSM/help/DSM/AdminCenter/system_login_portal_advanced?version=7)
and [Certificate help](https://kb.synology.com/en-us/DSM/help/DSM/AdminCenter/connection_certificate).

## macOS application

Build an ad-hoc-signed application and release archive with:

```bash
npm run build:mac
npm run package:mac
```

The application is a thin AppKit host around the same `web/dist` interface the PWA uses. Its native
bridge stores session state and answers for the application's own settings; it holds no vocabulary
model and no operations of its own. **There is one Settings, the interface's**: Acervo ▸ Settings… (⌘,)
opens it, and on the Mac its General page shows the application's own settings — updates, opening at
login, the server — read and changed through the bridge (`macos/Sources/HostSettings.swift`). The HTTPS
Acervo address is asked for on the sign-in screen, stays in local macOS preferences, and is never placed
in source code, documentation or release metadata. Changing server is signing in again.

**Acervo opens at login**, because the update mark is only seen while it is running. A copy in an
Applications folder registers itself once, on its first launch; **Settings ▸ General ▸ Open Acervo at
login** turns it off, and off stays off. The switch reads the system's own answer, so removing Acervo
under System Settings ▸ Login Items shows there too. **A login launch stays in the menu bar** — no window, and no
request for a missing server address — unless **Show the window at login** is on; opening
Acervo yourself always shows the window. A login launch is recognised from the event that opens the
application, not from the launchd service name, which every launch carries.

Running `deploy.sh` on macOS packages the PWA, the server image and the matching native release under
one version and build identity; a deploy from another machine updates the server and PWA and keeps the
native archive already published.

### Updates never interrupt

**An update marks the menu bar; it never takes over the screen.** It never activates the application,
opens a window or puts an alert up, and it never restarts without being asked.

- **Checking is automatic, every six hours**, and can be switched off in Settings. **Installing
  automatically is off by default.**
- **A new build shows as a mark beside the book** in the menu-bar icon, in space reserved for it so the
  icon never shifts, and as one line in the right-click menu — **Check for Updates…** when a build is
  available, **Restart to Update** once one is installed. The mark is deliberately the only thing that
  announces it.
- **A build installed in the background waits** and starts the next time Acervo opens: Settings says
  *"Updates install quietly in the background and start the next time Acervo opens. Acervo never
  restarts itself."*
- **The only controls that restart say so in their own labels** — **Restart Now**, **Update and
  Restart**, **Restart to Update** — so nothing has to confirm the restart afterwards.
- Left-click on the icon opens Acervo; the window can close while the icon stays.

The browser PWA updates the same way in spirit: when a new build has downloaded a dot appears on the
gear, and the new worker activates only when **Update Acervo** is chosen.

## Acervo Desktop

The Mac app that carries the server ([`../desktop.md`](../desktop.md) is its reader's page). It is a second
application beside the one above, with its own bundle id, icon and data, so both can be installed and open at
once. Building it needs an Apple silicon Mac, Xcode, xcodegen, npm and uv:

```bash
scripts/build_desktop.sh              # build/desktop/Acervo Desktop.app
scripts/package_desktop_release.sh    # the same, zipped, checked, and the command that publishes it
```

`--fresh` on either installs Python's packages again instead of reusing the last build's. Run the packaging
with it before a release, so that what is given away is current.

**What is inside.** `Contents/Resources/server/python` is python-build-standalone's CPython, which runs from
wherever it is put, with `requirements/desktop.txt` installed: the server image's packages without the
meaning map's own model and the photo splitter. `server/app` is the same tree as the image's `/app`, because the code finds its
files relative to `src/`, with the strokes, pitch accents, speech recogniser, loop generator and its recorded
music at their pinned versions. It is
1.7 GB, and 800 MB to download: the language detector, the model library, the Korean and Japanese
dictionaries, the speech recogniser and what lays out the map are most of it.

- **Nothing in the app is ever written to.** A changed file breaks its signature, and macOS then refuses to open
  it. So Python is compiled ahead with files it never checks against the source, and everything written goes to
  `~/Library/Application Support/Acervo Desktop`: `server/` with the database, its keys and logs, `media/`,
  `snapshots/`, and `server-output.log`, which says why a server did not start at all.
- **Nothing of the Mac's own is found.** The server gets a minimal environment with only its own Python on the
  path. macOS's stand-in for `git`, for one, answers by offering to install Xcode's tools.
- **PyAV is left out**, with an empty module in its place. faster-whisper imports it for a decoder Acervo does not
  use, and it carries x264 and x265, which are under the GPL.
- **It lists its licences** (`scripts/desktop_licences.py`), and the build stops if any file names the home folder
  of whoever built it.

**Signing.** There is no paid Apple developer account, so it is signed for nobody (ad hoc), and each reader chooses
**Open Anyway** once. macOS offers that only while the signature fits every file. When one differs, even in how
its name is spelled, it says that the app **is damaged** and offers nothing. Finder's unzipper respells names (が
becomes か and a mark), so every file name in the app is plain ASCII, and the build stops at one that is not.
Homebrew would not remove the step: it marks what it installs as downloaded, as a browser does.

**A new version.** Set `version` in `package.json` and write its section in
[`../desktop-changes.md`](../desktop-changes.md); the packaging stops without one. The app finds a release by its tag,
`desktop-<version>-<build>`, compares the build, and shows the release's notes (`macos/Desktop/Updates.swift`). Publish it with
`--prerelease`, as the printed command does: GitHub's "latest" release has to stay the starter vocabularies.
`-ReleasesURL <url>` on the program inside the app has it ask another list, for a trial.

**What has gathered since the last one.** `npm run desktop:unreleased` lists the commits after the last
`desktop-` tag, and `./deploy.sh` ends with their number. Whatever a person using Acervo Desktop would notice goes
into [`../desktop-changes.md`](../desktop-changes.md) as it is made, under the next version, so a release starts with
its section already written. The tag is made on GitHub, and the printed command fetches it. In VS Code, the
setting `"scm.graph.badges": "all"` shows the tags in the graph: everything above the newest one is unreleased.

**Checking.** `scripts/check_desktop.py` opens the built app on an empty folder of its own and asks what only a
complete copy can answer: word frequencies in Spanish, Chinese, Japanese and Korean, a sentence spoken by the Mac and
heard back, strokes, pitch accents, a map, a whole loop, and a provider's refusal of a wrong key. What speaks the loop and
places the map stands in for a provider and costs nothing. It also takes the app's port, kills
the app, and checks that no server is left and that the signature still holds. The packaging runs it on the
zip, unpacked by the program Finder uses.

**Opening** takes about 2 seconds on a quiet M-series Mac, nearly all of it Python loading its modules, and
two or three times that on a busy one. `server.md` ("Standalone") has how the app and the server start and stop
together. **Closing the window quits**, and asks first while something is being made: a job that is running
stops and is offered again in Settings ▸ Activity, and one still waiting continues at the next opening.

`-DataFolder <path>` on the program inside the app opens it on other data, for a trial.

## What lives on the server

Everything is under the deployment root, and a deploy replaces only the release it installs:

```text
data/server            the vocabulary database, the providers' keys (providers.secrets.json, mode 600),
                       the git backup's address and token (backup.secrets.json, mode 600) and
                       working copies (git-backup/), the take cache, the style samples and the
                       meaning maps beside it
data/media             pictures and recordings (ACERVO_MEDIA_PATH)
data/snapshots         the database's own snapshots: daily and at each start, skipped when nothing
                       changed (ACERVO_SNAPSHOTS_PATH); --reset-database leaves them alone
data/dictionaries      compiled dictionaries, merged in from each release or installed from Settings
data/speech-cache      the corpus's downloaded captions — not regenerable; deleted only with a
                       channel the owner removes in Settings ▸ Clips
data/speech-index      the corpus's index — rebuilt from the captions
data/speech-catalogues the corpus's channel list, seeded once and then the owner's
data/lexibeat-bundle   the loop generator's samples, installed once
data/lexibeat-out      finished tracks waiting to be stored
data/anki-server       the Anki sync server's collection
data/acervo-worker     the headless Anki robot's collection
downloads              the macOS release, outside the served directory so no service worker precaches it
backups                a dated copy of the Anki files from every deploy, and of the database on
                       --reset-database; ten are kept
releases               the unpacked releases
deployment.env, secrets.env   the deployment's settings and credentials, mode 600
```

`web/dist/` and `deploy/acervo/server/web/` on the laptop are generated staging directories that the
build repopulates; they are never committed.

## The containers

- **`acervo-server`** packages `src/acervo/`, the prompts and the built interface, and serves `/` and
  the whole API on one port. It also carries the **stroke data** the Write sheet checks characters
  against, Chinese and Japanese — about 50 MB of small files — fetched while the image is built from the versions and digests
  in `deploy/acervo/strokes/pin.json`, in a layer above Acervo's code, so a deploy fetches it again
  only when the pin changes and the release archive never carries it. The build needs the npm registry
  and GitHub for that one step, as it needs Hugging Face for the encoder. A laptop running the server locally
  fetches the same files with `python3 deploy/acervo/strokes/fetch.py` into `vendor/strokes/` and
  points `ACERVO_STROKES_PATH` at it. The **Japanese pitch accents** (12 MB) come the same way from GitHub:
  `deploy/acervo/accents/pin.json`, `fetch.py`, `vendor/accents/` and `ACERVO_ACCENTS_PATH`. **Its healthcheck asserts an HTTP 200**, not a TCP connect, and the command
  it runs must be one the image actually has: a container whose healthcheck binary is missing reports
  unhealthy forever while serving perfectly, and the installer then fails a working deployment.
- **The companions** — the Anki sync server, the spoken-usage corpus and the loop generator — each have
  no published port and a **liveness** healthcheck. Readiness would fail the install of a working
  service: the corpus is unready until it has built an index, and the generator until its samples are
  installed. Whether they are ready is a question for Settings, not for the installer. The loop generator
  holds **no provider credential at all**; it is handed a voice per render instead
  ([`../features/loops.md`](../features/loops.md) §2.3).
- **Every healthcheck runs once a minute**, three misses to "unhealthy". A probe is not free: each
  makes Docker rewrite the container's state with an fsync, and at five seconds across four services
  that kept the NAS's disks at ~200 small writes a second around the clock. Nothing restarts on
  "unhealthy" — it is a readout for DSM and `--status` — so a minute is soon enough. **The installer
  does not wait on that cadence**: Docker's first probe comes a whole interval after start, so it runs
  each container's own healthcheck command itself with `docker exec`. A probe that answers 200 is
  also kept out of the access log; one that fails is still logged.
- **`acervo-worker` is not a service.** It is `profiles: ["tools"]`, with no ports, started by
  `docker compose run --rm` for one job, so a new job is a new subcommand of `scripts/acervo_worker.py`,
  never a new compose service. It writes through the owner's own account, is deliberately not given
  `ACERVO_JWT_SECRET` (which signs every account's tokens), and does not depend on the server, which
  would build and start the whole API to compile a dictionary.

## Deploying a change

```bash
./deploy.sh                 # build, ship and install the current checkout
./deploy.sh --rebuild       # the same, reusing nothing: every image layer and every dictionary
./deploy.sh --status        # what is running, and whether it is healthy
```

### What a deploy rebuilds

**Only what changed**, and `--rebuild` is the way to say otherwise. Three things make that true, and
each was measured on the NAS before it was written down.

- **The images are built on a base pinned by digest**, the same one in all four Dockerfiles. A tag is
  a pointer upstream moves — `python:3.12-slim-bookworm` moved three times in three weeks — and a build
  that follows it discards every layer below: torch, every requirement and 900 MB of model weights,
  reinstalled over twelve minutes for a deploy that changed none of them. **Upgrading the base is
  editing that digest**, in all four files (a test holds them to one), and it costs one such rebuild.
  Nothing upgrades it unasked, so the base's security fixes arrive when the digest is edited and not
  before.
- **Inside an image, what changes most often comes last, and nothing runs after it.** A layer is
  rebuilt when anything above it changed, and on the NAS's disks every rebuilt layer costs between
  five and forty seconds whatever its size. So installs and directory set-up come first, then the
  content in order of how rarely it changes, then `src`, then the built interface; files are made
  readable by `COPY --chmod` rather than by a `chmod` step at the end. A code change rebuilds two
  layers of the server image and a prompt change three.
- **A container whose image did not change is left running.** The Anki sync server runs none of
  Acervo's code, so its image stops at the build stage before the code is copied; the loop generator
  copies three files of its own; the corpus service copies `acervo.models` and little else. A deploy
  that touches none of those restarts only the server.

**Compiled dictionaries travel only when they change.** They are most of a release — 800-odd MB
against a few MB of everything else — and the installer merges a release's dictionaries into the
published ones, so a release carries only those whose checksums differ from what this machine's last
successful deploy to the same server left there. That record is `build/deploy-state/` on the deploying
machine and is as disposable as the rest of `build/`: without it the next deploy sends them all.

**`--rebuild` reuses nothing**: every image from its first layer with the base pulled again, and every
dictionary sent again. It takes around a quarter of an hour, builds before anything is stopped, and is
for the day a reused layer is suspected of being wrong or the server has lost its dictionaries. It is
not how the base image is upgraded — the digest is.

**Every deploy sets the server's timezone**, which is what its days — the review statistics' — and
the nightly hour are read in. It is the deploying machine's own zone (`TZ`, else `/etc/localtime`),
or `--timezone Europe/London` to name one; a deploy that can find neither keeps the zone the server
already has. `deployment.env` is rewritten whole on every deploy, so a zone added to it by hand would
not survive the next one.

**A healthy deploy cleans up after itself**: it keeps the current release tree and the two before it,
and removes the images its build superseded. Only Acervo's images are removed, picked by the project
label compose puts on what it builds, because the host's Docker belongs to other applications too. A
failed deploy removes nothing, so the previous release is still there to be looked at.

**A deploy refuses while the server has open jobs**, because it never carries a job across a version.
`--cancel-jobs` cancels them first and then deploys; `--jobs open` and `--jobs cancel` ask or cancel
without deploying.

**A schema change needs nothing from you.** The new server copies the database into a `before-update`
snapshot and converts it as it starts ([`../architecture/server.md`](../architecture/server.md), "Changing the
schema"). If that fails, the database is as it was, the server does not start, and the deploy ends with its log,
which says why. Deploying the previous version again opens the words meanwhile. A database a newer
version wrote is refused.

**`--reset-database`** rebuilds the database from scratch instead. It asks for `RESET ACERVO VOCABULARY`
to be typed, keeps a copy under `backups/`, and discards every account and word on the server; Anki data is left
alone (`--reset-anki` is the separate flag for that). Recreate the account with `--create-account`.
Device replicas notice the new dataset identity and stop rather than overwrite themselves.

### DSM and "Container acervo-server-1 stopped unexpectedly"

Container Manager keeps a profile of each container in
`/var/packages/ContainerManager/etc/<container>.config`. Whenever a container stops, its event watcher
reads that file, and emails "stopped unexpectedly" if the profile says the container is enabled. **The
exit code plays no part**, so no cleaner shutdown avoids the email. A stop made in Container Manager
itself switches the profile off first; Compose knows nothing of it, so to DSM every deploy looks like a
crash.

Compose never writes a profile. Container Manager does, for every container it starts, which after a
NAS restart or a Container Manager update is all that were running. That is why a container first
deployed since the last restart stops silently and an older one does not.

So the installer deletes the profiles of Acervo's own four containers just before it stops or replaces
any (`forget_dsm_profiles` in `install.sh`), on every deploy because a restart writes them again. It
touches no other application's profile.

**The cost** is that DSM does not email about a real crash either, from a deploy until the next NAS
restart. `restart: unless-stopped` still brings the container back, and `./deploy.sh --status` shows its
health.

If the email does arrive after a deploy, look for a profile that is still there:
`ls /var/packages/ContainerManager/etc`. `--install-samples` is the one operation that replaces a
container (`lexibeat`) without deleting its profile, so after a NAS restart it can send one.

### Accounts

Registration is closed and there is no superuser. One account is made at a time, with the password read
from the terminal and never placed on a command line:

```bash
./deploy.sh --create-account
```

Without a terminal it reads the two lines, address then password, from stdin, which is how scripts
call it.

An account is deleted in the server container, by an admin command that runs against the live server:

```bash
docker exec acervo-server-1 python -m acervo.admin accounts delete --email learner@account.example.com --dry-run
docker exec -it acervo-server-1 python -m acervo.admin accounts delete --email learner@account.example.com
```

The dry run prints the rows per table and the files and megabytes that would go, and changes nothing.
The real run asks for the address again, refuses while the account has open jobs, takes an
`account-delete` snapshot of the database first (and deletes nothing if it cannot), then removes the
account's rows in one transaction and the files only that account named. A file another account also
names stays. The snapshot still holds the account's rows, but **not its pictures and recordings**:
those are gone for good. Each removed file is a `media removed … reason=account` line in the activity
log, and the whole deletion one `account deleted` line, by account id.

### Snapshots of the database

The server copies its database on its own: once a day, and each time it starts, which covers every
deploy. Either is skipped when the vocabulary has not changed since the last copy of the same kind
([`../architecture/durability.md`](../architecture/durability.md), "What exists").

```bash
docker exec acervo-server-1 python -m acervo.admin snapshots list   # name and size, oldest first
docker exec acervo-server-1 python -m acervo.admin snapshots take   # one now, kept until deleted by hand
```

They are in `data/snapshots` on the host. Each is a complete SQLite database that opens on its own.

**Restoring one** is a deploy option, run from the laptop:

```bash
./deploy.sh --restore-snapshot acervo-20261222T020000Z-daily.db   # a name from `snapshots list`
```

It builds the server image, stops the server and runs `admin snapshots restore NAME` in a one-off
container of the new image. That command refuses a snapshot from a version it does not know, and
refuses to run while a server is listening in its container, so it cannot be used with `docker exec`
on the running server. It copies the database it is about to replace into a **`before-restore`**
snapshot, which is never pruned, and then puts the snapshot in place, giving every account a new
dataset identity. If anything is refused, the previous server starts again and nothing is deployed.
The output names the `before-restore` copy, and restoring that one with the same option undoes the
restore.

After a restore every device stops syncing and asks whether to replace its copy with the server's
([`../architecture/durability.md`](../architecture/durability.md), "Restoring"). Replacing it discards
anything the device holds that was written after the snapshot. The restore is a `snapshot restored`
line in the activity log, and a refusal a `snapshot restore failed` line with its sentence
(`admin log --failed`).

### The git backup

Each account can push its words and pictures to a repository of its own every night
([`../features/export.md`](../features/export.md), "Backup to git"). To set it up for an account:

1. Create an empty private repository, for example on GitHub.
2. Make a token that may write to it and nothing else. On GitHub: Settings ▸ Developer settings ▸
   Fine-grained tokens, that one repository, *Contents: read and write*.
3. In the app, Settings ▸ Data ▸ Back up to git: paste the repository's HTTPS address and the token,
   then Check and save. Back up now makes the first commit; the first push carries every picture, so
   it takes a few minutes.

```bash
docker exec acervo-server-1 python -m acervo.admin backup show                  # each account's repository and last run
docker exec acervo-server-1 python -m acervo.admin backup run --email learner@account.example.com
```

A failed run is a `backup failed` line with its sentence (`admin log --failed`) and a failed step in
Settings ▸ Activity. `--reset-database` takes `backup.secrets.json` with the database, so the token
is pasted again afterwards; the repository's history is untouched, and the next run carries on from it.

### Installing the starter vocabularies

A starter is an ordinary vocabulary, installed into your own account beside your words: Settings ▸ Data
▸ Import lists the released starters, each a link that downloads its zip; choose the downloaded zip in
the same panel (or one from `vocabularies/out/`) and leave it as a new vocabulary. Several at once, from the laptop, with the app's own import:

```bash
cd web
read -rs PASSWORD      # typed, not echoed, and not in the shell's history
printf '%s\n' "$PASSWORD" | npx tsx scripts/install-bundle.ts \
  --server https://acervo.example.com --email learner@account.example.com \
  ../vocabularies/out/acervo-starter-es-MX.zip ../vocabularies/out/acervo-starter-fr-FR.zip
unset PASSWORD
```

Each sends its zip once (~170 MB) and is then written in one step, whole or not at all; the installer
prints how long each part took. It queues no job and makes no model call. A name the account already has
is refused and nothing of that zip is imported, so running it twice is safe;
`--name NAME` imports it under another name, and `--into NAME` adds its words to a vocabulary you have.
An installed starter is like any other vocabulary: where Anki is on, its words and pictures are pushed too.

### Publishing the dictionaries

What Install in Settings ▸ Dictionaries downloads is a GitHub release of its own
([`../features/dictionaries.md`](../features/dictionaries.md), "Installing one"). To make a new one, compile the
dictionaries, then:

```bash
.venv/bin/python scripts/release_dictionaries.py --tag dictionaries-YYYY.MM.N
```

It packs them into `build/dictionaries/` (about 680 MB), rewrites `dictionaries/release.json`, and prints the command that
publishes them. **Publish before deploying or releasing Acervo Desktop**: an Acervo that names a release that is not
there yet fails every installation. The command has `--latest=false`, because GitHub's "latest" release has to
stay the starter vocabularies. Leave older releases where they are, since an older Acervo Desktop installs from them.

A dictionary's zip has the same bytes as long as the dictionary has not changed, and people are offered an update only for those
compiled again since.

## Companion services

- **The spoken-usage corpus** runs one pinned version (`deploy/acervo/speech/pin.json`).
  `./scripts/fetch_speech.sh` fetches and verifies the wheel and the npm tarball it names —
  `--check` verifies without the network — and the release carries them. Upgrading is: edit the pin,
  fetch, deploy. The corpus keeps itself fresh through the nightly run and Settings ▸ Clips.
  If the image does not build because another version of the sentence model is needed, copy the revisions from the
  wheel's `sentence_model.py` into `deploy/acervo/sentences/pin.json`, with the new digests.
  A version that cuts passages differently makes the next update build the whole index, which can take hours; clip
  search keeps working meanwhile. Channels that a new version switches on are not switched on here: do that in
  Settings ▸ Clips ▸ Channels.
  **Before going back to a version older than 0.8.0**, look in `data/speech-catalogues` for a section without
  channels, which removing its last channel leaves, and delete that section: an older version rejects the file.
- **The loop generator** runs one pinned version (`deploy/acervo/lexibeat/pin.json`), whose wheel
  `./scripts/fetch_lexibeat.sh` fetches. **Its ~3.1 GB sample bundle is installed once, on the server,
  with `./deploy.sh --install-samples`**, which reads the URL and digest from the pin and puts the
  bundle where the running service mounts it. Do not type the fetch by hand: a bare
  `docker compose run` omits the deployment's env file, and the bundle unpacks, verifies and reports
  success into a store nothing serves from. Without it no loop can be made.

## Model providers

Providers are added in **Settings ▸ Providers**, each with its key, and nothing about them is
deployment configuration: no file to edit, no variable in compose, no deploy. The server keeps their
rows in the database and their keys in `data/server/providers.secrets.json` beside it, mode 600, so a
backup of the database never carries a key; a deploy leaves both alone. Saving a key checks it with a
call that spends nothing and stores the provider only if the key works
([`../architecture/models.md`](../architecture/models.md), "Credentials"). Which providers answer, and
in what order, is the owner's choice on the same page; with none chosen, they answer in the order they
were added.

No container but the server holds a key. The clip service calls home to the server for each text call
with the operator token in `secrets.env`, and LexiBeat with a render token.

`python -m acervo.admin providers` in the server container prints the providers, which key each holds
as its first and last four characters, and what its last check said, spending nothing. Setting each
provider up — Google Cloud's key or credentials file, and the organisation policy that blocks
creating a service-account key, among them — is [`../providers.md`](../providers.md).

## Worker operations

`acervo-worker` is one-shot work in its own container — a manifest pushed to Anki, compiling a
dictionary, a by-hand loop render — started for one job and then gone. The same launcher runs the
vocabulary's Anki operations inside the running server instead, which is where the
vocabulary is; the server also runs the Anki push and the hourly read by itself. On Synology the Docker socket is root-owned, so reaching
it means reaching root; the question is how narrow the path is, which the **launcher's fixed operation
list** answers. Install it once with `./deploy.sh --install-helper` (it is also how the launcher is
refreshed when its protocol changes), then run operations without a password:

```bash
./deploy.sh --worker anki-pull-state
./deploy.sh --worker build-dictionary --id cc-cedict
```

On the server itself the same operations are `sudo -n /usr/local/sbin/deploy-acervo worker …`, which is
what a cron line or DSM Task Scheduler runs. The operations are `anki-bootstrap-vocabulary`,
`anki-push-vocabulary`, `anki-pull-state`, `anki-export-state`, `anki-adopt-server`,
`anki-bootstrap-upload`, `anki-push` and `build-dictionary`
(`deploy/acervo/run-worker.sh`).
