# WriSet 4.1

*English: [README-en.md](README-en.md)*

Doplněk pro LibreOffice Writer. Jedním tlačítkem vysází otevřený dokument LuaLaTeXem do PDF. Dokument sám nemění.

Doplněk je česky a anglicky podle jazyka LibreOffice: v českém a slovenském prostředí česky, v ostatních anglicky.

**Obsah:** [Rychlý start](#rychlý-start) · [Co umí](#co-wriset-umí) · [Matematika a kód LaTeX](#matematika-a-kód-latex-ve-writeru) · [Citace](#citace-a-seznam-literatury) · [Co upraví sám](#co-wriset-upraví-sám) · [Co neumí](#co-wriset-neumí) · [Hlášení po převodu](#hlášení-po-převodu) · [Nastavení](#nastavení) · [Vzorová šablona](#vzorová-šablona) · [Instalace](#instalace) · [Ruční úprava v LaTeXu](#ruční-úprava-v-latexu) · [Když něco nefunguje](#když-něco-nefunguje) · [Historie](#historie-verzí)

## Rychlý start

1. Uložte dokument.
2. Klikněte na tlačítko **WriSet** (ikona listu s nápisem **TeX** a **PDF**); zelené **Σ** vedle něj vkládá kód LaTeXu.
3. Okno ukazuje průběh, tlačítkem **Zrušit** převod zastavíte.
4. PDF vznikne vedle dokumentu jako `název-sazba.pdf`. V okně se vypíše, co zkontrolovat, tlačítkem **Otevřít PDF** (nebo Enter) ho otevřete.

V nabídce **Nástroje → Přídavky** je sedm příkazů:

| Příkaz | Co dělá |
|---|---|
| WriSet: vysázet do PDF | totéž co tlačítko |
| WriSet: nastavení | otevře okno s nastavením |
| WriSet: zkontrolovat instalaci | vypíše chybějící balíčky a příkaz k doinstalování |
| WriSet: vložit kód LaTeX | vloží vzorec do textu (také tlačítko **LaTeX**); označenému textu dá styl LaTeX |
| WriSet: vložit kód LaTeX ze schránky | vloží zkopírovaný kód jako čistý text a rovnou mu dá styl LaTeX; používejte místo Ctrl+V |
| WriSet: odstavec je kód LaTeX | dá odstavci styl LaTeX, pro samostatné rovnice |
| WriSet: vložit citaci | vybere zdroj a vloží na něj odkaz (také tlačítko **Citace**) |
| WriSet: seznam literatury | vloží seznam citovaných zdrojů, nebo ho aktualizuje |

**Hlavní zásada:** vzhled se bere ze stylů dokumentu (F11). Když má něco v PDF vypadat jinak, upravte styl ve Writeru.

## Co WriSet umí

### Stránka
- formát a okraje podle stylu stránky (F11 → Styly stránky), i zrcadlové pro oboustranný tisk
- styl stránky platí od prvního odstavce nebo nadpisu dokumentu; styl **První stránka** bez záhlaví tak zůstane bez záhlaví
- záhlaví a zápatí: více odstavců, tabulka, obrázek, číslo strany, počet stran, čáry, písmo, tabulátory podle stylu; jiné na levé, pravé a první straně
- název kapitoly v záhlaví: jen číslo, jen název, nebo obojí
- vyšší záhlaví si vezme místo z textu, jako ve Writeru
- text ve více sloupcích, viz [Sloupce](#sloupce)
- jiná titulní strana, konec stránky, nové číslování stran, číslice arabské, římské i písmena

### Sloupce
- oddíl se sloupci (**Formát → Sloupce** pro označený text nebo **Vložit → Oddíl**) i sloupce celé stránky (F11 → Styly stránky → Sloupce)
- počet sloupců, mezera a čára mezi nimi podle Writeru, zalomení sloupce, vyrovnané i nevyrovnané sloupce
- ve sloupcích fungují nadpisy, seznamy, tabulky, poznámky, rámečky i výpisy kódu; dlouhá tabulka pokračuje v dalším sloupci
- obrázky a tabulky široké přes stranu se zmenší na šířku sloupce, obrázky se nepřesouvají a text je neobtéká
- sloupce různé šířky se vysázejí stejně široké, WriSet na to upozorní

### Nadpisy a obsah
- pět úrovní nadpisů: písmo, velikost, řez, barva, zarovnání, řádkování, mezery, spodní čára
- v nadpisu smí být poznámka pod čarou, obrázek i křížový odkaz
- číslování podle Writeru, například 1.2 nebo A.1, i nadpisy bez čísla
- jednotlivý nadpis s jiným písmem, velikostí, barvou nebo zarovnáním, než mají ostatní téže úrovně; odsazení nadpisu zleva a zprava
- obsah s odkazy, vytvoří se vždy znovu; slovo Obsah se dostane do záhlaví, když má styl Nadpis obsahu úroveň osnovy 1
- seznam obrázků a seznam tabulek (**Vložit → Obsah a rejstřík**) se vytvoří vždy znovu z popisků, s čísly stran z PDF
- hypertextové odkazy na nadpis, záložku, tabulku, obrázek, rámec a oddíl; na chybějící cíl WriSet upozorní
- křížové odkazy (**Vložit → Křížový odkaz**): čísla stran, kapitol, obrázků, tabulek a poznámek odpovídají PDF, i když jsou ve Writeru zastaralá; na smazaný cíl WriSet upozorní
- strana na šířku nebo jiného formátu podle stylu stránky, i s vlastním záhlavím: **Vložit → Další zalomení → Ruční zalomení → Stránka**, styl **Na šířku**; zpět stejně se stylem **Výchozí styl stránky**
- abecední rejstřík: počet sloupců a mezera podle Writeru, čísla stran se berou z PDF a jsou to odkazy. Seznam hesel se bere z Writeru, po přidání hesel ho tam aktualizujte

### Odstavce
- písmo, velikost, řez, barva, zarovnání, odsazení a mezery nad a pod
- řádkování ze stylu: násobek (1,5 řádku), pevné, nejméně; 100 % je řádkování LaTeXu, vyšší hodnoty vyjdou stejně jako ve Writeru
- dělení slov podle pravidel jazyka, který má text ve Writeru nastavený; v kódu, v nadpisech a u jazyka „Žádný“ se slova nedělí
- iniciála (**Formát → Odstavec → Iniciály**) přes 2 až 9 řádků, i s více písmeny nebo celým slovem
- záporné odsazení, tedy text zasahující do okraje stránky
- předsazení (literatura) a tabulátory kdekoli v řádku: zarážky vlevo, na střed, vpravo a desetinné, i s tečkami nebo čarou; podtržený tabulátor je čára k vyplnění
- pozadí a ohraničení na kterékoli straně, plné, čárkované i tečkované
- sousední odstavce se stejným ohraničením nebo pozadím se spojí do jednoho rámečku
- předformátovaný text a kód: neproporcionální písmo, mezery, odsazení a sloupce z tabulátorů, prázdné řádky

### Text
- prostrkané a zúžené písmo; podtržení jednoduché, dvojité, vlnkou, tečkované i čárkované
- tučný, kurzíva, podtržený, přeškrtnutý, kapitálky, verzálky, malá písmena, velká počáteční, horní a dolní index, barva, velikost; platí pro úseky textu i pro styl celého odstavce
- barevné zvýraznění textu, i přes více řádků a uvnitř nadpisů, tabulek a odkazů
- automatická barva písma je na tmavém pozadí bílá, jako ve Writeru
- slovo delší než řádek nebo buňka se zalomí, přednostně na místě dělení slov
- odkazy na web, soubory i uvnitř dokumentu, dlouhé adresy se zalomí
- poznámky pod čarou, i v tabulkách, rámečcích, popiscích a nadpisech
- znaky, které v písmu chybí (⚠, α), doplní z písma DejaVu Sans

### Seznamy
- odrážky i číslování až do 10 úrovní, pokračování po přerušení
- ručně zadané číslo položky, složená čísla (`b.ii.1.`), položky bez čísla
- odsazení, znak odrážky, mezery a zarovnání čísla podle Writeru

### Tabulky
- šířky sloupců, sloučené buňky, vnitřní okraje a svislé zarovnání každé buňky
- čáry každé buňky zvlášť: barva, tloušťka, plná, čárkovaná, tečkovaná, dvojitá; mají-li dvě sousední buňky na společné hraně různou čáru, vykreslí se obě, jako ve Writeru
- pozadí buňky, řádku i celé tabulky, mezery nad a pod tabulkou
- odstavec s ohraničením nebo pozadím uvnitř buňky, tabulka v tabulce
- zarovnání vlevo, vpravo, na střed a odsazení zleva podle **Tabulka → Vlastnosti → Tabulka → Zarovnání**
- široká tabulka se zmenší na šířku stránky
- dlouhá tabulka se rozdělí mezi stránky a zopakuje hlavičku
- tabulka do 8 řádků zůstane vcelku, pokud není vyšší než strana
- řádek nebo sloučená buňka vyšší než strana se rozdělí a pokračuje na další
- nadpisy uvnitř tabulky se dostanou i do obsahu a záhlaví

### Obrázky
- SVG (převede se na vektorové PDF), PNG, JPG a PDF; GIF, BMP, TIFF a WebP, když je nainstalovaný ImageMagick (`sudo apt install imagemagick`) nebo Pillow
- umístění vlevo, vpravo, na střed nebo s odsazením zleva; ohraničení a pozadí obrázku i textového rámečku
- obrázek širší než text nebo vyšší než strana se zmenší
- oříznutí obrázku (**Vlastnosti → Oříznout**)
- otočení o libovolný úhel a převrácení; velikost je stejná jako ve Writeru, jen když se otočený obrázek nevejde, zmenší se
- poškozený obrázek převod nezastaví: v PDF je místo něj rámeček a hlášení ukáže, kde je
- velmi malý obrázek (pod 1 mm) se vysází a hlášení na něj upozorní, protože může být v dokumentu omylem
- obrázek, který se nevejde na stránku, se přesune na začátek další a mezeru vyplní text; pořadí obrázků zůstává. V textu proto odkazujte „viz obrázek 2“, ne „na následujícím obrázku“
  - platí pro obrázky s popiskem i pro samostatné obrázky bez popisku vyšší než 3 cm; menší (vzorce, ikony) a tabulky zůstávají na svém místě
  - popisek zůstává vždy u obrázku, pod ním i nad ním. Nejlepší je **Vložit popisek**; ručně psaný popisek se pozná podle začátku „Obrázek 1:“, „Obr. 1 –“, „Graf 2.“ apod., pod obrázkem i podle stylu, který má v názvu Popisek, Titulek nebo Caption (nejvýš 400 znaků)
  - obrázek hned pod nadpisem, za kterým nenásleduje text (ale další nadpis, zalomení strany, tabulka nebo konec), jde na další stranu i s nadpisem; nadpis nezůstane dole sám
  - strana, na které jsou jen přesunuté obrázky, začíná nahoře
  - na místě zůstává také obrázek ukotvený v odstavci, který obsahuje i text, a obrázky na titulní straně
  - v nastavení `presouvat_obrazky = popisek` přesouvá jen obrázky s popiskem, `ne` žádné
- kresby a tvary z Writeru, grafy a vzorce z editoru Math jako vektorové obrázky, viz [Kresby a grafy](#kresby-a-grafy)
- text obtéká obrázky a rámečky, viz [Obtékání](#obtékání)
- obrázky vložené těsně za sebou v jednom odstavci se skládají do řádků jako ve Writeru
- obrázky vedle sebe: v tabulce o dvou sloupcích, nebo dva obrázky s popisky ukotvené **Jako znak** v jednom odstavci; přesouvají se společně

### Obtékání
Text obtéká obrázek nebo rámeček, když je to tak nastavené ve Writeru (**Vlastnosti → Obtékat**) a objekt je ukotvený **K odstavci** nebo **Ke znaku**.

- obtékají odstavce, nadpisy, seznamy i výpisy kódu, i několik za sebou
- objekt stojí u levého nebo pravého okraje; malé odsazení od okraje se srovná
- když se objekt na stranu nevejde, počká na další a mezitím pokračuje text; může tak stát o odstavec dál než ve Writeru
- **tabulka:** Writer samotnou tabulku obtékat neumí. Vložte ji do rámečku (**Vložit → Rámec**) a obtékání nastavte rámečku
- neobtéká se objekt uprostřed řádku textu, objekt tak široký, že by vedle něj zbylo méně než čtvrtina šířky, a objekt v tabulce nebo ve sloupcích; stojí pak samostatně
- vedle objektu nemůže stát další tabulka, samostatný obrázek ani orámovaný odstavec, začnou až pod ním
- vypnutí: v nastavení `obtekani = ne`

### Kresby a grafy
Při převodu **tlačítkem** uloží WriSet kresby, grafy a vzorce z editoru Math jako vektorové obrázky. V PDF tak vypadají stejně jako ve Writeru.

- volné tvary, které leží vedle sebe nebo nejvýš 3 mm od sebe, tvoří jednu kresbu a zachovají si vzájemnou polohu. Jistější je spojit je ve Writeru do skupiny (označit, pravé tlačítko, **Seskupit**)
- kresba stojí v PDF na vlastním místě pod textem svého odstavce, nepřekrývá text ani obrázky; tvar ukotvený **Jako znak** zůstane v řádku
- obdélník s textem delším než 150 znaků a tvar s vloženým textovým rámečkem se vysází jako rámeček s textem
- při spuštění z terminálu kresby převést nejde, zbude z nich text nebo hlášení

### Vzorce a kód LaTeX
- vzorce ve větě, nadpisu, tabulce, seznamu i poznámce, samostatné a číslované rovnice, odkazy na ně
- vlastní příkazy a balíky, schémata, chemické rovnice a jakýkoli jiný kód LaTeXu
- návod s příklady: [Matematika a kód LaTeX ve Writeru](#matematika-a-kód-latex-ve-writeru)

## Matematika a kód LaTeX ve Writeru

Vzorce a kód LaTeXu se píší přímo do dokumentu jako obyčejný text. Že jde o LaTeX, pozná WriSet **jen podle stylu**: na samotných znacích `$` nebo `\` nezáleží. Ve Writeru je proto vidět zdrojový kód, hotový vzorec až v PDF.

| Styl | Druh stylu | K čemu |
|---|---|---|
| **LaTeX** | znakový | kousek kódu uvnitř věty, nadpisu, buňky tabulky, položky seznamu, poznámky pod čarou |
| **LaTeX** | odstavcový | celý odstavec je kód: samostatná rovnice, schéma, tabulka |
| **LaTeX preambule** | odstavcový | balíky a vlastní příkazy pro celý dokument; v PDF se nezobrazí (platí i anglický název **LaTeX preamble**) |

### Vložení zkopírovaného kódu

1. Zkopírujte kód, třeba z Overleafu, webu nebo chatu (**Ctrl+C**).
2. Umístěte kurzor tam, kam má přijít.
3. Zvolte **Nástroje → Přídavky → WriSet: vložit kód LaTeX ze schránky**.

Kód se vloží jako čistý text a hned má styl LaTeX. Jeden řádek vložený do věty zůstane v ní, víc řádků nebo samostatná rovnice (`\[`, `\begin`) přijde do vlastních odstavců. Vložení vrátíte jedním **Ctrl+Z**.

### Vzorec uvnitř věty

1. Umístěte kurzor tam, kde má vzorec být.
2. Klikněte na zelené **Σ** (nebo **Nástroje → Přídavky → WriSet: vložit kód LaTeX**).
3. Do okna napište vzorec mezi dva znaky `$`, například `$U = R \cdot I$`, a potvrďte.

Vložený kód má styl LaTeX a za ním se píše dál normálně. Druhá možnost: napište kód rovnou do textu, označte ho i se znaky `$` a klikněte na **Σ**. Označený text jen dostane styl. Opravuje se přímo v textu jako cokoli jiného.

| Napíšete | Význam |
|---|---|
| `$U = R \cdot I$` | součin s tečkou |
| `$I = 1,5$` | desetinná čárka bez mezery; výčet pište s mezerou: `$1, 2, 3$` |
| `$x_1$`, `$x_{max}$` | dolní index; víc znaků patří do `{ }` |
| `$x^2$`, `$10^{-3}$` | horní index |
| `$\frac{a}{b}$`, `$\sqrt{2}$` | zlomek, odmocnina |
| `$\alpha$, $\varphi$, $\Omega$` | řecká písmena |
| `$\le$, $\ge$, $\neq$, $\approx$, $\pm$` | ≤ ≥ ≠ ≈ ± |
| `$P_{\mathrm{ztr}}$` | stojaté písmo v indexu |
| `$t \text{ je čas v sekundách}$` | běžný text uvnitř vzorce |

### Samostatná rovnice

1. Napište kód do vlastního odstavce, i na více řádků.
2. Nechte v něm kurzor, u více odstavců je označte.
3. Zvolte **Nástroje → Přídavky → WriSet: odstavec je kód LaTeX**.

Rovnice bez čísla:

```latex
\[ P = U \cdot I \cdot \cos\varphi \]
```

Číslovaná rovnice s jménem, na které se dá odkázat:

```latex
\begin{equation}
  Z = \sqrt{R^2 + \left(\omega L - \frac{1}{\omega C}\right)^2}
  \label{eq:impedance}
\end{equation}
```

V textu pak napište ve znakovém stylu LaTeX `\eqref{eq:impedance}` pro číslo v závorkách nebo `\pageref{eq:impedance}` pro číslo strany. Křížové odkazy Writeru na rovnice nefungují.

Více řádků zarovnaných podle rovnítka (`&` je místo zarovnání, `\\` konec řádku):

```latex
\begin{align}
  f_0 &= \frac{1}{2\pi\sqrt{LC}} \\
  Q   &= \frac{\omega_0 L}{R}
\end{align}
```

S hvězdičkou (`align*`, `equation*`) se řádky nečíslují. Rozhodování a matice:

```latex
\[ |x| = \begin{cases} x & x \ge 0 \\ -x & x < 0 \end{cases}
   \qquad \mathbf{A} = \begin{pmatrix} 1 & 0 \\ 0 & 1 \end{pmatrix} \]
```

- Sousední odstavce stylu LaTeX tvoří jeden kód. Je jedno, jestli řádky oddělíte klávesou Enter, nebo Shift+Enter; prázdné řádky uvnitř rovnice nevadí.
- Mezi dvě samostatné rovnice není potřeba vkládat nic dalšího.

### Balíky a vlastní příkazy

Založte odstavcový styl přesně s názvem **LaTeX preambule** (F11, pravé tlačítko, Nový), nebo použijte [vzorovou šablonu](#vzorová-šablona), kde už je. Odstavce s tímto stylem mohou být kdekoli, nejpřehlednější je mít je na začátku:

```latex
\usepackage[locale=DE]{siunitx}
\usepackage[version=4]{mhchem}
\newcommand{\ohm}{\,\mathrm{\Omega}}
\newcommand{\jed}[1]{\,\mathrm{#1}}
```

V textu pak ve stylu LaTeX stačí:

| Napíšete | Potřebuje | V PDF |
|---|---|---|
| `$R = 230\ohm$` | vlastní příkaz `\ohm` | R = 230 Ω |
| `$I = 1,5\jed{A}$` | vlastní příkaz `\jed` | I = 1,5 A |
| `\qty{4,7}{\kilo\ohm}` | `siunitx` | 4,7 kΩ |
| `\ce{H2SO4 + 2 NaOH -> Na2SO4 + 2 H2O}` | `mhchem` | chemická rovnice |

- `amsmath`, `amssymb`, `amsfonts`, `xcolor` a `graphicx` načítat nemusíte.
- Když balík chybí, WriSet ho jmenuje a poradí příkaz k instalaci. `siunitx` a `mhchem` jsou v balíčku `texlive-science`, `circuitikz` v `texlive-pictures`.

### Schéma, tabulka, sloupce

Odstavec LaTeX není jen pro matematiku. Schéma (v preambuli `\usepackage{circuitikz}`):

```latex
\begin{center}
\begin{circuitikz}
  \draw (0,0) to[V, v=$U$] (0,2) to[R, l=$R$] (3,2) to[L, l=$L$] (3,0) -- (0,0);
\end{circuitikz}
\end{center}
```

Kód může obalit i běžné odstavce Writeru. Dva sloupce (v preambuli `\usepackage{multicol}`):

1. odstavec ve stylu LaTeX: `\begin{multicols}{2}`
2. běžné odstavce Writeru
3. odstavec ve stylu LaTeX: `\end{multicols}`

Hodí se i jednotlivé příkazy, například `\newpage` (nová strana) nebo `\vspace{1cm}` (svislá mezera).

### Na co si dát pozor

- **Zkopírovaný kód vkládejte příkazem WriSet: vložit kód LaTeX ze schránky.** Ctrl+V vloží z webu, chatu nebo Wordu i formátování a odstavec tím přijde o styl LaTeX. Stejně poslouží Ctrl+Alt+Shift+V (vložit neformátovaný text) v odstavci, který už styl LaTeX má. Kód vložený přes Ctrl+V opravíte tak, že ho označíte a zvolíte **WriSet: odstavec je kód LaTeX**.
- **Neviditelné znaky nevadí.** Zvláštní mezery, značky směru textu, slitky (ﬁ) a podobné znaky, které přijdou s textem z webu nebo PDF, WriSet z kódu odstraní nebo nahradí.
- **Z celého souboru .tex** vložte jen část mezi `\begin{document}` a `\end{document}`. `\usepackage` a vlastní příkazy patří do odstavce **LaTeX preambule**; používá-li text `\maketitle`, také `\title`, `\author` a `\date`.
- **Automatické opravy nevadí.** Uvozovky, pomlčky, tři tečky nebo ½, které Writer v kódu změnil, vrátí WriSet zpět.
- **Znaky `% # & _` jsou v kódu příkazy.** Mají-li se vytisknout, pište `\%`, `\#`, `\&`, `\_`. V běžném textu Writeru je pište normálně.
- **Formátování Writeru v kódu nic nedělá.** Tučně, barvu a velikost pište v LaTeXu (`\mathbf{A}`, `\textcolor{red}{x}`).
- **Styl nesmí přesahovat do okolí.** Když se za vzorcem píše dál kódem, zrušte ho ve Stylech (F11, Znakové styly) položkou *Bez znakového stylu*.
- **Vzorce z editoru Math** (Vložit → Objekt → Vzorec) se převedou jako obrázek, písmem z Writeru. Hezčí a číslované rovnice dá styl LaTeX.
- **Soubory vedle dokumentu kód nevidí.** V `\input` nebo `\includegraphics` uveďte celou cestu, obrázek je jednodušší vložit ve Writeru.
- `\documentclass`, `\begin{document}` a `\end{document}` do kódu nepatří, WriSet na ně upozorní.
- Písmo vzorců se vybere podle textu, například Libertinus Math k Libertinus Serif, jinak Latin Modern Math.
- Kód z cizích dokumentů si před převodem prohlédněte, TeX ho opravdu spustí.

### Když je v kódu chyba

PDF nevznikne a WriSet ukáže kód s chybou, kapitolu a stranu, kde je, a důvod:

| Hlášení | Co opravit |
|---|---|
| chybí uzavírací závorka } | každá `{` potřebuje `}` |
| znak $ nemá svůj protějšek | vzorec začíná i končí znakem `$`; zkontrolujte, zda mají styl LaTeX oba |
| nesouhlasí počet \left a \right | patří vždy do dvojice; neviditelná závorka je `\right.` |
| neznámý příkaz \… | překlep, nebo chybí balík či vlastní příkaz v preambuli |
| ?? místo čísla rovnice (PDF vznikne) | `\eqref` odkazuje na jméno, které v žádném `\label` není |
| sazba se zasekla | nekonečná smyčka v kódu |

Když chybu nemůžete najít, dejte části kódu dočasně jiný styl a převod zopakujte.

## Citace a seznam literatury

Zdroje a seznam se formátují podle **ČSN ISO 690**.

1. Umístěte kurzor za větu a zvolte **WriSet: vložit citaci**.
2. Vyberte zdroj. Nový založíte tlačítkem **Nový zdroj…**, hotové načtete ze souboru BibTeXu tlačítkem **Načíst .bib…** (export ze Zotera, JabRefu nebo citace.com). Soubor si WriSet zapamatuje. Více zdrojů najednou vyberete s klávesou Ctrl.
3. Můžete doplnit strany a zvolit vzhled citací. Klikněte na **Vložit**.
4. Na konci práce umístěte kurzor tam, kam má přijít seznam, a zvolte **WriSet: seznam literatury**.

| Vzhled | V textu | Seznam |
|---|---|---|
| čísla | [1], se stranou [1, s. 12] | v pořadí citování |
| autor a rok | (Novák, 2020), se stranou (Novák, 2020, s. 12) | podle abecedy; stejný autor a rok se rozliší písmeny 2020a, 2020b |

- Vzhled platí pro celý dokument a dá se kdykoli přepnout v obou oknech. Volba `citace` v [nastavení](#nastavení) ho může pro PDF změnit.
- **Autoři** mají zvlášť příjmení a jméno, další řádek přidá tlačítko **Další autor**. Organizaci napište celou do prvního pole a jméno nechte prázdné. V seznamu je velkými písmeny příjmení (NOVÁK, Jan) nebo celá organizace. Od čtyř autorů se uvede první a et al.
- Strany se ve Writeru zapisují za citaci: [1], s. 12. Do závorky je WriSet přesune v PDF, stejně jako spojí citace těsně za sebou: [1][2] → [1, 2].
- Údaje jsou uložené v dokumentu jako běžné citace Writeru, soubor `.bib` ani WriSet k jeho otevření nejsou potřeba. Zdroj, který už nikde v textu necitujete, v dokumentu nezůstane.
- Seznam je zamčený oddíl `WriSet-literatura`, protože se při každé změně sestaví znovu. Údaje opravujte v okně citací tlačítkem **Upravit…**, vzhled stylem odstavce **Literatura**. Po smazání nebo přesunutí citace seznam aktualizujte; v PDF je správně vždy.
- Jazyk výrazů (s., vyd., Dostupné z) se řídí jazykem dokumentu: čeština, slovenština, jinak angličtina.
- Citace a seznam vložené přímo Writerem (**Vložit → Obsah a rejstřík**) zůstanou v PDF tak, jak jsou.

## Co WriSet upraví sám

Tyto úpravy se projeví jen v PDF:

- nezlomitelná mezera mezi číslem a jednotkou; v českém a slovenském textu také po k, s, v, z, o, u, a, i, v datech a za zkratkami jako např. nebo č. Rozhoduje jazyk nastavený textu ve Writeru
- vícenásobné mezery nahradí jednou (kromě kódu)
- odstavec, kde jsou skoro všechny mezery nezlomitelné, převede na běžné mezery
- vynechá prázdné odstavce (kromě kódu) a prázdné nadpisy
- rozloží mezery v celém odstavci a dělí slova podle jazyka dokumentu; když pravidla pro něj chybí, WriSet poradí, který balíček nainstalovat

## Co WriSet neumí

### Vynechá
| Co | Upozorní? | Co s tím |
|---|---|---|
| vzorce z editoru Math, grafy a kresby při spuštění **z terminálu** | ano, v PDF je rámeček OBJEKT nebo jen text | převeďte dokument tlačítkem |
| obrázky WMF, EMF a další formáty | ano, v PDF je rámeček | převeďte je na PNG nebo SVG |
| obrázky, které jsou jen odkazem na soubor | ano, v PDF je rámeček | vložte je přímo do dokumentu |
| znaky, které nemá žádné dostupné písmo | ano | změňte písmo |
| ohraničení odstavce v seznamu | ano | |
| komentáře | ne, je to záměr | |
| skrytý text, pole, odstavce a oddíly | ano, vypíše je | v PDF nejsou, ani se nedají vyhledat; čísla kapitol a položek po nich navazují bez mezery |

### Vysází jinak než Writer
| Co | Výsledek | Upozorní? |
|---|---|---|
| sloupce v tabulce, v rámečku nebo uvnitř jiných sloupců | jeden sloupec | ano |
| koncové poznámky | poznámky pod čarou | ano |
| textové rámečky | v místě, kde jsou ukotvené; delší než strana jako běžný text | ano |
| dvojité a prostorové ohraničení odstavce | jednoduchá čára | ano |
| seznam literatury vložený Writerem a uživatelský rejstřík | obyčejný text, čísla stran se nepřepočítají | ano |
| sledované změny | jako přijaté | ano |
| obtékání z obou stran, podle obrysu a obrázek za textem | z jedné strany, nebo samostatně | ne |
| tabulátor v odstavci, který se před ním zalomil, a v odstavci na střed nebo vpravo | pevná mezera | ne |
| kresba ležící přes text nebo přes obrázek | samostatně | jen u obrázku |
| jiné písmo uvnitř odstavce | písmo odstavce (kromě neproporcionálního) | ne |
| jednotlivý nadpis s jinými mezerami nebo ohraničením, než má jeho úroveň | nejčastější styl té úrovně | jen u ohraničení |
| obsah | vlastní vzhled, ne podle stylů Obsah 1–5 | ne |
| otočený text | běžný text | ne |

Zalomení řádků a stránek se od Writeru vždy trochu liší.

## Hlášení po převodu

WriSet po sazbě zkontroluje každou hotovou stranu: jestli je v PDF každý odstavec z dokumentu a jestli nic nepřesahuje přes okraj. Co je vyšší než strana, nejdřív sám rozdělí nebo zmenší a vysází znovu.

U každého hlášení je místo ve zdrojovém dokumentu, například:

```
Kresbu z Writeru neumím převést, v PDF chybí (nahraďte ji obrázkem SVG):
     • čára 70 × 0 mm, „Tvar1“ – strana 3, kapitola „Zapojení motoru“, u textu „Schéma svorkovnice…“
```

- **Strana** je strana ve Writeru, ne v PDF (ta je vždy označená „v PDF strana“). Bere se ze zalomení, které Writer uložil do souboru; u jednostránkového dokumentu se neuvádí. Číslo řádku Writer neukládá, místo něj je tu začátek nejbližšího textu.
- **Kresbu najdete podle jména:** otevřete Navigátor (F5), rozbalte Objekty kresby a na jméno dvakrát klikněte. Tak se dají najít i kresby, které nejsou vidět, třeba čára nulové délky nebo tvar bez výplně.

Výpis je rozdělený podle závažnosti:

- **Chybí v PDF nebo nefunguje**: něco z dokumentu v PDF není nebo odkaz nikam nevede; opravte to jako první
- **Zkontrolujte**: podívejte se, jestli výsledek vypadá, jak má
- **Jen pro informaci**: co WriSet udělal jinak, obvykle není potřeba nic dělat

Okno jde zvětšit a velikost si pamatuje. Tlačítko **Kopírovat výpis** ho vloží do schránky. Nejčastější body:

| Hlášení | Co s ním |
|---|---|
| **Text se nepodařilo převést a v PDF chybí** | hlášení ukazuje začátek chybějícího textu; najděte ho v dokumentu, často je uvnitř kódu LaTeX |
| **POZOR, část obsahu je mimo stránku a není vidět** | totéž, hlášení uvádí stranu a začátek textu |
| Obsah se nevešel na stranu, přesahuje přes její spodní okraj | text je vidět, ale zasahuje do zápatí; rozdělte odstavec nebo zmenšete obrázek |
| Obrázek vyšší než strana jsem zmenšil | zmenšete ho ve Writeru, nebo nechte být |
| Textový rámeček delší než strana jsem vysázel jako běžný text | rozdělte ho na dva |
| Kresba u obrázku stojí v PDF samostatně, ne přes obrázek | spojte kresbu s obrázkem v jeden obrázek, například v Draw |
| Kresbu z Writeru neumím převést, v PDF chybí | najděte ji v Navigátoru (F5); nepotřebnou smažte, jinou nahraďte obrázkem SVG |
| Z kresleného tvaru jsem převzal jen text | zkontrolujte, zda kresba není potřeba |
| Chybí pravidla dělení slov pro cizí jazyk | nainstalujte uvedený balíček; do té doby se slova v tom jazyce nedělí |
| Písmo není nainstalované, použil jsem náhradní | nainstalujte písmo nebo změňte styl |
| Znak chybí v písmu a v PDF nebude vidět | nahraďte znak nebo změňte písmo |
| Některý řádek nebo tabulka přesahuje okraj o … mm | najděte dlouhé slovo nebo široký obrázek |
| Obrázek je menší než 1 mm | vysází se; pokud je v dokumentu omylem, smažte ho |
| Vynechal jsem prázdný nadpis | smažte ho ve Writeru, jinak se liší číslování |
| Nadpis na konci tabulky nemá žádný obsah | doplňte obsah, nebo nadpis smažte |
| Odkaz uvnitř dokumentu nemá cíl | cíl byl smazaný nebo přejmenovaný; odkaz ve Writeru opravte nebo odstraňte |
| Obrázek je poškozený / Obrázek SVG se nepodařilo převést / Obrázek SVG je po převodu prázdný | vložte ho do dokumentu znovu |
| Obrázky SVG, kresby, grafy a vzorce z editoru Math v PDF chybí, není čím je převést | nainstalujte program na převod SVG (v Linuxu `librsvg2-bin`, ve Windows Inkscape) a převeďte dokument znovu |
| Vložený kód nemá styl LaTeX | označte ho a zvolte **WriSet: odstavec je kód LaTeX** |
| V souboru nastavení wriset.ini je chyba | překlep opravte, zatím platí výchozí hodnota |
| Nadpis má jiné ohraničení než ostatní téže úrovně | nastavte ohraničení ve stylu nadpisu |

## Nastavení

Nastavení otevřete přes **Nástroje → Přídavky → WriSet: nastavení**. V okně vyberte hodnoty a klikněte na **Uložit**. Písmo, velikost, řádkování a barvu můžete i napsat. Tlačítko **Výchozí hodnoty** vrátí původní nastavení. Změny platí od dalšího převodu. Uložené jsou v souboru `~/.config/wriset/wriset.ini` (ve Windows `%APPDATA%\wriset\wriset.ini`), který můžete upravit i v textovém editoru. V něm mají volby tyto názvy:

| Volba | Výchozí | Možnosti |
|---|---|---|
| `pismo` | `dokument` | podle Writeru, nebo název písma, například `LM Roman 10` |
| `pismo_nadpisu` | `dokument` | totéž pro nadpisy |
| `pismo_tabulek` | `dokument` | totéž pro tabulky |
| `velikost` | `dokument` | velikost základního textu v bodech, ostatní se přepočítají |
| `radkovani` | `1.05` | `1.0` těsnější, `1.1` volnější; řádkování ze stylu se tímto číslem násobí |
| `deleni_slov` | `ano` | `ano`: v běžném textu vždy, i když ho styl ve Writeru vypíná; `dokument`: jen kde ho styl zapíná (**Odstavec → Tok textu → Dělení slov**). Text na střed a vpravo a rejstřík se vždy řídí stylem |
| `odstavce` | `dokument` | `odsazeni` (jako v knize) nebo `mezera` (vždy s mezerou) |
| `nezlomitelne_mezery` | `ano` | `ne` je nebude doplňovat |
| `presouvat_obrazky` | `ano` | `popisek`: přesouvat jen obrázky s popiskem; `ne`: všechny zůstanou přesně na svém místě |
| `obtekani` | `ano` | `ne`: obrázky a rámečky budou vždy samostatně |
| `barva_odkazu` | `1F3A93` | barva v zápisu HTML (`1F3A93` i `#1F3A93`), nebo `ne` |
| `citace` | `dokument` | `cislo`: [1]; `autor`: (Novák, 2020); `dokument`: jak jsou zvolené v dokumentu |
| `ulozit_tex` | `ne` | `ano` uloží i složku `název-sazba-latex` pro [ruční úpravu](#ruční-úprava-v-latexu) |

Volbu, která v souboru chybí, můžete dopsat. V anglickém prostředí má nový soubor anglické názvy (`font`, `line_spacing`…, hodnoty `yes`/`no`); české i anglické platí vždy, ať je LibreOffice v kterémkoli jazyce. Na překlep WriSet upozorní a použije výchozí hodnotu. Vzhled jako z LaTeXu nastavíte takto:

```ini
[wriset]
pismo = LM Roman 10
odstavce = odsazeni
```

## Vzorová šablona

Základní šablony jsou dvě a mají stejné styly:

- `WriSet-šablona.ott`: ukázka všech stylů a funkcí na 11 stranách, s titulní stranou, obsahem, seznamem obrázků a tabulek a rejstříkem
- `WriSet-prázdná.ott`: titulní strana, obsah a první kapitola, rovnou na psaní

Otevřete ji dvojklikem, vznikne nový dokument. Aby byla v nabídce, uložte ji přes **Soubor → Šablony → Uložit jako šablonu…**. Ukázkový text smažte, styly zůstanou.

Všechny čtyři šablony jsou i anglicky, s anglickými názvy stylů a ukázkami: `WriSet-sample.ott`, `WriSet-blank.ott`, `WriSet-article-en.ott` a `WriSet-book-en.ott`.

### Šablony ve stylu LaTeXu
Vzhled tříd LaTeXu, 11 bodů, papír A4, písmo Latin Modern (`sudo apt install fonts-lmodern`, potřebuje ho i Writer):

| Šablona | Podle třídy | Vzhled |
|---|---|---|
| `WriSet-article.ott` | `article` | název, autor a abstrakt na první straně, bez záhlaví, číslo strany dole uprostřed |
| `WriSet-book.ott` | `book` | titulní strana, obsah, „Kapitola 1“ nad názvem, každá kapitola začíná na pravé straně, zrcadlové okraje, v záhlaví vlevo název kapitoly a vpravo název oddílu |

- Navíc mají styly **Odstavec bez odsazení** (první odstavec pod nadpisem, nastaví se sám) a **Položka seznamu**, článek také **Nadpis abstraktu** a **Abstrakt**, kniha styl stránky **Začátek kapitoly**.
- Číslo nad názvem kapitoly nastavíte i ve vlastním dokumentu: **Nástroje → Číslování nadpisů → Umístění → Číslování následuje: Nový řádek**. Slovo „Kapitola“ je v poli **Před**.
- Okraje jsou široké jako v LaTeXu. Změníte je ve stylu stránky **Výchozí styl stránky**, u knihy také v **Začátek kapitoly**. Potom upravte i zarážku ve stylu **Záhlaví**.

### Přehled stylů
| Druh | Styly |
|---|---|
| odstavce | Název, Podtitul, Autor, Tělo textu, Odsazení prvního řádku, Odstavec s iniciálou, Text na střed, Text vpravo, Citace, Anglický text, Literatura |
| nadpisy | Nadpis 1–5, Nadpis bez čísla |
| rámečky a kód | Poznámka, Upozornění, Tmavý rámeček, Orámovaný odstavec, Předformátovaný text |
| formuláře | Formulář, Ceník, Podpisová čára |
| obrázky a tabulky | Obrázek na střed, Obrázek (popisek), Tabulka (popisek), Nadpis tabulky, Nadpis tabulky tmavý, Obsah tabulky, Text tabulky vpravo, Poznámka k tabulce |
| kód LaTeX | LaTeX (odstavcový i znakový), LaTeX preambule |
| znaky | Silné zdůraznění, Zdůraznění, Zdrojový text, Zvýraznění, Zvýraznění tmavé, Barevně, Kapitálky, Prostrkaně, Podtržení, Dvojité podtržení, Přeškrtnutí, Horní index, Dolní index, Anglicky |
| seznamy | Odrážky, Čísla, Písmena, Římská čísla |
| rámce | Obrázek vlevo, Obrázek vpravo, Rámeček vpravo (text je obtéká) |
| stránky | První stránka, Výchozí styl stránky, **Na šířku**, Dva sloupce |

Strana na šířku má vlastní styl záhlaví **Záhlaví na šířku**. Zarážka v něm je na 257 mm, takže název kapitoly končí u pravého okraje. Ve vlastním dokumentu změňte zarážku podobně, jinak zůstane tam, kde je na výšku.

## Instalace

### Co je potřeba
- Linux, nebo [Windows](#windows)
- LibreOffice 7.0 nebo novější, ve Windows 7.1
- Python 3.8 nebo novější (ve Windows je součástí LibreOffice)
- TeX Live nebo MiKTeX s LuaLaTeXem

Pro Debian, Ubuntu a Mint nainstaluje vše tento příkaz:

```bash
sudo apt install python3 texlive-luatex texlive-latex-recommended texlive-latex-extra texlive-plain-generic texlive-lang-czechslovak librsvg2-bin fonts-lmodern fonts-dejavu-core
```

| Balíček | Účel |
|---|---|
| `texlive-luatex` | program LuaLaTeX, který tvoří PDF |
| `texlive-latex-recommended` | písma, barvy, vyrovnání řádků |
| `texlive-latex-extra` | nadpisy, seznamy, tabulky, rámečky, odkazy |
| `texlive-lang-czechslovak` | české a slovenské dělení slov |
| `texlive-plain-generic` | přeškrtnutý text |
| `librsvg2-bin` | převod obrázků SVG, kreseb, grafů a vzorců z editoru Math (místo něj stačí i Inkscape); zbytek dokumentu se vysází i bez něj |
| `fonts-lmodern` | písmo Latin Modern, poslední náhrada za chybějící písma |
| `fonts-dejavu-core` | náhradní znaky |

Pokud máte MiKTeX nebo TeX Live přímo z tug.org, balíčky `texlive-…` přes `apt` neinstalujte. Ostatní potřebujete.

### Windows
1. Nainstalujte LaTeX a převod obrázků SVG. V příkazovém řádku:

   ```
   winget install MiKTeX.MiKTeX
   winget install Inkscape.Inkscape
   ```

   Nebo je stáhněte z [miktex.org](https://miktex.org/download) a [inkscape.org](https://inkscape.org/release/). Místo MiKTeXu stačí i TeX Live.
2. V programu **MiKTeX Console** nainstalujte aktualizace (**Updates**) a v **Settings** zvolte, že se chybějící balíčky mají instalovat vždy (**Always**).
3. Nainstalujte doplněk podle dalšího odstavce a spusťte **WriSet: zkontrolovat instalaci**. Vypíše příkaz pro balíčky, které ještě chybí.

Python instalovat nemusíte, WriSet použije ten z LibreOffice. Písma Liberation a DejaVu se nainstalují spolu s LibreOffice. Inkscape je potřeba jen pro obrázky SVG, kresby, grafy a vzorce z editoru Math. Bez něj WriSet vysází všechno ostatní a napíše, které obrázky v PDF chybí. Nesmí být z Microsoft Storu, tu verzi Windows jiným programům spustit nedovolí; může ale zůstat vedle té z inkscape.org. První převod může trvat i několik minut, LaTeX při něm prochází nainstalovaná písma.

### Doplněk
1. **Nástroje → Rozšíření… → Přidat**, vyberte `WriSet.oxt`. Starší verze se nahradí.
2. Restartujte LibreOffice.
3. Spusťte **WriSet: zkontrolovat instalaci**.

### Přechod z WriTeXu
WriSet je nový název doplňku WriTeX (verze 1.2 až 3.10).

- `WriSet.oxt` nainstalujte stejně jako aktualizaci, WriTeX se tím nahradí. Odebírat ho předem nemusíte.
- Nastavení a velikost okna se převezmou při prvním převodu do složky `~/.config/wriset`. Původní složka `~/.config/writex` zůstane, můžete ji smazat.
- **Vlastní lištu a klávesové zkratky** je potřeba nastavit znovu, protože ukazují na makra pod starým názvem. Na vlastní liště stará tlačítka odeberte a přidejte je z **Moje makra → WriSet → WriSet**, viz níže.
- Dokumenty není potřeba měnit, styly **LaTeX** a **LaTeX preambule** se jmenují stejně.

### Vlastní lišta s ikonami a textem

Instalace přidá lištu se třemi ikonami bez textu. Lištu se třemi tlačítky a popisky si vytvoříte takto (jednou, platí pro všechny dokumenty):

1. Otevřete **Nástroje → Přizpůsobit…**, kartu **Nástrojové lišty**.
2. Vpravo nahoře u pole **Cíl** klikněte na tlačítko **☰** (nabídka s ozubeným kolem) a zvolte **Přidat…**. Lištu pojmenujte, třeba `WriSet`, a potvrďte.
3. Vlevo v poli **Kategorie** vyberte úplně dole **Makra**. V seznamu pod ním rozbalte **Moje makra → WriSet → WriSet**.
4. Označte makro a šipkou doprava ho přidejte na lištu. Postupně přidejte:

   | Makro | Co dělá | Příklad popisku |
   |---|---|---|
   | `Vysazet` | vysází dokument do PDF | WriSet |
   | `VlozLatex` | vloží kód do textu | InLineLaTeX |
   | `VlozSchranku` | vloží zkopírovaný kód LaTeX | PasteLaTeX |
   | `OdstavecLatex` | odstavec je kód LaTeX | ParagraphLatex |
   | `Nastaveni` | otevře nastavení (nepovinné) | Nastavení |

   Ostatní makra v seznamu jsou pomocná, na lištu nepatří.
5. Popisek změníte tak, že tlačítko vpravo označíte a zvolíte **Změnit → Přejmenovat…**. Pořadí mění šipky úplně vpravo.
6. Znovu klikněte na **☰** a zvolte **Ikona a text**. Potvrďte **OK**.

Ikony se přiřadí samy. Kdyby některá chyběla, vyberte ji přes **Změnit → Změnit ikonu…**. Původní lištu vypnete v **Zobrazit → Nástrojové lišty**, jmenuje se **Přídavek** a číslo. Lištu vytvořenou takto aktualizace WriSetu nesmaže.

### Ikony v nabídce (Linux)

Ikony na liště jsou vidět vždy. V nabídce **Nástroje → Přídavky** je LibreOffice v Linuxu obvykle neukazuje, stejně jako v ostatních nabídkách, protože se řídí prostředím systému. Zapnete je takto:

1. **Nástroje → Možnosti → LibreOffice → Pokročilé → Otevřít expertní nastavení**.
2. Vyhledejte `IconsInMen`. Hodnotu `IsSystemIconsInMenus` změňte na *false* a `ShowIconsInMenues` na *true*.
3. Potvrďte a restartujte LibreOffice.

### Písma
Chybějící písmo se nahradí písmem Libertinus Serif, a pokud není ani to, písmem Latin Modern. U neproporcionálního písma je náhradou Latin Modern Mono.

## Ruční úprava v LaTeXu

Když WriSet něco nevysází podle vašich představ, můžete upravit přímo zdrojový soubor:

1. V nastavení zapněte `ulozit_tex = ano` a dokument převeďte.
2. Vedle PDF vznikne složka `název-sazba-latex`. Upravujte v ní jen `dokument.tex`.
3. V té složce spusťte dvakrát až třikrát `lualatex dokument.tex`. Výsledkem je `dokument.pdf`.

Každý styl odstavce z Writeru je v souboru jedno prostředí. Jeho vzhled je nastavený jednou, v oddílu **STYLY ODSTAVCŮ**:

```latex
\sazbastyl{PredformatovanyText}{velikost=9/10.98, pismo=\pismoA, zarovnani=vlevo, zleva=6mm}
```

Změna na tomto místě platí pro všechny odstavce stylu. Odchylku jednoho odstavce napište do hranaté závorky:

```latex
\begin{Popisek}[zarovnani=stred, barva=C00000]
Obrázek 1: Zapojení
\end{Popisek}
```

- Prázdný řádek uvnitř prostředí začíná další odstavec téhož stylu. Základní text prostředí nemá.
- Význam všech vlastností i popisu tabulek je vysvětlený v komentářích souboru.
- Odchylka v závorce ukazuje na ruční formátování ve Writeru. Lepší je pro takový odstavec založit vlastní styl.
- Další převod vytvoří `dokument.tex` znovu. Váš upravený soubor přitom zůstane zachovaný jako `dokument-upraveny.tex`.

## Použití z terminálu

Soubory `wriset.py`, `wriset_citace.py`, `wriset.lua`, `wriset-prikazy.tex` a `wriset-en.json` jsou uvnitř `WriSet.oxt` ve složce `python` a musí zůstat vedle sebe. OXT je obyčejný archiv ZIP.

```bash
python3 wriset.py dokument.odt
```

| Volba | Význam |
|---|---|
| `-o vystup.pdf` | jiný název nebo místo PDF |
| `--tex` | uložit i zdrojový kód LaTeXu |
| `--nastaveni soubor.ini` | použít jiné nastavení |
| `--otevrit` | po dokončení PDF otevřít |
| `--kontrola` | zkontrolovat instalaci |
| `--jazyk cs` | jazyk hlášení, `cs` nebo `en`; jinak podle systému |

Ve Windows místo `python3` napište `"C:\Program Files\LibreOffice\program\python.exe"`.

V angličtině se výsledek jmenuje `název-typeset.pdf`, složka se zdrojovým kódem `název-typeset-latex` a v ní `document.tex`.

## Když něco nefunguje

- **Tlačítko není vidět:** zapněte ho v **Zobrazit → Nástrojové lišty**, nebo použijte nabídku Nástroje → Přídavky.
- **První převod trvá dlouho:** LuaLaTeX prochází nainstalovaná písma. Příště bude rychlejší. WriSet si také pamatuje čísla stran, obsah a ve Windows i převedené obrázky SVG, takže opakovaný převod téhož dokumentu trvá zhruba poloviční dobu. Uložené jsou v `~/.cache/wriset` (ve Windows `%LOCALAPPDATA%\wriset`), po měsíci bez použití se smažou a složku můžete kdykoli smazat i sami.
- **Převod skončí chybou:** spusťte kontrolu instalace. Pokud je vše v pořádku, opište text chyby a najděte místo v dokumentu, které ji způsobuje.
- **PDF se liší od Writeru:** projděte hlášení a kapitolu [Co WriSet neumí](#co-wriset-neumí).
- **Písmo se nepoužilo:** název v nastavení musí být stejný jako ve Writeru. Po instalaci písma spusťte `fc-cache -f` (ve Windows `luaotfload-tool --update`).
- **Windows: PDF nejde přepsat:** Adobe Reader otevřený soubor zamyká. WriSet to pozná hned na začátku; zavřete PDF a zvolte **Zkusit znovu**.
- **Windows: převod se nespustil:** Python je volitelná součást LibreOffice. Spusťte jeho instalaci znovu, zvolte **Změnit** a přidejte ho.

## Licence

Copyright © 2026 mirajh. WriSet je svobodný software pod licencí [GNU General Public License](https://www.gnu.org/licenses/gpl-3.0.html), verze 3 nebo novější, bez jakékoli záruky. Licence se netýká vašich dokumentů: PDF vytvořená WriSetem a texty napsané v jeho šablonách jsou vaše.

## Historie verzí

- **4.1** citace a seznam literatury podle ČSN ISO 690, zdroje z formuláře nebo ze souboru `.bib`; WriSet běží i ve Windows; rychlejší opakovaný převod a převod obrázků SVG v Inkscapu; řádky ukončené Shift+Enter jsou v odstavci na střed a doprava správně zarovnané; Shift+Enter zalomí i nadpis, v obsahu a záhlaví je místo něj mezera; nový příkaz vloží kód LaTeX ze schránky bez cizího formátování a neviditelné znaky v kódu už nevadí; v kódu LaTeX fungují seznamy `enumerate` a `itemize` a zápis uvozovek a pomlček ` ``…'' `, `--`; obrázky SVG s chybně zapsaným ořezem nezmizí a prázdný obrázek SVG se ohlásí; bez Inkscapu a `rsvg-convert` se vysází aspoň zbytek dokumentu; otevřené PDF se pozná ještě před převodem; nová ikona WriSetu
- **4.0.1** nastavení se vybírá v přehledném okně; dřív se otevíralo v textovém editoru systému, což někde nefungovalo
- **4.0** doplněk je česky a anglicky podle jazyka LibreOffice; nastavení přijímá i anglické názvy voleb; nezlomitelné mezery po předložkách a v datech jen v českém a slovenském textu; dělení slov u dokumentů ve francouzštině, španělštině, italštině a dalších jazycích; styl s balíky se může jmenovat i LaTeX preamble
- **3.11** nový název WriSet (dříve WriTeX), převod se nemění; nastavení a velikost okna se z WriTeXu převezmou; návod i v angličtině
- **3.10** šablony ve stylu tříd LaTeXu article a book; číslo kapitoly na vlastním řádku („Kapitola 1“ nad názvem); verzálky a skloněné písmo Latin Modern v záhlaví; mezera nad nadpisem Obsah platí i nahoře na straně; odstavec odsazený zleva neztratí odsazení prvního řádku; odstavec svázaný s následujícím zůstane i u seznamu
- **3.9.1** automatická barva písma na středně tmavém pozadí je stejná jako v LibreOffice 25.2 a novějším; s MiKTeXem radí WriSet příkazy pro MiKTeX; poškozený obrázek SVG se ohlásí i s Inkscapem
- **3.9** okno s výsledkem jde zvětšit a posouvat, pamatuje si velikost a výpis jde zkopírovat; hlášení jsou seřazená podle závažnosti a vypíše se až 40 míst místo 5
- **3.8** řádkování nad 100 % už není volnější než ve Writeru; dělení slov v běžném textu je vždy zapnuté (nová volba `deleni_slov`); cizí jazyky se dělí podle vlastních pravidel; slova v nadpisech se nedělí; dlouhá slova v úzkých buňkách se dělí se spojovníkem
- **3.7.1** mezera za seznamem a za výpisem kódu jako ve Writeru: rozhoduje poslední položka seznamu a prázdný řádek na konci (i začátku) výpisu se nezahodí
- **3.7** okno s průběhem a tlačítkem Zrušit; iniciály, prostrkané písmo, druhy podtržení, odsazení nadpisů a záporné odsazení
- **3.6** text ve více sloupcích, v oddílu i na celé straně; otočené a převrácené obrázky
- **3.5** barevné zvýraznění textu; kresby, grafy a vzorce z editoru Math jako vektorové obrázky; tabulátory uvnitř řádku podle zarážek z Writeru; bílé písmo na tmavém pozadí od stejné tmavosti jako ve Writeru
- **3.4** velikost nadpisů zadaná ve Writeru v procentech; vlastní vzhled jednotlivého nadpisu; podtržení, přeškrtnutí, kapitálky a index nastavené stylem odstavce; kapitálky i u písem, která je nemají; malá písmena a velká počáteční; bílé písmo na tmavém pozadí; dlouhá slova se zalomí místo přetečení do sousední buňky; odsazení tabulátorem ve výpisu kódu; římská čísla seznamu zarovnaná vpravo; odkazy na soubory, tabulky, obrázky a oddíly; poškozený obrázek nezastaví převod; chyby v nastavení se hlásí; dokument nejde omylem přepsat výsledným PDF
- **3.3.1** kurzíva, tučné písmo a barva se neztratí ani u stylu, kterým je napsaná většina dokumentu; ručně psaný popisek zůstává u obrázku; nadpis nezůstane na konci strany bez svého obrázku a neoddělí se od své čáry; strana jen s obrázkem začíná nahoře; převádí se oříznutí obrázků; velmi malé obrázky se nemažou, jen se na ně upozorní; mezera mezi obrázkem a popiskem se nezmenšuje o mezeru mezi odstavci
- **3.3** obtékání textu kolem obrázků a rámečků, tedy i tabulek v rámečku; oprava pádu u obrázku ukotveného v prázdném odstavci
- **3.2** přesouvají se i samostatné obrázky bez popisku, takže nevznikají prázdná místa; obrázky těsně za sebou se skládají pod sebe a ve správné velikosti; převod GIF, BMP, TIFF a WebP; konec planých hlášení o přesahu řádků
- **3.1.1** hlášení uvádějí místo ve zdrojovém dokumentu: stranu, kapitolu, okolní text, u kreseb i druh, rozměr a jméno; místo ukazují i chyby v kódu LaTeX
- **3.1** čitelný zdrojový soubor pro ruční úpravy: každý styl odstavce je prostředí LaTeXu s jednou definicí, vysvětlivky v komentářích, ručně upravený soubor se nepřepíše; vzhled PDF se nemění
- **3.0.1** oprava dokumentů, kde většinu textu tvoří výpisy kódu: základem je zase běžný text, takže poznámky, vzorce a odsazení kódu mají správný vzhled; poznámka pod čarou se vždy řídí svým stylem
- **3.0** žádný text se neztratí bez upozornění: poznámky z tabulek a rámečků, tabulky a rámečky vyšší než strana, víceřádkové záhlaví, text v tvarech, nadpis literatury; kontrola každé hotové strany; styl stránky od začátku dokumentu, jiné záhlaví první a levé strany, římské číslování stran; přesná čísla seznamů; čáry a barvy každé buňky; řádkování ze stylu; umístění a ohraničení obrázků; opravené pády u nadpisů, prázdného dokumentu a hlubokých seznamů
- **2.3** křížové odkazy se správnými čísly, seznam obrázků a tabulek, strana na šířku, obrázky s popisky vedle sebe, skrytý text se netiskne, barevné ikony, upozornění na neexistující odkazy
- **2.2.1** správný počet stran i v dokumentu, který končí textem ve sloupcích nebo rejstříkem
- **2.2** balík `amssymb` v preambuli nezpůsobí chybu, přesnější rada u chybějícího balíku
- **2.1** vzorce a vlastní kód LaTeXu pomocí stylu LaTeX, tlačítko pro vložení, srozumitelné hlášení chyb
- **1.12** obrázky s popiskem se přesouvají, aby nevznikala prázdná místa; popisek v rámečku s obrázkem přebírá svůj styl (kurzíva, velikost)
- **1.11** rejstřík ve sloupcích se správnými čísly stran, oprava čísel vytištěných přes text, tečky k pravému okraji, spolehlivé záhlaví u dlouhých tabulek
- **1.10** zarovnání tabulky vlevo a vpravo, dříve se každá tabulka vystředila
- **1.9** nadpis obsahu v záhlaví, pokud má jeho styl úroveň osnovy 1
- **1.8** záhlaví a zápatí po titulní straně podle následujícího stylu stránky, nové číslování stran od nadpisu
- **1.7** opravená volba `odstavce`, písmo Latin Modern podle názvu z Writeru, verzálky, upozornění na sloupce, strany na šířku, zvýraznění a koncové poznámky
- **1.6** mezery mezi položkami seznamu s více odstavci
- **1.5** ohraničení odstavců, název kapitoly v záhlaví na TeX Live 2026
- **1.4** odstavce podle stylů, předformátovaný text, oprava mizejících mezer v barevném textu
- **1.3** nadpisy a odsazení seznamů podle stylů
- **1.2** název WriTeX, kontrola instalace
- **1.1** opravy sloučených buněk a nadpisů 4. úrovně
- **1.0** první verze pod názvem Sazba LaTeXem
