# The website build

    devenv up                       # http://localhost:8000, rebuilds and reloads on save
    devenv shell -- site build      # writes _site/, plain files any web host can serve

Inside `devenv shell` (or with direnv) these are just `site serve` and `site build`.
Put `_site/`, `web/.cache/` and `.devenv*` in `.gitignore`.

## From nvim (nvf)

    vim.keymaps = [{
      key = "<leader>nw";
      mode = "n";
      desc = "Open this note on the site";
      lua = true;
      action = ''function() dofile(vim.fs.root(0, "devenv.nix") .. "/web/nvim.lua") end'';
    }];

The first press starts the server and opens the current note; later presses just open
the note. Build errors go to the quickfix list. The server stops when nvim does.
VimTeX still builds the PDF as before.

## Writing notes

- `\ex{SplitEpicMorphisms}{text}` links to `split-epic-morphisms.tex`, in any folder.
  `\ex[label]{Note}{text}` links to a `\label` in it, and `\exref[label]{Note}` prints its number.
- A new note only has to exist. index.tex is for the PDFs; the website does not read it.
- The menu follows each note's `\breadcrumb`. Page addresses follow its folder.
- New macros and theorem types go in `notation.tex`, which the PDFs and the site share.
- If diagrams need another TikZ library, load it in `diagram.tex` (and add its TeX
  package to `devenv.nix`). If the text needs another package, add it to the
  `RequirePackage` line in `atomic.cls.ltxml`.

## Changing the site

| File | What it controls |
| --- | --- |
| `static/style.css` | All of the look; colours, fonts and widths are at the top |
| `templates/` | The HTML around each note, and the front page (Jinja) |
| `static/site.js` | Hover previews, the filter box, live reload |
| `build.py` | How links, diagrams and footnotes are turned into HTML |

`serve` picks up changes to everything except `build.py` and `devenv.nix`; restart it for those.
