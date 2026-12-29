-- Loaded by the keymap in web/README.md.
-- Starts `site serve` once per nvim session, then opens the current note in your browser.
local root = vim.fs.root(0, "devenv.nix")
if not root then
  return vim.notify("site: not inside the vault", vim.log.levels.ERROR)
end

local note = vim.fs.relpath(root, vim.api.nvim_buf_get_name(0)) or ""
local page = note:match("%.tex$") and note ~= "index.tex" and note ~= "notation.tex"
  and note:gsub("%.tex$", ".html") or "index.html"
local url = "http://localhost:8000/" .. page

if vim.g.site_job then
  return vim.ui.open(url)
end

local opened, errors = false, {}
local function on_output(_, lines)
  for _, line in ipairs(lines) do
    if line:match("^built in") then
      if not opened then
        opened = true
        vim.ui.open(url)
      end
      -- Problems found in this build, as a quickfix list (:copen).
      vim.fn.setqflist({}, " ", { title = "site", items = errors })
      if #errors > 0 then
        vim.notify("site: " .. errors[1].text, vim.log.levels.WARN)
      end
      errors = {}
    else
      local file, text = line:match("^  (%S+%.tex): (.+)$")
      if file then
        table.insert(errors, { filename = root .. "/" .. file, text = text,
          lnum = tonumber(text:match("; line (%d+)")) or 1 })
      end
    end
  end
end

vim.notify("site: building")
-- Already inside the devenv shell (say, through direnv)? Then `site` is right there.
local command = vim.fn.executable("site") == 1 and { "site", "serve" }
  or { "devenv", "shell", "--", "site", "serve" }
vim.g.site_job = vim.fn.jobstart(command, {
  cwd = root,
  env = { PYTHONUNBUFFERED = "1" },
  on_stdout = on_output,
  on_exit = function(_, code)
    vim.g.site_job = nil
    if code ~= 0 and code ~= 143 then
      vim.notify("site: server stopped (exit " .. code .. "). Try `devenv up` in a terminal.", vim.log.levels.ERROR)
    end
  end,
})
