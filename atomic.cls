\NeedsTeXFormat{LaTeX2e}

\ProvidesClass{atomic}
\LoadClass{article} 

\newcommand{\pwd}{/home/charps/Documents/vaults/texvault}

\RequirePackage{tikz-cd}
\RequirePackage{mathrsfs}
\RequirePackage{amsmath}
\RequirePackage{amssymb}
\RequirePackage[skip=5pt]{parskip}

\RequirePackage{amsthm}

% Theorem environments and maths macros, shared with the website.
\input{\pwd/notation.tex}

\RequirePackage{hyperref}
\RequirePackage{xr-hyper} 
\RequirePackage[capitalize,nameinlink,noabbrev]{cleveref}
\hypersetup{
    colorlinks = true,
    citecolor = cyan
}

\RequirePackage{import}
\ifx\HCode\UnDeFiNeD
    \import{\pwd}{index.tex}
\fi


\RequirePackage{slashed}
\usepackage{catchfilebetweentags}

\RequirePackage{geometry}
\RequirePackage{graphicx}
\graphicspath{{\pwd/content/resources}}

\newcommand{\ex}[3][note]{\hyperref[#2-#1]{#3}}
\newcommand{\exref}[2][note]{\ref{#2-#1}}

\makeatletter
\newcommand\currentdoc[1]{\edef\@currentlabel{#1}\label{#1}}
\makeatother

\RequirePackage{fancyhdr}
\fancypagestyle{plain}{
    \fancyhf{}
    \fancyfoot[L]{\theauthor,\hspace{1em} \thedate}
    \fancyfoot[R]{\thepage}
    \fancyhead[L]{{\huge\textbf{\thetitle}}\vspace{1em}}
    \fancyhead[R]{\breadcrumb}
  }

\RequirePackage{titling}
\makeatletter
\def\@maketitle{%
  \newpage
  \par
}
\makeatother
\setlength{\headsep}{35pt}
\setlength{\footskip}{70pt}

\author{Bailey Moir}
\date{\today}

\ProcessOptions

