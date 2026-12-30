{ pkgs, ... }:

{
  packages = with pkgs; [
    perlPackages.LaTeXML
    dart-sass
    (excalidraw-cli.overrideAttrs (oldAttrs: {
      version = "1.4.0";
      src = fetchFromGitHub {
        owner = "excalidraw";
        repo = "cli";
        rev = "a17ec1f9d1ad16004acd320cf81422f7138a4a36";
        hash = "sha256-KedSpL8bxNcynfjSnWpipD82dLgMyH4Vciw1nEogZoE=";
      };
      pnpmDeps = oldAttrs.pnpmDeps.overrideAttrs (oldPnpm: {
        outputHash = "sha256-h0BfcuMe+B95EKdHkb2oBRxZ9GzwDQtXWEwp/G1MoTA=";
      });
      doCheck = false;
    }))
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
      "xcolor"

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

  # devenv up
  processes.site.exec = "site serve";
  scripts.site.exec = ''exec python3 "$DEVENV_ROOT/web/build.py" "$@"'';

}
