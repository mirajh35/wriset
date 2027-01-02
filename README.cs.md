<img src="docs/images/logo.png" alt="" width="64" align="right">

# WriSet

**Sazba LaTeXem z LibreOffice Writeru jedním tlačítkem.** &nbsp;·&nbsp; [English](README.md)

Pište a formátujte ve Writeru jako obvykle. WriSet dokument vysází LuaLaTeXem a PDF uloží vedle něj. LaTeX znát nemusíte a dokument se nezmění.

![Tatáž strana ve Writeru a vysázená WriSetem](docs/images/comparison.png)

## Co získáte

- **Lepší sazbu:** zalomení řádků, dělení slov, vyrovnání písmen a slitky z LaTeXu
- **Vlastní styly:** písma, nadpisy, barvy, záhlaví, formát stránek i číslování se berou ze stylů dokumentu
- **Celý dokument:** tabulky, obrázky, kresby, grafy, seznamy, poznámky pod čarou, sloupce, obtékání, křížové odkazy, obsah i rejstřík
- **Citace:** zdroje z formuláře nebo ze souboru `.bib`, seznam literatury podle ČSN ISO 690
- **LaTeX, když ho chcete:** vzorce a jakýkoli kód LaTeXu přímo v textu; kód zkopírovaný třeba z Overleafu vložíte jedním příkazem ze schránky
- **Srozumitelná hlášení:** WriSet zkontroluje každou stranu a řekne, na co se podívat a kde to najít

## Instalace

WriSet běží na **Linuxu** (LibreOffice 7.0 a Python 3.8 nebo novější) a ve **Windows** (LibreOffice 7.1 nebo novější). Potřebuje TeX Live nebo MiKTeX.

1. V Debianu, Ubuntu a Mintu nainstalujte, co WriSet potřebuje:

   ```bash
   sudo apt install python3 texlive-luatex texlive-latex-recommended texlive-latex-extra texlive-plain-generic texlive-lang-czechslovak librsvg2-bin fonts-lmodern fonts-dejavu-core
   ```

   Ve Windows nainstalujte v příkazovém řádku LaTeX a Inkscape. Python je součástí LibreOffice.

   ```
   winget install MiKTeX.MiKTeX
   winget install Inkscape.Inkscape
   ```

   Inkscape je potřeba jen pro obrázky SVG, kresby, grafy a vzorce z editoru Math. Bez něj se vysází zbytek dokumentu a WriSet napíše, co chybí. Inkscape z Microsoft Storu s WriSetem nefunguje. Nastavení MiKTeXu popisuje [návod](docs/navod.md#windows).

2. Stáhněte `WriSet.oxt` z [posledního vydání](../../releases/latest).
3. V LibreOffice zvolte **Nástroje → Rozšíření… → Přidat**, vyberte soubor a restartujte LibreOffice.
4. Spusťte **Nástroje → Přídavky → WriSet: zkontrolovat instalaci**.

Potom otevřete uložený dokument a klikněte na ikonu listu s nápisem **TeX** a **PDF**.

## Šablony

| Šablona | K čemu |
|---|---|
| [WriSet-šablona.ott](templates/WriSet-šablona.ott) | všechny styly a funkce na 11 stranách |
| [WriSet-prázdná.ott](templates/WriSet-prázdná.ott) | stejné styly, rovnou na psaní |
| [WriSet-article.ott](templates/WriSet-article.ott) | vzhled třídy LaTeXu `article` |
| [WriSet-book.ott](templates/WriSet-book.ott) | vzhled třídy LaTeXu `book` |

## Návod

**[Podrobný návod](docs/navod.md)** popisuje vzorce, citace, nastavení, hlášení, omezení i použití z terminálu.

Doplněk je česky a anglicky podle jazyka LibreOffice.

## Dobré vědět

- Výsledek se vzhledu ve Writeru blíží, ale zalomení řádků a stránek se vždy trochu liší.
- Obrázky WMF a EMF, otočený text a několik dalších věcí se nepřevádí. Chybějící obsah WriSet ohlásí, viz [úplný seznam](docs/navod.md#co-wriset-neumí).
- Kód LaTeXu v dokumentu se opravdu spustí. Cizí dokumenty si nejdřív prohlédněte.

## Chyby a nápady

Založte prosím [hlášení](../../issues), klidně česky. Přiložte výpis z WriSetu (**Kopírovat výpis**) a pokud to jde, malý dokument, na kterém se chyba projeví.

## Licence

Copyright © 2026 mirajh. WriSet je svobodný software pod licencí [GNU General Public License](LICENSE), verze 3 nebo novější, bez jakékoli záruky. Licence se netýká vašich dokumentů: PDF vytvořená WriSetem a texty napsané v jeho šablonách jsou vaše.
