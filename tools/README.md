# How this site is built

| Page | Shows | Script and data |
|---|---|---|
| `index.html` | The current board | `current.js`, `data/current.json`, `media/current/`, `files/current/` |
| `revisions.html` | What each revision changed | none |
| `six-layer-study.html` | The archived six-layer study | `six-layer-study.js`, the other files in `data/`, `media/` and `files/` |

`rev-e.html` only redirects old links. The study is pinned to commit 313abe6, where its folder was called `docs/rev-e`, so its GitHub links and its builders (`make_review_downloads.py`, `reports.cjs`, `nets.py`) keep that path.

`site.js` holds the menu and small helpers for every page. `app.js` holds the gallery, 3D view and net explorer for the first and last page.

## Update the main page after a board change

Commit the board, then run these from the repository root, with this branch checked out in `build/gh-pages`. You need Docker, uv and Blender 5.1.

```sh
make images && make audit; make audit-report TIER=3
make export
make -f build/gh-pages/tools/render/board.mk board-inputs
/Applications/Blender.app/Contents/MacOS/Blender --background --factory-startup \
    --python-exit-code 1 --python build/gh-pages/tools/render/scene.py -- --glb
uv run build/gh-pages/tools/build_current.py
```

`build_current.py` names the tag at the commit it runs on, and stops without one. Make a new tag for each release and never move an old one. The builder writes both ZIPs with their licenses, the schematic, the parts list, the link to the full source and `downloads/SHA256SUMS.txt`. It stops if the audit is of another board. `LICENSING.md` says which file is under which license. `--draft` gives quick renders.

The scene places U24, U41, the shield, buttons, USB-C and a few small parts by hand in `modules.py`, `shield.py` and `extras.py`. Move them there when they move on the board, and add a body for each new part without a KiCad model.

Text in `index.html` and `revisions.html` is written by hand. Numbers in the tables come from the data.
