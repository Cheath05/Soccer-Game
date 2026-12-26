# The Mac app

`mac/build.sh install` (or `just mac-app`) builds `Footsim.app` and puts it in `/Applications`.
It's for this Mac only: it holds the EA FC world, so it's never shared or uploaded.

- **The window** (`Footsim/main.swift`): one web view on the game's own pages, a menu (zoom,
  reload, full screen, Show Saves in Finder), and the server as a child process.
- **The controller** (`ios/Footsim/Pad.swift`, the same file as the phone's): read by the app and handed to
  the page while a match is played as one man.
- **The server** (`Footsim/serve.py`): the phone's (`footsim.phone.main`) on 127.0.0.1:47641 or the
  next free port, behind a key made at each launch that only this window has. It stops when the
  app does, however that happens: its standard input is a pipe the app holds.
- **Inside the bundle:** the game as `ios/scripts/assemble_bundle.sh` lays it out, uv's Python 3.13
  without the parts a game never uses, and the libraries locked in `backend/uv.lock`.
- **Careers** are in `~/Library/Application Support/Footsim/saves`, apart from the repository's
  `saves/` and from the phone's. A new version leaves them alone. The server's log is beside them.
