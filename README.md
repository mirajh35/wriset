<img src="docs/images/logo.png" alt="" width="64" align="right">

# WriSet

**LaTeX typesetting for LibreOffice Writer, one click away.** &nbsp;·&nbsp; [Česky](README.cs.md)

Write and format in Writer as usual. WriSet typesets the document with LuaLaTeX and saves a PDF next to it. You do not need to know LaTeX, and your document is not changed.

![The same page in Writer and typeset by WriSet](docs/images/comparison.png)

## What you get

- **Better typography:** LaTeX line breaking, hyphenation, kerning and ligatures
- **Your styles:** fonts, headings, colours, headers, page formats and numbering come from the styles in the document
- **The whole document:** tables, images, drawings, charts, lists, footnotes, columns, text wrapping, cross-references, table of contents and index
- **Citations:** sources from a form or a `.bib` file, references formatted according to ISO 690
- **LaTeX when you want it:** formulas and any LaTeX code typed straight into the text; code copied from Overleaf or elsewhere is pasted from the clipboard with one command
- **A clear report:** WriSet checks every page and tells you what to look at and where to find it

## Installation

WriSet runs on **Linux** (LibreOffice 7.0 or later, Python 3.8 or later) and **Windows** (LibreOffice 7.1 or later). It needs TeX Live or MiKTeX.

1. On Debian, Ubuntu or Mint, install what WriSet needs:

   ```bash
   sudo apt install python3 texlive-luatex texlive-latex-recommended texlive-latex-extra texlive-plain-generic librsvg2-bin fonts-lmodern fonts-dejavu-core
   ```

   On Windows, install LaTeX and Inkscape at the command prompt. Python comes with LibreOffice.

   ```
   winget install MiKTeX.MiKTeX
   winget install Inkscape.Inkscape
   ```

   Inkscape is needed only for SVG images, drawings, charts and formulas from the Math editor. Without it the rest of the document is typeset and WriSet tells you what is missing. Inkscape from the Microsoft Store does not work with WriSet. See the [guide](docs/guide.md#windows) for the settings of MiKTeX.

2. Download `WriSet.oxt` from the [latest release](../../releases/latest).
3. In LibreOffice choose **Tools → Extensions… → Add**, select the file and restart LibreOffice.
4. Run **Tools → Add-Ons → WriSet: check installation**.

Then open a saved document and click the page icon with **TeX** and **PDF**.

![Report after conversion](docs/images/report.png)

## Templates

| Template | For |
|---|---|
| [WriSet-sample.ott](templates/WriSet-sample.ott) | all styles and features on 11 pages |
| [WriSet-blank.ott](templates/WriSet-blank.ott) | the same styles, ready for writing |
| [WriSet-article-en.ott](templates/WriSet-article-en.ott) | the look of the LaTeX class `article` |
| [WriSet-book-en.ott](templates/WriSet-book-en.ott) | the look of the LaTeX class `book` |

## Documentation

The **[user guide](docs/guide.md)** covers formulas, citations, settings, messages, limitations and the command line.

The interface is in English and Czech and follows the language of LibreOffice.

## Good to know

- The result is close to the look in Writer, but line and page breaks always differ slightly.
- WMF and EMF images, rotated text and a few other things are not converted. WriSet reports missing content; see the [full list](docs/guide.md#what-wriset-cannot-do).
- LaTeX code in a document is really run. Read through documents from other people first.

## Problems and ideas

Please open an [issue](../../issues). Attach the report from WriSet (**Copy report**) and, if you can, a small document that shows the problem.

## Building

The extension is a ZIP archive of the folder `src`:

```bash
sh build.sh
```

Comments and messages in the source code are in Czech; the English messages are in [`src/python/wriset-en.json`](src/python/wriset-en.json).

## License

Copyright © 2026 mirajh. WriSet is free software under the [GNU General Public License](LICENSE), version 3 or later. It comes without any warranty. The license does not cover your documents: PDFs made with WriSet and texts written in its templates are yours.
