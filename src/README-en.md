# WriSet 4.1

*Česky: [README.md](README.md)*

An extension for LibreOffice Writer. One click typesets the open document with LuaLaTeX and saves it as a PDF. The document itself is not changed.

The extension is in English and Czech. It follows the language of LibreOffice: Czech and Slovak LibreOffice get Czech, all others get English.

**Contents:** [Quick start](#quick-start) · [What it can do](#what-wriset-can-do) · [Maths and LaTeX code](#maths-and-latex-code-in-writer) · [Citations](#citations-and-references) · [Automatic adjustments](#what-wriset-adjusts-by-itself) · [Limitations](#what-wriset-cannot-do) · [Report after conversion](#report-after-conversion) · [Settings](#settings) · [Templates](#templates) · [Installation](#installation) · [Manual editing in LaTeX](#manual-editing-in-latex) · [Command line](#using-the-command-line) · [Troubleshooting](#troubleshooting) · [History](#version-history)

## Quick start

1. Save the document.
2. Click the **WriSet** button (page icon with **TeX** and **PDF**). The green **Σ** next to it inserts LaTeX code.
3. A window shows the progress. **Cancel** stops the conversion.
4. The PDF appears next to the document as `name-typeset.pdf`. The window lists what to check; **Open PDF** or Enter opens the result.

There are seven commands in **Tools → Add-Ons**:

| Command | What it does |
|---|---|
| WriSet: typeset to PDF | same as the button |
| WriSet: settings | opens the settings window |
| WriSet: check installation | lists missing packages and the command that installs them |
| WriSet: insert LaTeX code | inserts a formula into the text (also the **LaTeX** button); selected text gets the LaTeX style |
| WriSet: paste LaTeX code from clipboard | inserts copied code as plain text and gives it the LaTeX style; use it instead of Ctrl+V |
| WriSet: paragraph is LaTeX code | gives the paragraph the LaTeX style, for displayed equations |
| WriSet: insert citation | lets you choose a source and cites it in the text (also the **Citation** button) |
| WriSet: list of references | inserts the list of cited sources, or updates it |

**The main rule:** the appearance comes from the styles in the document (F11). If something should look different in the PDF, change the style in Writer.

## What WriSet can do

### Page
- size and margins from the page style (F11 → Page Styles), including mirrored margins for double-sided printing
- the page style applies from the first paragraph or heading of the document, so a **First Page** style without a header stays without a header
- headers and footers: several paragraphs, a table, an image, page number, page count, lines, font, tab stops from the style; different ones on left, right and first pages
- chapter name in the header: number only, name only, or both
- a taller header takes its space from the text, as in Writer
- text in several columns, see [Columns](#columns)
- a different title page, page breaks, restarted page numbering, Arabic and Roman numerals and letters

### Columns
- a section with columns (**Format → Columns** for selected text, or **Insert → Section**) and columns for the whole page (F11 → Page Styles → Columns)
- number of columns, gap and separator line from Writer, column breaks, balanced and unbalanced columns
- headings, lists, tables, footnotes, frames and code listings work inside columns; a long table continues in the next column
- images and tables wider than a column are reduced to its width; images are not moved and text does not wrap around them
- columns of different widths are typeset with equal widths, and WriSet reports it

### Headings and table of contents
- five heading levels: font, size, weight, colour, alignment, line spacing, spacing, bottom line
- a heading may contain a footnote, an image or a cross-reference
- numbering from Writer, for example 1.2 or A.1, and headings without a number
- a single heading may differ from the others of its level in font, size, colour or alignment; left and right heading indents
- the table of contents has links and is always regenerated; its title appears in the header when the Contents Heading style has outline level 1
- lists of figures and tables (**Insert → Table of Contents and Index**) are always regenerated from the captions, with page numbers from the PDF
- hyperlinks to headings, bookmarks, tables, images, frames and sections; WriSet reports missing targets
- cross-references (**Insert → Cross-reference**): numbers of pages, chapters, figures, tables and notes match the PDF even when they are out of date in Writer; WriSet reports deleted targets
- landscape pages or pages of another size from the page style, with their own header: **Insert → More Breaks → Manual Break → Page Break**, style **Landscape**; return the same way with **Default Page Style**
- alphabetical index: number of columns and gap from Writer, page numbers from the PDF, with links. The list of entries comes from Writer, so update the index there after adding entries

### Paragraphs
- font, size, weight, colour, alignment, indents and spacing above and below
- line spacing from the style: proportional (1.5 lines), fixed, at least; 100% is LaTeX line spacing, higher values come out as in Writer
- hyphenation follows the language set for the text in Writer; code, headings and text with the language "None" are not hyphenated
- drop caps (**Format → Paragraph → Drop Caps**) over 2 to 9 lines, with several letters or a whole word
- negative indents, so text can reach into the page margin
- hanging indents (bibliography) and tab stops anywhere in the line: left, centred, right and decimal, with dots or a line; an underlined tab becomes a line to fill in
- background and borders on any side: solid, dashed and dotted
- adjacent paragraphs with the same border or background join into one box
- preformatted text and code: monospaced font, spaces, indentation, tabbed columns and empty lines

### Text
- expanded and condensed text; single, double, wavy, dotted and dashed underline
- bold, italic, underline, strikethrough, small caps, all caps, lowercase, capitalised words, superscript, subscript, colour, size; for parts of the text and for whole paragraph styles
- text highlighting, also over several lines and inside headings, tables and links
- automatic font colour is white on a dark background, as in Writer
- a word longer than the line or cell is broken, at a hyphenation point where possible
- links to web pages, files and places in the document; long addresses are broken
- footnotes, also in tables, frames, captions and headings
- characters missing from the font (⚠, α) are taken from DejaVu Sans

### Lists
- bullets and numbering up to 10 levels, numbering continued after an interruption
- manually set item numbers, compound numbers (`b.ii.1.`), items without a number
- indents, bullet character, spacing and number alignment from Writer

### Tables
- column widths, merged cells, padding and vertical alignment of every cell
- borders of each cell separately: colour, width, solid, dashed, dotted, double; when two adjacent cells have different lines on their shared edge, both are drawn, as in Writer
- background of cells, rows and the whole table, spacing above and below the table
- a paragraph with a border or background inside a cell, a table inside a table
- left, right and centred alignment and left indent from **Table → Properties → Table → Alignment**
- a table that is too wide is reduced to the page width
- a long table is split between pages and repeats its header row
- a table of up to 8 rows stays in one piece unless it is taller than the page
- a row or merged cell taller than the page is split and continues on the next one
- headings inside a table also reach the table of contents and the header

### Images
- SVG (converted to vector PDF), PNG, JPG and PDF; GIF, BMP, TIFF and WebP when ImageMagick (`sudo apt install imagemagick`) or Pillow is installed
- placed left, right, centred or indented from the left; borders and background of images and text frames
- an image wider than the text or taller than the page is reduced
- cropping (**Properties → Crop**)
- rotation by any angle and flipping; the size is the same as in Writer, a rotated image is reduced only if it does not fit
- a damaged image does not stop the conversion: the PDF has a box in its place and the report shows where it is
- a very small image (under 1 mm) is typeset and reported, since it may be in the document by mistake
- an image that does not fit on the page moves to the top of the next one and text fills the gap; the order of images is kept. In the text, refer to "see Figure 2" rather than "in the following picture"
  - this applies to images with a caption and to standalone images without one that are taller than 3 cm; smaller ones (formulas, icons) and tables stay in place
  - a caption always stays with its image, below or above it. **Insert Caption** works best; a caption typed by hand is recognised by its beginning ("Obrázek 1:", "Figure 1:", "Fig. 1 –", "Chart 2." and so on), and below an image also by a style with Popisek, Titulek or Caption in its name (at most 400 characters)
  - an image directly under a heading, followed by no text (but by another heading, a page break, a table or the end), moves to the next page together with the heading; the heading is not left alone at the bottom
  - a page that holds only moved images starts at the top
  - an image anchored in a paragraph that also contains text, and images on the title page, stay in place too
  - in the settings, `move_images = caption` moves only images with a caption, `no` moves none
- drawings and shapes from Writer, charts and Math formulas become vector images, see [Drawings and charts](#drawings-and-charts)
- text wraps around images and frames, see [Text wrapping](#text-wrapping)
- images placed one after another in one paragraph are arranged in rows as in Writer
- images side by side: in a two-column table, or two images with captions anchored **As Character** in one paragraph; they move together

### Text wrapping
Text wraps around an image or frame when it is set that way in Writer (**Properties → Wrap**) and the object is anchored **To Paragraph** or **To Character**.

- paragraphs, headings, lists and code listings wrap, several in a row too
- the object stands at the left or right margin; a small offset from the margin is removed
- when the object does not fit on the page, it waits for the next one while the text goes on; it may therefore stand a paragraph later than in Writer
- **tables:** Writer cannot wrap text around a table itself. Put the table in a frame (**Insert → Frame**) and set wrapping for the frame
- text does not wrap around an object in the middle of a line, an object so wide that less than a quarter of the width would remain beside it, or an object in a table or in columns; these stand on their own
- another table, a standalone image or a bordered paragraph cannot stand beside the object and starts below it
- to switch it off, set `text_wrap = no` in the settings

### Drawings and charts
When you convert **with the button**, WriSet saves drawings, charts and Math formulas as vector images, so they look the same in the PDF as in Writer.

- free shapes that lie side by side or at most 3 mm apart form one drawing and keep their relative positions. It is safer to group them in Writer (select them, right-click, **Group**)
- a drawing has its own place in the PDF below the text of its paragraph and does not overlap text or images; a shape anchored **As Character** stays in the line
- a rectangle with more than 150 characters of text, and a shape with an embedded text box, are typeset as a frame with text
- drawings cannot be converted from the command line; only their text or a message remains

### Formulas and LaTeX code
- formulas in sentences, headings, tables, lists and footnotes, displayed and numbered equations, references to them
- your own commands and packages, diagrams, chemical equations and any other LaTeX code
- guide with examples: [Maths and LaTeX code in Writer](#maths-and-latex-code-in-writer)

## Maths and LaTeX code in Writer

Type formulas and LaTeX code straight into the document as ordinary text. WriSet recognises LaTeX **only by the style**; the characters `$` or `\` alone mean nothing. Writer therefore shows the source code, and you see the finished formula in the PDF.

| Style | Type | Use |
|---|---|---|
| **LaTeX** | character | a piece of code inside a sentence, heading, table cell, list item or footnote |
| **LaTeX** | paragraph | the whole paragraph is code: a displayed equation, diagram or table |
| **LaTeX preamble** | paragraph | packages and your own commands for the whole document; not shown in the PDF |

### Pasting copied code

1. Copy the code, for example from Overleaf, a web page or a chat (**Ctrl+C**).
2. Place the cursor where it should go.
3. Choose **Tools → Add-Ons → WriSet: paste LaTeX code from clipboard**.

The code is inserted as plain text and has the LaTeX style straight away. One line pasted into a sentence stays in it; several lines or a displayed equation (`\[`, `\begin`) get their own paragraphs. A single **Ctrl+Z** undoes the insertion.

### A formula inside a sentence

1. Put the cursor where the formula should be.
2. Click the green **Σ** (or **Tools → Add-Ons → WriSet: insert LaTeX code**).
3. Type the formula between two `$` characters, for example `$U = R \cdot I$`, and confirm.

The inserted code has the LaTeX style, and the text after it continues normally. Alternatively, type the code straight into the text, select it including the `$` characters and click **Σ**. The selected text just gets the style. Edit it in the text like anything else.

| You type | Meaning |
|---|---|
| `$U = R \cdot I$` | product with a dot |
| `$I = 1.5$` | decimal point; in languages with a decimal comma, `$1,5$` prints without a space and lists need one: `$1, 2, 3$` |
| `$x_1$`, `$x_{max}$` | subscript; more than one character goes in `{ }` |
| `$x^2$`, `$10^{-3}$` | superscript |
| `$\frac{a}{b}$`, `$\sqrt{2}$` | fraction, square root |
| `$\alpha$, $\varphi$, $\Omega$` | Greek letters |
| `$\le$, $\ge$, $\neq$, $\approx$, $\pm$` | ≤ ≥ ≠ ≈ ± |
| `$P_{\mathrm{loss}}$` | upright type in a subscript |
| `$t \text{ is time in seconds}$` | ordinary text inside a formula |

### A displayed equation

1. Type the code in its own paragraph, on several lines if you like.
2. Leave the cursor in it, or select all its paragraphs.
3. Choose **Tools → Add-Ons → WriSet: paragraph is LaTeX code**.

An equation without a number:

```latex
\[ P = U \cdot I \cdot \cos\varphi \]
```

A numbered equation with a name you can refer to:

```latex
\begin{equation}
  Z = \sqrt{R^2 + \left(\omega L - \frac{1}{\omega C}\right)^2}
  \label{eq:impedance}
\end{equation}
```

In the text, type `\eqref{eq:impedance}` in the LaTeX character style for the number in parentheses, or `\pageref{eq:impedance}` for the page number. Writer's cross-references do not work for equations.

Several lines aligned at the equals sign (`&` marks the alignment point, `\\` ends a line):

```latex
\begin{align}
  f_0 &= \frac{1}{2\pi\sqrt{LC}} \\
  Q   &= \frac{\omega_0 L}{R}
\end{align}
```

With an asterisk (`align*`, `equation*`) the lines are not numbered. Cases and matrices:

```latex
\[ |x| = \begin{cases} x & x \ge 0 \\ -x & x < 0 \end{cases}
   \qquad \mathbf{A} = \begin{pmatrix} 1 & 0 \\ 0 & 1 \end{pmatrix} \]
```

- Adjacent paragraphs in the LaTeX style form one piece of code. You can separate lines with Enter or Shift+Enter; empty lines inside an equation do no harm.
- Nothing needs to be inserted between two displayed equations.

### Packages and your own commands

Create a paragraph style named exactly **LaTeX preamble** (F11, right-click, New; the Czech name **LaTeX preambule** works too), or use a [template](#templates) that already has it. Paragraphs with this style can be anywhere; the clearest place is the beginning:

```latex
\usepackage{siunitx}
\usepackage[version=4]{mhchem}
\newcommand{\ohm}{\,\mathrm{\Omega}}
\newcommand{\unitof}[1]{\,\mathrm{#1}}
```

In the text, in the LaTeX style, this is then enough:

| You type | Needs | In the PDF |
|---|---|---|
| `$R = 230\ohm$` | your command `\ohm` | R = 230 Ω |
| `$I = 1.5\unitof{A}$` | your command `\unitof` | I = 1.5 A |
| `\qty{4.7}{\kilo\ohm}` | `siunitx` | 4.7 kΩ |
| `\ce{H2SO4 + 2 NaOH -> Na2SO4 + 2 H2O}` | `mhchem` | a chemical equation |

- You do not need to load `amsmath`, `amssymb`, `amsfonts`, `xcolor` and `graphicx`.
- When a package is missing, WriSet names it and suggests the installation command. `siunitx` and `mhchem` are in `texlive-science`, `circuitikz` is in `texlive-pictures`.

### Diagrams, tables, columns

A LaTeX paragraph is not only for maths. A circuit diagram (with `\usepackage{circuitikz}` in the preamble):

```latex
\begin{center}
\begin{circuitikz}
  \draw (0,0) to[V, v=$U$] (0,2) to[R, l=$R$] (3,2) to[L, l=$L$] (3,0) -- (0,0);
\end{circuitikz}
\end{center}
```

Code can also enclose ordinary Writer paragraphs. Two columns (with `\usepackage{multicol}` in the preamble):

1. a paragraph in the LaTeX style: `\begin{multicols}{2}`
2. ordinary Writer paragraphs
3. a paragraph in the LaTeX style: `\end{multicols}`

Single commands are useful too, for example `\newpage` (new page) or `\vspace{1cm}` (vertical space).

### Things to watch out for

- **Insert copied code with WriSet: paste LaTeX code from clipboard.** Ctrl+V also brings formatting from a web page, chat or Word, and the paragraph loses its LaTeX style. Ctrl+Alt+Shift+V (paste unformatted text) works too, in a paragraph that already has the LaTeX style. To repair code pasted with Ctrl+V, select it and choose **WriSet: paragraph is LaTeX code**.
- **Invisible characters do no harm.** WriSet removes or replaces special spaces, text direction marks, ligatures (ﬁ) and similar characters that come with text from a web page or a PDF.
- **From a complete .tex file**, paste only the part between `\begin{document}` and `\end{document}`. `\usepackage` and your own commands belong in a **LaTeX preamble** paragraph, and so do `\title`, `\author` and `\date` if the text uses `\maketitle`.
- **AutoCorrect does no harm.** WriSet restores quotation marks, dashes, ellipses or ½ that Writer changed in the code.
- **The characters `% # & _` are commands in code.** To print them, type `\%`, `\#`, `\&`, `\_`. In ordinary Writer text, type them normally.
- **Writer formatting has no effect in code.** Set bold, colour and size in LaTeX (`\mathbf{A}`, `\textcolor{red}{x}`).
- **The style must not extend into the surrounding text.** If the text after a formula continues as code, remove the style in Styles (F11, Character Styles) with *No Character Style*.
- **Math editor formulas** (Insert → Object → Formula) are converted as images, in the font from Writer. The LaTeX style gives better-looking and numbered equations.
- **Code cannot see files next to the document.** Give the full path in `\input` or `\includegraphics`; for images it is easier to insert them in Writer.
- `\documentclass`, `\begin{document}` and `\end{document}` do not belong in the code; WriSet reports them.
- The font of formulas is chosen to match the text, for example Libertinus Math with Libertinus Serif, otherwise Latin Modern Math.
- Read through the code in documents from other people before converting them, because TeX really runs it.

### When the code contains an error

No PDF is created, and WriSet shows the faulty code, its chapter and page, and the reason:

| Message | What to fix |
|---|---|
| the closing brace } is missing | every `{` needs a `}` |
| a $ has no counterpart | a formula starts and ends with `$`; check that both have the LaTeX style |
| the numbers of \left and \right do not match | they always come in pairs; the invisible bracket is `\right.` |
| unknown command \… | a typo, or a package or your own command is missing from the preamble |
| ?? instead of an equation number (the PDF is created) | `\eqref` refers to a name that no `\label` has |
| typesetting got stuck | an infinite loop in the code |

If you cannot find the error, temporarily give parts of the code another style and repeat the conversion.

## Citations and references

Sources and the list are formatted according to **ISO 690**.

1. Put the cursor after the sentence and choose **WriSet: insert citation**.
2. Select a source. **New source…** creates one, **Load .bib…** reads sources from a BibTeX file (exported from Zotero, JabRef and others). WriSet remembers the file. Hold Ctrl to select several sources.
3. You can add pages and choose the citation style. Click **Insert**.
4. When you are done, put the cursor where the list belongs and choose **WriSet: list of references**.

| Style | In the text | List |
|---|---|---|
| numbers | [1], with a page [1, p. 12] | in order of citation |
| author and year | (Smith, 2020), with a page (Smith, 2020, p. 12) | alphabetical; the same author and year are told apart by letters: 2020a, 2020b |

- The style applies to the whole document and can be switched at any time in both windows. The option `citations` in the [settings](#settings) can change it for the PDF.
- **Authors** have separate fields for the surname and the first name; **Add author** adds another row. Write an organisation in the first field and leave the first name empty. In the list the surname (SMITH, John) or the whole organisation is in capitals. With four or more authors, the first one and et al. are given.
- In Writer the pages stand after the citation: [1], p. 12. WriSet moves them into the brackets in the PDF and also joins citations that directly follow each other: [1][2] → [1, 2].
- The data are stored in the document as ordinary Writer citations; neither the `.bib` file nor WriSet is needed to open it. A source that is no longer cited in the text does not stay in the document.
- The list is a protected section named `WriSet-literatura`, because it is rebuilt after every change. Correct the data in the citation window with **Edit…** and the look with the paragraph style **References**. Update the list after you delete or move a citation; in the PDF it is always right.
- The language of the terms (p., ed., Available from) follows the language of the document: Czech, Slovak, otherwise English.
- Citations and a bibliography inserted by Writer itself (**Insert → Table of Contents and Index**) stay in the PDF as they are.

## What WriSet adjusts by itself

These adjustments appear only in the PDF:

- a non-breaking space between a number and its unit; in Czech and Slovak text also after one-letter prepositions, in dates and after abbreviations. Each part of the text follows the language set for it in Writer
- several spaces in a row become one (except in code)
- a paragraph where almost all spaces are non-breaking gets ordinary spaces
- empty paragraphs (except in code) and empty headings are left out
- spaces are distributed over the whole paragraph, and words are hyphenated in the language of the document; WriSet names the package to install when the rules for it are missing

## What WriSet cannot do

### Left out
| What | Reported? | What to do |
|---|---|---|
| Math formulas, charts and drawings when run **from the command line** | yes; the PDF has a box marked OBJECT or only the text | convert the document with the button |
| WMF, EMF and other image formats | yes; the PDF has a box | convert them to PNG or SVG |
| images that are only links to a file | yes; the PDF has a box | embed them in the document |
| characters that no available font has | yes | change the font |
| the border of a paragraph in a list | yes | |
| comments | no, this is intentional | |
| hidden text, fields, paragraphs and sections | yes, they are listed | they are not in the PDF and cannot be searched for; chapter and item numbers continue after them without a gap |

### Typeset differently from Writer
| What | Result | Reported? |
|---|---|---|
| columns in a table, in a frame or inside other columns | one column | yes |
| endnotes | footnotes | yes |
| text frames | placed where they are anchored; as ordinary text if longer than a page | yes |
| double and 3D paragraph borders | a single line | yes |
| bibliography inserted by Writer and user-defined index | ordinary text, page numbers are not recalculated | yes |
| tracked changes | as if accepted | yes |
| wrapping on both sides, along the contour, and images behind text | on one side, or on their own | no |
| a tab in a paragraph that wrapped before it, and in a centred or right-aligned paragraph | a fixed space | no |
| a drawing lying over text or over an image | on its own | only for images |
| a different font inside a paragraph | the font of the paragraph (except monospaced) | no |
| a single heading with other spacing or borders than its level | the most common style of that level | only for borders |
| table of contents | its own look, not from the styles Contents 1–5 | no |
| rotated text | ordinary text | no |

Line and page breaks always differ slightly from Writer.

## Report after conversion

After typesetting, WriSet checks every finished page: whether each paragraph of the document is in the PDF and whether anything extends over the margin. Whatever is taller than the page is first split or reduced and typeset again.

Every message gives the place in the source document, for example:

```
- A drawing from Writer cannot be converted and is missing from the PDF (replace it with an SVG image):
     • line 70 × 0 mm, “Shape1” – page 3, chapter “Motor wiring”, near the text “Terminal diagram…”
```

- **page** is the page in Writer, not in the PDF (that one is always marked "PDF page"). It comes from the page breaks Writer saved in the file and is not given for one-page documents. Writer does not save line numbers, so the beginning of the nearest text is shown instead.
- **Find a drawing by its name:** open the Navigator (F5), expand Drawing objects and double-click the name. This also finds drawings you cannot see, such as a line of zero length or a shape without a fill.

The report is divided by severity:

- **Missing from the PDF or not working**: something from the document is not in the PDF, or a link leads nowhere; fix these first
- **Please check**: see whether the result looks as it should
- **For information only**: what WriSet did differently, usually nothing to do

The window can be enlarged and remembers its size. **Copy report** puts the text on the clipboard. The most common messages:

| Message | What to do |
|---|---|
| **Some text could not be converted and is missing from the PDF** | the message shows how the missing text begins; find it in the document, it is often inside LaTeX code |
| **WARNING: part of the content is off the page and not visible** | the same; the message gives the page and the beginning of the text |
| Content did not fit on the page and extends over its bottom margin | the text is visible but reaches into the footer; split the paragraph or reduce the image |
| An image taller than the page was reduced | reduce it in Writer, or leave it |
| A text frame longer than a page was typeset as ordinary text | split it in two |
| A drawing next to an image stands on its own in the PDF, not over the image | merge the drawing and the image into one image, for example in Draw |
| A drawing from Writer cannot be converted and is missing from the PDF | find it in the Navigator (F5); delete it if not needed, otherwise replace it with an SVG image |
| Only the text of a drawn shape was used | check whether the drawing is needed |
| Hyphenation rules for a language are missing | install the package named; until then, words in that language are not hyphenated |
| A font is not installed; a substitute was used | install the font or change the style |
| A character is missing from the font and will not be visible in the PDF | replace the character or change the font |
| A line or table extends over the margin by … mm | look for a long word or a wide image |
| An image is smaller than 1 mm | it is typeset; delete it if it is there by mistake |
| An empty heading was left out | delete it in Writer, otherwise the numbering differs |
| A heading at the end of a table has no content | add content or delete the heading |
| An internal link has no target | the target was deleted or renamed; fix or remove the link in Writer |
| An image is damaged / An SVG image could not be converted / An SVG image is empty after conversion | insert it into the document again |
| SVG images, drawings, charts and formulas from the Math editor are missing from the PDF; there is no program to convert them | install the SVG converter (`librsvg2-bin` on Linux, Inkscape on Windows) and convert the document again |
| Pasted code does not have the LaTeX style | select it and choose **WriSet: paragraph is LaTeX code** |
| There is an error in the settings file wriset.ini | fix the typo; the default value is used until then |
| A heading has a different border from the others of its level | set the border in the heading style |

## Settings

Open the settings with **Tools → Add-Ons → WriSet: settings**. Choose the values in the window and click **Save**. You can also type the font, size, line spacing and colour. **Default values** restores the original settings. Changes apply from the next conversion. They are stored in the file `~/.config/wriset/wriset.ini` (on Windows `%APPDATA%\wriset\wriset.ini`), which you can also edit in a text editor. The options have these names there:

| Option | Default | Values |
|---|---|---|
| `font` | `document` | from Writer, or a font name such as `LM Roman 10` |
| `heading_font` | `document` | the same for headings |
| `table_font` | `document` | the same for tables |
| `font_size` | `document` | size of the body text in points; other sizes are scaled to match |
| `line_spacing` | `1.05` | `1.0` tighter, `1.1` looser; multiplies the line spacing from the style |
| `hyphenation` | `yes` | `yes`: always in ordinary text, even when the style in Writer switches it off; `document`: only where the style switches it on (**Paragraph → Text Flow → Hyphenation**). Centred and right-aligned text and the index always follow the style |
| `paragraphs` | `document` | `indent` (as in a book) or `space` (always with a gap) |
| `nonbreaking_spaces` | `yes` | `no`: do not add them |
| `move_images` | `yes` | `caption`: move only images with a caption; `no`: all stay exactly in place |
| `text_wrap` | `yes` | `no`: images and frames always stand on their own |
| `link_color` | `1F3A93` | an HTML colour (`1F3A93` or `#1F3A93`), or `no` |
| `citations` | `document` | `number`: [1]; `author`: (Smith, 2020); `document`: as chosen in the document |
| `save_tex` | `no` | `yes` also saves the folder `name-typeset-latex` for [manual editing](#manual-editing-in-latex) |

You can add an option that is missing from the file. WriSet reports typos and uses the default value. A settings file with the Czech option names (`pismo`, `radkovani`…) works too, in any language of LibreOffice; to get a new English file, delete the old one and convert a document. For the look of LaTeX, use:

```ini
[wriset]
font = LM Roman 10
paragraphs = indent
```

## Templates

There are two basic templates with the same styles:

- `WriSet-sample.ott`: shows all styles and features on 11 pages, with a title page, table of contents, lists of figures and tables, and an index
- `WriSet-blank.ott`: title page, table of contents and first chapter, ready for writing

Double-click a template to create a new document. To have it in the menu, save it with **File → Templates → Save as Template…**. Delete the sample text; the styles remain. The text language is English (USA); for another language, change it in the **Default Paragraph Style** (Font tab). The paper is A4; for US Letter, change it in the page styles.

### Templates in LaTeX style
They have the look of the LaTeX classes, 11 points, A4 paper, Latin Modern font (`sudo apt install fonts-lmodern`, Writer needs it too):

| Template | Class | Look |
|---|---|---|
| `WriSet-article-en.ott` | `article` | title, author and abstract on the first page, no header, page number centred at the bottom |
| `WriSet-book-en.ott` | `book` | title page, table of contents, "Chapter 1" above the chapter name, every chapter starts on a right-hand page, mirrored margins, chapter name on the left and section name on the right in the header |

- They also have the styles **No Indent** (the first paragraph under a heading, applied automatically) and **List Item**. The article also has **Abstract Heading** and **Abstract**, the book has the page style **Chapter Start**.
- You can put the number above the chapter name in your own document too: **Tools → Heading Numbering → Position → Numbering followed by: New Line**. The word "Chapter" goes in the **Before** field.
- The margins are as wide as in LaTeX. Change them in the page style **Default Page Style**, and for the book also in **Chapter Start**. Then adjust the tab stop in the **Header** style.

### Overview of styles
| Type | Styles |
|---|---|
| paragraphs | Title, Subtitle, Author, Body Text, First Line Indent, Drop Cap Paragraph, Centered Text, Right-aligned Text, Quotations, Foreign Text, References |
| headings | Heading 1–5, Heading without Number |
| boxes and code | Note, Warning, Dark Box, Bordered Paragraph, Preformatted Text |
| forms | Form, Price List, Signature Line |
| images and tables | Centered Image, Figure (image caption), Table (table caption), Table Heading, Table Heading Dark, Table Contents, Table Text Right, Table Note |
| LaTeX code | LaTeX (paragraph and character), LaTeX preamble |
| characters | Strong Emphasis, Emphasis, Source Text, Highlight, Highlight Dark, Colored, Small Caps, Letterspaced, Underline, Double Underline, Strikethrough, Superscript, Subscript, Foreign Word |
| lists | Bullets, Numbers, Letters, Roman Numerals |
| frames | Image Left, Image Right, Box Right (text wraps around them) |
| pages | First Page, Default Page Style, **Landscape**, Two Columns |

Foreign Text and Foreign Word have no language set, so they are not hyphenated or spell-checked. If you often write in one other language, set it in these styles.

A landscape page has its own header style, **Header Landscape**. Its tab stop is at 257 mm, so the chapter name ends at the right margin. Change the tab stop in your own document in a similar way, otherwise it stays where it is on portrait pages.

The same templates also exist in Czech: `WriSet-šablona.ott`, `WriSet-prázdná.ott`, `WriSet-article.ott` and `WriSet-book.ott`.

## Installation

### Requirements
- Linux, or [Windows](#windows)
- LibreOffice 7.0 or later, on Windows 7.1
- Python 3.8 or later (on Windows it is a part of LibreOffice)
- TeX Live or MiKTeX with LuaLaTeX

On Debian, Ubuntu and Mint this command installs everything:

```bash
sudo apt install python3 texlive-luatex texlive-latex-recommended texlive-latex-extra texlive-plain-generic librsvg2-bin fonts-lmodern fonts-dejavu-core
```

| Package | Purpose |
|---|---|
| `texlive-luatex` | LuaLaTeX, the program that creates the PDF |
| `texlive-latex-recommended` | fonts, colours, fine line justification |
| `texlive-latex-extra` | headings, lists, tables, boxes, links |
| `texlive-plain-generic` | strikethrough text |
| `librsvg2-bin` | conversion of SVG images, drawings, charts and formulas from the Math editor (Inkscape will do too); the rest of the document is typeset without it |
| `fonts-lmodern` | Latin Modern font, the last substitute for missing fonts |
| `fonts-dejavu-core` | substitute characters |

For a document in another language, also install its hyphenation rules, for example `texlive-lang-german`, `texlive-lang-french` or `texlive-lang-czechslovak`. If you have MiKTeX or TeX Live straight from tug.org, do not install the `texlive-…` packages with `apt`. You do need the others.

### Windows
1. Install LaTeX and the SVG converter. At the command prompt:

   ```
   winget install MiKTeX.MiKTeX
   winget install Inkscape.Inkscape
   ```

   Or download them from [miktex.org](https://miktex.org/download) and [inkscape.org](https://inkscape.org/release/). TeX Live works too instead of MiKTeX.
2. In **MiKTeX Console** install the updates (**Updates**), and in **Settings** choose to install missing packages **Always**.
3. Install the extension as described below and run **WriSet: check installation**. It prints the command for packages that are still missing.

You do not need to install Python, WriSet uses the one from LibreOffice. The Liberation and DejaVu fonts are installed together with LibreOffice. Inkscape is needed only for SVG images, drawings, charts and formulas from the Math editor. Without it, WriSet typesets everything else and tells you which images are missing from the PDF. It must not be the one from the Microsoft Store, which Windows does not let other programs start; it can stay next to the one from inkscape.org. The first conversion can take several minutes while LaTeX scans the installed fonts.

### The extension
1. **Tools → Extensions… → Add**, select `WriSet.oxt`. An older version is replaced.
2. Restart LibreOffice.
3. Run **WriSet: check installation**.

### Upgrading from WriTeX
WriSet is the new name of the WriTeX extension (versions 1.2 to 3.10).

- Install `WriSet.oxt` like any update; it replaces WriTeX. You do not need to remove WriTeX first.
- The settings and window size are copied to `~/.config/wriset` during the first conversion. The old folder `~/.config/writex` stays and you may delete it.
- **Your own toolbar and keyboard shortcuts** must be set up again, because they point to macros under the old name. Remove the old buttons from your toolbar and add them from **My Macros → WriSet → WriSet**, see below.
- Documents need no changes; the styles **LaTeX** and **LaTeX preambule** still work.

### Your own toolbar with icons and text

The installation adds a toolbar with three icons without text. To create one with three buttons and labels (once, for all documents):

1. Open **Tools → Customize…**, tab **Toolbars**.
2. At the top right, next to **Target**, click the **☰** button (gear menu) and choose **Add…**. Name the toolbar, for example `WriSet`, and confirm.
3. On the left, in **Category**, select **Macros** at the very bottom. In the list below, expand **My Macros → WriSet → WriSet**.
4. Select a macro and add it to the toolbar with the right arrow. Add these one after another:

   | Macro | What it does | Example label |
   |---|---|---|
   | `Vysazet` | typesets the document to PDF | WriSet |
   | `VlozLatex` | inserts code into the text | InLineLaTeX |
   | `VlozSchranku` | inserts copied LaTeX code | PasteLaTeX |
   | `OdstavecLatex` | paragraph is LaTeX code | ParagraphLatex |
   | `Nastaveni` | opens the settings (optional) | Settings |

   The other macros in the list are internal and do not belong on a toolbar.
5. To change a label, select the button on the right and choose **Modify → Rename…**. The arrows on the far right change the order.
6. Click **☰** again and choose **Icon & Text**. Confirm with **OK**.

The icons are assigned automatically. If one is missing, select it with **Modify → Change Icon…**. Switch off the original toolbar in **View → Toolbars**, where it is called **Add-On** and a number. Updates of WriSet do not delete a toolbar created this way.

### Icons in the menu (Linux)

The icons on the toolbar are always visible. In the menu **Tools → Add-Ons**, LibreOffice on Linux usually does not show them, as in its other menus, because it follows the desktop environment. To turn them on:

1. **Tools → Options → LibreOffice → Advanced → Open Expert Configuration**.
2. Search for `IconsInMen`. Set `IsSystemIconsInMenus` to *false* and `ShowIconsInMenues` to *true*.
3. Confirm and restart LibreOffice.

### Fonts
A missing font is replaced with Libertinus Serif, or with Latin Modern if that is not available either. The substitute for a monospaced font is Latin Modern Mono.

## Manual editing in LaTeX

If WriSet does not typeset something the way you want, you can edit the source file directly:

1. Set `save_tex = yes` in the settings and convert the document.
2. The folder `name-typeset-latex` appears next to the PDF. Edit only `document.tex` in it.
3. Run `lualatex document.tex` two or three times in that folder. The result is `document.pdf`.

Each paragraph style from Writer is one environment in the file. Its look is set once, in the section **PARAGRAPH STYLES**:

```latex
\sazbastyl{PreformattedText}{velikost=9/10.98, pismo=\pismoA, zarovnani=vlevo, zleva=6mm}
```

A change here applies to all paragraphs of the style. Write a deviation of a single paragraph in square brackets:

```latex
\begin{Caption}[zarovnani=stred, barva=C00000]
Figure 1: Wiring
\end{Caption}
```

The names of the properties are Czech words (`velikost` size, `pismo` font, `zarovnani=stred` centred, `barva` colour, `zleva` left indent). Comments in the file explain them all.

- An empty line inside an environment starts another paragraph of the same style. Body text has no environment.
- A deviation in brackets is a sign of manual formatting in Writer. It is better to create a separate style for such a paragraph.
- The next conversion creates `document.tex` again. Your edited file is kept as `document-edited.tex`.

## Using the command line

The files `wriset.py`, `wriset_citace.py`, `wriset.lua`, `wriset-prikazy.tex` and `wriset-en.json` are inside `WriSet.oxt` in the `python` folder and must stay together. An OXT file is an ordinary ZIP archive.

```bash
python3 wriset.py document.odt
```

| Option | Meaning |
|---|---|
| `-o output.pdf` | another name or location for the PDF |
| `--tex` | also save the LaTeX source code |
| `--settings file.ini` | use other settings |
| `--open` | open the PDF when finished |
| `--check` | check the installation |
| `--lang en` | language of messages, `en` or `cs`; otherwise from the system |

On Windows, write `"C:\Program Files\LibreOffice\program\python.exe"` instead of `python3`.

## Troubleshooting

- **The button is not visible:** switch it on in **View → Toolbars**, or use the menu Tools → Add-Ons.
- **The first conversion takes long:** LuaLaTeX is scanning the installed fonts. The next one will be faster. WriSet also remembers page numbers, the contents and, on Windows, converted SVG images, so converting the same document again takes about half the time. They are stored in `~/.cache/wriset` (on Windows `%LOCALAPPDATA%\wriset`), are deleted after a month without use, and you can delete the folder at any time.
- **The conversion ends with an error:** run the installation check. If everything is in order, note the text of the error and find the place in the document that causes it.
- **The PDF differs from Writer:** go through the report and the chapter [What WriSet cannot do](#what-wriset-cannot-do).
- **A font was not used:** the name in the settings must be the same as in Writer. After installing a font, run `fc-cache -f` (on Windows `luaotfload-tool --update`).
- **Windows: the PDF cannot be overwritten:** Adobe Reader locks an open file. WriSet finds out right at the start; close the PDF and choose **Retry**.
- **Windows: the conversion did not start:** Python is an optional part of LibreOffice. Run its installer again, choose **Modify** and add it.

## License

Copyright © 2026 mirajh. WriSet is free software under the [GNU General Public License](https://www.gnu.org/licenses/gpl-3.0.html), version 3 or later. It comes without any warranty. The license does not cover your documents: PDFs made with WriSet and texts written in its templates are yours.

## Version history

- **4.1** citations and a list of references according to ISO 690, with sources from a form or a `.bib` file; WriSet also runs on Windows; faster repeated conversion and faster SVG conversion with Inkscape; lines ended with Shift+Enter are aligned correctly in centred and right-aligned paragraphs; Shift+Enter also breaks a heading, with a space in its place in the contents and header; a new command pastes LaTeX code from the clipboard without foreign formatting, and invisible characters in the code no longer matter; `enumerate` and `itemize` lists and the input of quotes and dashes as ` ``…'' `, `--` work in LaTeX code; SVG images with an incorrectly written clip no longer disappear, and an empty SVG image is reported; without Inkscape and `rsvg-convert` the rest of the document is still typeset; an open PDF is detected before the conversion; new WriSet icon
- **4.0.1** the settings are chosen in a clear window; they used to open in the text editor of the system, which did not work everywhere
- **4.0** the extension is in English and Czech and follows the language of LibreOffice; English option names in the settings (the Czech ones still work); non-breaking spaces after prepositions and in dates only in Czech and Slovak text; hyphenation for documents in French, Spanish, Italian and other languages; the style name LaTeX preamble
- **3.11** new name WriSet (formerly WriTeX), the conversion is unchanged; settings and window size are taken over from WriTeX; guide in English
- **3.10** templates in the style of the LaTeX classes article and book; chapter number on its own line ("Kapitola 1" above the name); all caps and slanted Latin Modern in the header; the spacing above the Contents heading also applies at the top of a page; a paragraph indented from the left keeps its first-line indent; a paragraph kept with the next one also stays with a list
- **3.9.1** automatic font colour on a medium-dark background is the same as in LibreOffice 25.2 and later; with MiKTeX, WriSet suggests commands for MiKTeX; a damaged SVG image is reported with Inkscape too
- **3.9** the result window can be resized and scrolled, remembers its size, and the report can be copied; messages are sorted by severity and up to 40 places are listed instead of 5
- **3.8** line spacing above 100% is no longer looser than in Writer; hyphenation in ordinary text is always on (new option `deleni_slov`); foreign languages are hyphenated by their own rules; words in headings are not hyphenated; long words in narrow cells are divided with a hyphen
- **3.7.1** spacing after a list and after a code listing as in Writer: the last list item decides, and an empty line at the end (or beginning) of a listing is not dropped
- **3.7** window with progress and a Cancel button; drop caps, letterspaced text, types of underline, heading indents and negative indents
- **3.6** text in several columns, in a section and on the whole page; rotated and flipped images
- **3.5** text highlighting; drawings, charts and Math formulas as vector images; tabs inside a line follow the tab stops from Writer; white text on a dark background from the same darkness as in Writer
- **3.4** heading sizes given in Writer as percentages; an individual look for a single heading; underline, strikethrough, small caps and superscript set by the paragraph style; small caps also for fonts that lack them; lowercase and capitalised words; white text on a dark background; long words break instead of running into the next cell; tab indentation in code listings; right-aligned Roman list numbers; links to files, tables, images and sections; a damaged image does not stop the conversion; errors in the settings are reported; the document cannot be overwritten by the resulting PDF by mistake
- **3.3.1** italics, bold and colour are kept even for the style used by most of the document; a caption typed by hand stays with its image; a heading does not stay at the bottom of a page without its image and is not separated from its line; a page with only an image starts at the top; image cropping is converted; very small images are reported instead of deleted; the gap between an image and its caption is not reduced by the paragraph spacing
- **3.3** text wrapping around images and frames, so also around tables in a frame; fixed a crash with an image anchored in an empty paragraph
- **3.2** standalone images without a caption are moved too, so no empty spaces appear; images one after another are stacked at the right size; conversion of GIF, BMP, TIFF and WebP; no more false messages about lines extending over the margin
- **3.1.1** messages give the place in the source document: page, chapter, surrounding text, and for drawings also type, size and name; errors in LaTeX code show their place too
- **3.1** readable source file for manual editing: each paragraph style is a LaTeX environment with one definition, explanations in comments, a manually edited file is not overwritten; the look of the PDF does not change
- **3.0.1** fixed documents consisting mostly of code listings: ordinary text is the base again, so notes, formulas and code indentation look right; a footnote always follows its own style
- **3.0** no text is lost without a warning: notes from tables and frames, tables and frames taller than a page, multi-line headers, text in shapes, bibliography heading; every finished page is checked; page style from the start of the document, different headers on first and left pages, Roman page numbers; exact list numbers; borders and colours of every cell; line spacing from the style; image placement and borders; fixed crashes with headings, an empty document and deep lists
- **2.3** cross-references with correct numbers, lists of figures and tables, landscape pages, images with captions side by side, hidden text is not printed, colour icons, warnings about links without a target
- **2.2.1** correct page count also in a document that ends with text in columns or an index
- **2.2** the `amssymb` package in the preamble does not cause an error, more precise advice for a missing package
- **2.1** formulas and your own LaTeX code using the LaTeX style, a button for inserting it, clear error messages
- **1.12** images with a caption are moved so that no empty spaces appear; a caption in a frame with an image keeps its style (italics, size)
- **1.11** index in columns with correct page numbers, fixed numbers printed over text, dots up to the right margin, reliable headers for long tables
- **1.10** left and right table alignment; every table used to be centred
- **1.9** contents heading in the header if its style has outline level 1
- **1.8** headers and footers after the title page follow the next page style, new page numbering from a heading
- **1.7** fixed the `odstavce` option, Latin Modern by its name from Writer, all caps, warnings about columns, landscape pages, highlighting and endnotes
- **1.6** spacing between list items with several paragraphs
- **1.5** paragraph borders, chapter name in the header with TeX Live 2026
- **1.4** paragraphs from styles, preformatted text, fixed disappearing spaces in coloured text
- **1.3** headings and list indents from styles
- **1.2** the name WriTeX, installation check
- **1.1** fixed merged cells and level 4 headings
- **1.0** first version, called Sazba LaTeXem (Typesetting with LaTeX)
