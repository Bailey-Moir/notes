{ pkgs, ... }:

{
  packages = with pkgs; [
    perlPackages.LaTeXML
    dart-sass
  ];

  languages.texlive = {
    enable = true;
    base = pkgs.texliveBasic;
    lsp.enable = false;
    packages = [
      "standalone"
      "pgf"
      "tikz-cd"
      "dvisvgm"
      "amsmath"
      "amsfonts"
      "jknapltx"
      "rsfs"
      "xkeyval"
      "etoolbox"
      "tools"

      # Needed for the PDFs
      "parskip"
      "cleveref"
      "import"
      "titling"
      "carlisle" # slashed.sty
      "catchfile"
      "catchfilebetweentags"
      "cm-super" # fonts, including list bullets
    ];
  };

  languages.python = {
    enable = true;
    package = pkgs.python3.withPackages (
      ps: with ps; [
        ipython
        beautifulsoup4
        html5lib
        jinja2
      ]
    );
  };

  # Fonts copied into the site.
  env.SITE_FONTS = "${
    pkgs.symlinkJoin {
      name = "site-fonts";
      paths = [
        pkgs.inter
        pkgs.newcomputermodern
      ];
    }
  }/share/fonts";

  # `devenv up` runs the live preview.
  processes.site.exec = "site serve";
  # `site build` and `site serve`, inside the devenv shell.
  scripts.site.exec = ''exec python3 "$DEVENV_ROOT/web/build.py" "$@"'';

}
