\NeedsTeXFormat{LaTeX2e}

\ProvidesClass{atomic}
\LoadClass{article} 

\newcommand{\siteurl}{https://notes.charps.net}

\RequirePackage{tikz-cd}
\RequirePackage{mathrsfs}
\RequirePackage{amsmath}
\RequirePackage{amssymb}
\RequirePackage{xcolor}
\RequirePackage[skip=5pt]{parskip}

\RequirePackage{amsthm}

% Theorem environments and maths macros, shared with the website.
\input{notation.tex}

\RequirePackage{hyperref}
\RequirePackage[capitalize,nameinlink,noabbrev]{cleveref}
\definecolor{link}{HTML}{029286} % HTML is format
\hypersetup{
    colorlinks = true,
    citecolor = link,
    urlcolor = link,
    linkcolor = link,
    filecolor = link,      
}

\RequirePackage{slashed}

\RequirePackage{geometry}
\RequirePackage{graphicx}
\graphicspath{{content/resources/}}
\newcommand{\drawing}[1]{
    % 1 / 16
    \begin{center}\includegraphics[scale=0.0625]{web/.cache/drawings/#1.png}\end{center}
}

% Links to other notes open the website. The site build writes web/note-links.sty,
% with one line for each \label in each note:
%   \notelink{Exteriors}{complement}{topology/.../exteriors.html\#Thmtheorem1}{1}
\makeatletter
\newcommand{\notelink}[4]{%
    \@namedef{address of #1/#2}{\siteurl/#3}%
    \@namedef{number of #1/#2}{#4}%
}
\InputIfFileExists{web/note-links.sty}{}{%
    \ClassWarning{atomic}{No web/note-links.sty, so links to notes are plain text. Build the site first}%
}

% \ex[label]{Note}{text} is a link, or just the text if that note is not written yet.
\newcommand{\ex}[3][note]{%
    \@ifundefined{address of \zap@space#2 \@empty/#1}%
        {#3}%
        {\href{\@nameuse{address of \zap@space#2 \@empty/#1}}{#3}}%
}
% \exref[label]{Note} is the number of that theorem, as a link.
\newcommand{\exref}[2][note]{%
    \@ifundefined{number of \zap@space#2 \@empty/#1}%
        {??}%
        {\ex[#1]{#2}{\@nameuse{number of \zap@space#2 \@empty/#1}}}%
}
\makeatother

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

