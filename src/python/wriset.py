#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Copyright (C) 2026 mirajh
# SPDX-License-Identifier: GPL-3.0-or-later
"""WriSet – převede dokument Writeru (.odt) do LaTeXu a vysází ho LuaLaTeXem do PDF.

Použití:   python3 wriset.py dokument.odt [-o vystup.pdf] [--tex] [--otevrit]
Nastavení: ~/.config/wriset/wriset.ini (vytvoří se při prvním spuštění)
Jazyk:     hlášení jsou česky nebo anglicky (--jazyk); v kódu jsou česky, anglické znění je ve wriset-en.json
Potřebuje: lualatex a rsvg-convert (nebo inkscape). Jinak jen standardní Python 3.8+.
"""
import argparse, configparser, gzip, hashlib, io, json, math, os, re, shutil, signal, subprocess, sys, tempfile, time, unicodedata, zipfile, zlib
import xml.etree.ElementTree as ET
from xml.dom import minidom
from xml.parsers.expat import ExpatError
from collections import Counter, OrderedDict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote, unquote

sys.dont_write_bytecode = True                             # do složky doplňku se nic nezapisuje
sys.path.insert(0, str(Path(__file__).resolve().parent))
import wriset_citace

VERZE = '4.1'
WINDOWS = os.name == 'nt'


def program(prikaz, **k):
    """subprocess.run bez vstupu; ve Windows navíc bez okna konzole."""
    k.setdefault('stdin', subprocess.DEVNULL)
    if WINDOWS:
        k.setdefault('creationflags', 0x08000000)          # CREATE_NO_WINDOW
    return subprocess.run(prikaz, **k)


def registr_windows(exe):
    """Složky, které si instalátor programu zapsal do registru; program může být kdekoli.
    Verzi z Microsoft Storu jen ohlásí v registr_windows.store: Windows ji jiným programům spustit nedovolí."""
    try:
        import winreg as w
    except ImportError:
        return []
    jm, r = exe.rsplit('.', 1)[0], []

    def hodnota(k, co=None):
        try:
            return str(w.QueryValueEx(k, co)[0]).strip().strip('"')
        except OSError:
            return ''

    def klic(koren, cesta, pohled):
        try:
            return w.OpenKey(koren, cesta, 0, w.KEY_READ | pohled)
        except OSError:
            return None

    def podklice(koren, cesta, pohled):
        k, i = klic(koren, cesta, pohled), 0
        while k:
            try:
                n = w.EnumKey(k, i)
            except OSError:
                return
            i += 1
            p = klic(k, n, pohled)
            if p:
                yield n, p
    verze = 'SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\'
    for koren in (w.HKEY_CURRENT_USER, w.HKEY_LOCAL_MACHINE):
        for pohled in (w.KEY_WOW64_64KEY, w.KEY_WOW64_32KEY):
            k = klic(koren, verze + 'App Paths\\' + exe, pohled)
            if k and hodnota(k):
                r.append(Path(hodnota(k)).parent)
            for n, k in podklice(koren, verze + 'Uninstall', pohled):
                if jm in (n + hodnota(k, 'DisplayName')).lower():
                    ikona = hodnota(k, 'DisplayIcon').split(',')[0].strip('"')
                    for d in [Path(x) for x in (hodnota(k, 'InstallLocation'), ikona and str(Path(ikona).parent)) if x]:
                        r += [d / 'bin', d]
    registr_windows.store = False
    for n, k in podklice(w.HKEY_CURRENT_USER, 'Software\\Classes\\Local Settings\\Software\\Microsoft\\Windows\\CurrentVersion\\AppModel\\Repository\\Packages', 0):
        if jm in n.lower():
            registr_windows.store = True
    return [d for d in r if 'program files\\windowsapps' not in str(d).lower()]


registr_windows.store = False


def mezipamet(druh):
    """Složka pro výsledky, které se hodí příště (druh: svg, sazba), nebo None. Co se měsíc nepoužilo, se smaže."""
    try:
        if os.environ.get('WRISET_BEZ_MEZIPAMETI'):
            return None
        if WINDOWS:
            koren = Path(os.environ['LOCALAPPDATA']) / 'wriset'
        else:
            koren = Path(os.environ.get('XDG_CACHE_HOME') or str(Path.home() / '.cache')) / 'wriset'
        d = koren / druh
        d.mkdir(parents=True, exist_ok=True)
        if druh not in mezipamet.uklizeno:
            mezipamet.uklizeno.add(druh)
            for f in d.iterdir():
                if time.time() - f.stat().st_mtime > 30 * 86400:
                    f.unlink()
        return d
    except (OSError, KeyError, RuntimeError):
        return None


mezipamet.uklizeno = set()


def uloz_do_mezipameti(d, jmeno, data):
    """Zápis přes dočasný soubor, aby v mezipaměti nezůstala půlka souboru."""
    try:
        t = d / ('%s.%d' % (jmeno, os.getpid()))
        t.write_bytes(data)
        nahrad_soubor(t, d / jmeno)
    except OSError:
        pass


def rada_svg():
    if registr_windows.store:
        return _t('Inkscape z Microsoft Storu nemohou jiné programy spouštět. Nainstalujte verzi z inkscape.org/release, ta ze Storu může zůstat.')
    return _t('Nainstalujte ho: ') + prikaz_instalace('librsvg2-bin')


def jde_spustit(prog):
    try:
        return not program([prog, '--version'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60).returncode
    except subprocess.TimeoutExpired:                      # první spuštění může být pomalé
        return True
    except OSError:
        return False


def je_soubor(f):
    try:
        return f.exists()
    except OSError:                                        # do složky nemá uživatel přístup
        return False


def priprav_windows():
    """Programy, které nejsou v PATH, a proměnné Pythonu z LibreOffice, které by jiným programům vadily."""
    for x in ('PYTHONHOME', 'PYTHONPATH', 'UNO_PATH', 'URE_BOOTSTRAP'):
        os.environ.pop(x, None)
    koren = [Path(os.environ[x]) for x in ('LOCALAPPDATA', 'ProgramFiles', 'ProgramW6432', 'ProgramFiles(x86)') if os.environ.get(x)]
    disk = Path(os.environ.get('SystemDrive', 'C:') + os.sep)
    cislo = lambda d: [int(n) for n in re.findall(r'\d+', str(d))]
    for prog, kde in (
            ('lualatex', [d / x for d in koren for x in ('Programs/MiKTeX/miktex/bin/x64', 'MiKTeX/miktex/bin/x64')] +
             sorted(disk.glob('texlive/*/bin/win*'), key=cislo, reverse=True)),
            ('inkscape', [d / x for d in koren for x in ('Inkscape/bin', 'Programs/Inkscape/bin', 'Inkscape', 'Microsoft/WindowsApps')])):
        if not shutil.which(prog):
            for d in kde + registr_windows(prog + '.exe'):
                if je_soubor(d / (prog + '.exe')):
                    os.environ['PATH'] = os.environ.get('PATH', '') + os.pathsep + str(d)
                    break


def docasna_slozka():
    """Kde se sází. LaTeXu ve Windows vadí diakritika v cestě (C:\\Users\\Jiří), proto její krátký název."""
    d = tempfile.gettempdir()
    if WINDOWS and not d.isascii():
        try:
            import ctypes
            b = ctypes.create_unicode_buffer(600)
            if 0 < ctypes.windll.kernel32.GetShortPathNameW(d, b, 600) < 600:
                d = b.value
        except (ImportError, AttributeError, OSError):
            pass
    return d


def slozka_nastaveni():
    """Stejnou složku počítá makro ve funkci SlozkaNastaveni."""
    if WINDOWS:
        return Path(os.environ.get('APPDATA') or Path.home() / 'AppData' / 'Roaming')
    return Path(os.environ.get('XDG_CONFIG_HOME') or Path.home() / '.config')


def nahrad_soubor(novy, cil):
    """Přejmenování, které ve Windows počká, než makro cílový soubor dočte."""
    for i in range(40):
        try:
            return novy.replace(cil)
        except PermissionError:
            if not WINDOWS or i == 39:
                raise
            time.sleep(0.05)


def jmeno_pisma(soubor):
    """(rodina, řez) ze souboru TTF nebo OTF, nebo None; řez: 0 obyčejný, 1 tučný, 2 kurzíva, 3 tučná kurzíva."""
    try:
        with open(str(soubor), 'rb') as f:
            hl = f.read(12)
            pocet, mista = int.from_bytes(hl[4:6], 'big'), {}
            for _ in range(min(pocet, 64)):
                z = f.read(16)
                mista[z[:4]] = int.from_bytes(z[8:12], 'big'), int.from_bytes(z[12:16], 'big')
            od, delka = mista[b'name']
            f.seek(od)
            d = f.read(delka)
    except (OSError, KeyError):
        return None
    cislo = lambda i: int.from_bytes(d[i:i + 2], 'big')
    texty = {}
    for i in range(6, 6 + 12 * cislo(2), 12):
        platforma, _, jazyk, co, dl, kde = (cislo(i + 2 * j) for j in range(6))
        if platforma == 3 and co in (1, 2) and (co not in texty or jazyk == 0x409):
            texty[co] = d[cislo(4) + kde:cislo(4) + kde + dl].decode('utf-16-be', 'replace')
    rez = {'regular': 0, 'book': 0, 'bold': 1, 'italic': 2, 'oblique': 2, 'bold italic': 3, 'bold oblique': 3}.get(texty.get(2, '').lower())
    return (texty[1], rez) if 1 in texty and rez is not None else None


def slozky_pisem():
    """Složky s písmy Windows: společná a uživatelova."""
    mozne = [Path(os.environ.get('SystemRoot', 'C:/Windows')) / 'Fonts', Path(os.environ.get('LOCALAPPDATA', '')) / 'Microsoft/Windows/Fonts']
    return [d for d in mozne if d.is_dir()] if WINDOWS else []


def pisma_libreoffice():
    """Písma přibalená k LibreOffice: rodina -> soubory řezů. Instalátor je ve Windows dává mezi písma systému,
    rozbalená verze je má jen u sebe, a tam je LaTeX sám nenajde."""
    if pisma_libreoffice.je is None:
        pisma_libreoffice.je, kde = {}, os.environ.get('WRISET_PISMA_LO')
        if kde or WINDOWS:
            mozne = [Path(kde)] if kde else [d / 'share' / 'fonts' / 'truetype' for d in list(Path(sys.executable).parents) + [
                Path(os.environ[x]) / 'LibreOffice' for x in ('ProgramFiles', 'ProgramW6432') if os.environ.get(x)]]
            soubory = sorted(next((d for d in mozne if d.is_dir()), Path(os.devnull)).glob('*.[to]tf'))
            for d in slozky_pisem():
                soubory += sorted(f for x in ('DejaVu*.ttf', 'Liberation*.ttf') for f in d.glob(x))
            for f in soubory:
                j = jmeno_pisma(f)
                if j:
                    pisma_libreoffice.je.setdefault(j[0], {}).setdefault(j[1], f)
    return pisma_libreoffice.je


pisma_libreoffice.je = None


def prikaz_instalace(apt):
    """Rada, jak doinstalovat programy a písma, které se v Linuxu berou z apt."""
    if not WINDOWS:
        return 'sudo apt install ' + apt
    return {'librsvg2-bin': 'winget install Inkscape.Inkscape', 'imagemagick': 'winget install ImageMagick.ImageMagick',
            'texlive-luatex': 'winget install MiKTeX.MiKTeX'}.get(apt, apt)

INI = """; Nastavení převodníku WriSet. Řádky začínající středníkem jsou poznámky.
[wriset]
; Písmo textu, nadpisů a tabulek: "dokument" = podle Writeru, nebo název písma,
; např. Libertinus Serif, LM Roman 10. Chybějící písmo se nahradí.
pismo = dokument
pismo_nadpisu = dokument
pismo_tabulek = dokument
; Velikost základního písma v bodech, nebo "dokument"
velikost = dokument
; Řádkování (1.0 = těsné, 1.1 = volnější)
radkovani = 1.05
; Dělení slov na konci řádku: "ano" = v běžném textu vždy, "dokument" = jen kde ho zapíná styl ve Writeru
deleni_slov = ano
; Odstavce: "dokument" = podle Writeru, "odsazeni" = jako v knize, "mezera" = s mezerou
odstavce = dokument
; Doplnit nezlomitelné mezery po předložkách, v datech a u jednotek (ano/ne)
nezlomitelne_mezery = ano
; Obrázek, který se nevejde na stránku, přesunout na další a mezeru vyplnit textem (ano),
; přesouvat jen obrázky s popiskem (popisek), nebo nechat všechny přesně na svém místě (ne)
presouvat_obrazky = ano
; Text obtéká obrázky a rámečky, které to mají nastavené ve Writeru (ano/ne)
obtekani = ano
; Barva odkazů (HTML), nebo "ne"
barva_odkazu = 1F3A93
; Citace: "dokument" = jak jsou zvolené v dokumentu, "cislo" = [1], "autor" = (Novák, 2020)
citace = dokument
; Uložit vedle PDF i složku se zdrojovým kódem LaTeXu (ano/ne)
ulozit_tex = ne
"""

INI_EN = """; Settings of the WriSet converter. Lines starting with a semicolon are comments.
[wriset]
; Font of the text, headings and tables: "document" = as in Writer, or the name of a font,
; e.g. Libertinus Serif, LM Roman 10. A missing font is replaced.
font = document
heading_font = document
table_font = document
; Size of the body text in points, or "document"
font_size = document
; Line spacing (1.0 = tight, 1.1 = looser)
line_spacing = 1.05
; Hyphenation: "yes" = always in ordinary text, "document" = only where the style in Writer switches it on
hyphenation = yes
; Paragraphs: "document" = as in Writer, "indent" = as in a book, "space" = with a gap
paragraphs = document
; Add non-breaking spaces between numbers and units; in Czech and Slovak text also after prepositions and in dates (yes/no)
nonbreaking_spaces = yes
; An image that does not fit on the page moves to the next one and text fills the gap (yes),
; move only images with a caption (caption), or keep all of them exactly in place (no)
move_images = yes
; Text wraps around images and frames that are set that way in Writer (yes/no)
text_wrap = yes
; Colour of links (HTML), or "no"
link_color = 1F3A93
; Citations: "document" = as chosen in the document, "number" = [1], "author" = (Smith, 2020)
citations = document
; Save a folder with the LaTeX source code next to the PDF (yes/no)
save_tex = no
"""
# anglické volby nastavení; uvnitř programu se pracuje s českými
VOLBY = {'font': 'pismo', 'heading_font': 'pismo_nadpisu', 'table_font': 'pismo_tabulek', 'font_size': 'velikost', 'line_spacing': 'radkovani',
         'hyphenation': 'deleni_slov', 'paragraphs': 'odstavce', 'nonbreaking_spaces': 'nezlomitelne_mezery', 'move_images': 'presouvat_obrazky',
         'text_wrap': 'obtekani', 'link_color': 'barva_odkazu', 'citations': 'citace', 'save_tex': 'ulozit_tex'}
HODNOTY = {'document': 'dokument', 'indent': 'odsazeni', 'space': 'mezera', 'caption': 'popisek', 'number': 'cislo', 'author': 'autor'}


# ------------------------------------------------------------------ jazyk hlášení

class Jazyk:
    """Hlášení jsou v kódu česky. Pro jiný jazyk se berou z wriset-xx.json: {"texty": {česky: cizí}, "komentare": {…}}."""
    kod, texty, komentare, vzory = 'cs', {}, {}, []

    @classmethod
    def nastav(cls, kod=None):
        """Bez zadání podle systému; česky a slovensky česky, ostatní anglicky."""
        if not kod:
            kod = os.environ.get('WRISET_LANG') or next((os.environ[x] for x in ('LC_ALL', 'LC_MESSAGES', 'LANG') if os.environ.get(x)), '')
        cls.kod, cls.texty, cls.komentare, cls.vzory = 'cs' if re.match('(?:cs|sk)(?![a-z])', kod.lower()) else 'en', {}, {}, []
        if cls.kod != 'cs':
            try:
                d = json.loads(Path(__file__).resolve().with_name('wriset-%s.json' % cls.kod).read_text('utf8'))
            except (OSError, ValueError) as e:
                if sys.stderr is not None:
                    sys.stderr.write('WriSet: %s\n' % e)
                return
            cls.texty, cls.komentare = d['texty'], d['komentare']
            # hlášení s doplněnou hodnotou, například „… přesahuje okraj o %.0f mm“
            cls.vzory = [(re.compile('(.*)'.join(re.escape(x) for x in re.split(r'%(?:\.\d)?[sdf]', k)) + '$', re.S), re.sub(r'%(?:\.\d)?[sdf]', '%s', a))
                         for k, a in d['texty'].items() if '%' in k and len(k) > 25]


def _t(s):
    return Jazyk.texty.get(s, s)


def preloz(s):
    """Hotové hlášení, které už může mít doplněné hodnoty."""
    if s in Jazyk.texty:
        return Jazyk.texty[s]
    for vzor, a in Jazyk.vzory:
        m = vzor.match(s)
        if m:
            return a % m.groups()
    return s


def s_cislem(n, co):
    """3 nadpisů; anglicky podle počtu 1 heading, 3 headings"""
    a = _t(co).split('|')
    return '%d %s' % (n, a[0] if n == 1 else a[-1])


NS = {
    'office': 'urn:oasis:names:tc:opendocument:xmlns:office:1.0',
    'style': 'urn:oasis:names:tc:opendocument:xmlns:style:1.0',
    'text': 'urn:oasis:names:tc:opendocument:xmlns:text:1.0',
    'table': 'urn:oasis:names:tc:opendocument:xmlns:table:1.0',
    'draw': 'urn:oasis:names:tc:opendocument:xmlns:drawing:1.0',
    'fo': 'urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0',
    'svg': 'urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0',
    'xlink': 'http://www.w3.org/1999/xlink',
    'dc': 'http://purl.org/dc/elements/1.1/',
    'meta': 'urn:oasis:names:tc:opendocument:xmlns:meta:1.0',
    'loext': 'urn:org:documentfoundation:names:experimental:office:xmlns:loext:1.0',
}
ZPET = {v: k for k, v in NS.items()}


class Chyba(Exception):
    pass


class Zruseno(Exception):
    """Uživatel převod zastavil."""


class Beh:
    """Spojení s oknem ve Writeru: kolik je hotovo a jestli uživatel nestiskl Zrušit."""
    slozka, podil = None, 0.0

    @classmethod
    def zkontroluj(cls):
        if cls.slozka and (cls.slozka / 'zrus.txt').exists():
            raise Zruseno()

    @classmethod
    def pokrok(cls, x):
        cls.zkontroluj()
        cls.podil = max(cls.podil, min(x, 0.98))           # ukazatel se nikdy nevrací


def N(jmeno):
    p, n = jmeno.split(':')
    return '{%s}%s' % (NS[p], n)


def q(e):
    """Krátký název značky, např. text:p"""
    if not isinstance(e.tag, str) or e.tag[0] != '{':
        return ''
    ns, n = e.tag[1:].split('}')
    return ZPET.get(ns, '?') + ':' + n


def A(e, jmeno, vychozi=None):
    return e.get(N(jmeno), vychozi)


def mm(s, vychozi=0.0):
    m = re.match(r'\s*(-?[\d.]+)\s*(mm|cm|in|pt|pc|px)?', s or '')
    if not m or (s or '').strip().endswith('%'):
        return vychozi
    return float(m[1]) * {'mm': 1, 'cm': 10, 'in': 25.4, 'pt': 25.4 / 72.0,
                          'pc': 25.4 / 6, 'px': 25.4 / 96, None: 1}[m[2]]


def pt(s, vychozi=None):
    m = re.match(r'([\d.]+)pt', s or '')
    return float(m[1]) if m else vychozi


# ------------------------------------------------------------------ text

ESC = {'\\': r'\textbackslash{}', '{': r'\{', '}': r'\}', '$': r'\$', '&': r'\&',
       '#': r'\#', '_': r'\_', '%': r'\%', '^': r'\textasciicircum{}',
       '~': r'\textasciitilde{}', '\u00a0': '~', '\u202f': r'\,', '\u2009': r'\,',
       '\u00ad': r'\-', '\u2011': r'\mbox{-}', '\ufe0f': '', '\ufe0e': '',
       '\u200b': r'\hspace{0pt}', '\u2060': '', '\ufeff': '', '[': '{[}', ']': '{]}'}


def tex(s):
    s = s.replace('\u2060 ', '\u00a0')       # pružná pevná mezera z TypoJTB
    return ''.join(ESC.get(c, c) for c in s)


def tex_url(s):
    s = re.sub(r'[\\{}^$ "<>|`]', lambda m: '%%%02X' % ord(m[0]), s)
    return re.sub(r'([%#&_~])', r'\\\1', s)


def ascii_url(s):
    """V PDF smí být adresa jen v ASCII; diakritika se zapíše jako %C5%BE."""
    return re.sub(r'[^\x00-\x7f]+', lambda m: quote(m[0]), s)


JEDNOTKY = (r'(?:mm|cm|dm|km|m|kg|g|mg|t|l|ml|V|kV|mV|A|mA|W|kW|MW|Hz|kHz|MHz|Ω|kΩ|F|H|°C|°|%|'
            r'ks|Kč|h|min|M|bodů|let|s)(?!\w)')


def pevne_mezery(s, cesky=True):
    """Nahradí běžné mezery nezlomitelnými. Délka řetězce se nesmí změnit. Předložky, data a zkratky jen v češtině a slovenštině."""
    P = '\u00a0'
    for _ in range(2 * cesky):
        s = re.sub(r'(?<![\w\u00ad.])([ksvzouaiKSVZOUAI]) (?=\S)', r'\1' + P, s)
    s = re.sub(r'(?<=\d) (?=\d{3}(?!\d))', P, s)
    s = re.sub(r'(?<=\d) (?=' + JEDNOTKY + ')', P, s)
    if not cesky:
        return s
    s = re.sub(r'(?<!\d)(\d{1,2}\.) (\d{1,2}\.) (?=\d{4})', r'\1' + P + r'\2' + P, s)
    s = re.sub(r'(?<!\w)(\d{1,3}\.) (?=[a-zá-ž])', r'\1' + P, s)
    s = re.sub(r'(?<!\w)(Ing\.|Mgr\.|Dr\.|str\.|obr\.|tab\.|např\.|tzv\.|č\.|čl\.) (?=\S)', r'\1' + P, s)
    s = re.sub(r' (?=–(?: |\u00a0))', P, s)
    s = re.sub(r'(?<=\w) (?=\d{1,2}[.)]?$)', P, s)      # poslední číslo nezůstane samo na řádku
    return s


# ------------------------------------------------------------------ styly

def zdedit(v, x):
    """Doplní do vlastností v vlastnosti podřízeného stylu x. Velikost v procentech se počítá z nadřízeného stylu."""
    vel = v.get('font-size')
    v.update(x)
    m = re.match(r'([\d.]+)%$', x.get('font-size', ''))
    if m and vel:
        a = pt(vel)
        v['font-size'] = '%gpt' % round(a * float(m[1]) / 100, 2) if a else \
            '%g%%' % (float(vel[:-1]) * float(m[1]) / 100) if re.match(r'[\d.]+%$', vel) else vel
    if x.get('use-window-font-color') == 'true':           # automatická barva ruší barvu nadřízeného stylu
        v.pop('color', None)
    elif 'color' in x:
        v['use-window-font-color'] = 'false'
    return v


def tmava(b):
    """Pozadí, na kterém Writer píše automatickou barvou bíle. LibreOffice od 25.2 ho posuzuje podle WCAG 2.1."""
    m = re.match(r'#?([0-9a-fA-F]{2})([0-9a-fA-F]{2})([0-9a-fA-F]{2})$', b or '')
    if not m:
        return False
    c = [int(x, 16) for x in m.groups()]
    stare = (c[0] * 76 + c[1] * 151 + c[2] * 29) / 256
    if tmava.stary_writer:
        return stare <= 156
    if c == [0x72, 0x9f, 0xcf]:                            # výchozí výplň tvarů má ve Writeru výjimku
        return stare <= 62
    lin = [x / 255 / 12.92 if x / 255 < 0.04045 else ((x / 255 + 0.055) / 1.055) ** 2.4 for x in c]
    return int((lin[0] * 0.2126 + lin[1] * 0.7152 + lin[2] * 0.0722) * 255) <= 87


tmava.stary_writer = False


def stary_writer(z):
    """Uložila dokument verze LibreOffice starší než 25.2?"""
    try:
        m = re.search(rb'<meta:generator>LibreOffice[^/<]*/(\d+)\.(\d+)', z.read('meta.xml'))
    except KeyError:
        return False
    return bool(m) and (int(m[1]), int(m[2])) < (25, 2)


def vadne_xml(soubor):
    """Je soubor SVG useknutý nebo poškozený? Nedeklarovaná jména a komprimované soubory nechá posoudit Inkscape."""
    b = soubor.read_bytes()
    if b[:2] == b'\x1f\x8b':
        return False
    try:
        ET.fromstring(b)
    except ET.ParseError as e:
        return e.code not in (11, 27)                      # 11 = neznámá entita, 27 = nedeklarovaný prefix
    except (ValueError, LookupError):                      # neznámé kódování
        pass
    return False


def proc_nejde(odt, e):
    """Srozumitelný důvod, proč soubor není čitelný dokument ODT."""
    try:
        with zipfile.ZipFile(str(odt)) as f:
            jm = f.namelist()
            if 'encrypted-package' in jm or 'META-INF/manifest.xml' in jm and b'encryption-data' in f.read('META-INF/manifest.xml'):
                return _t('Dokument je chráněný heslem. Otevřete ho ve Writeru a převeďte tlačítkem WriSet, nebo ho uložte bez hesla.')
            if 'word/document.xml' in jm:
                return _t('Soubor je dokument Wordu. Otevřete ho ve Writeru a uložte jako ODT.')
    except (zipfile.BadZipFile, OSError, RuntimeError):
        with open(str(odt), 'rb') as f:
            if b'office:document' in f.read(3000):
                return _t('Soubor je v plochém formátu FODT. Otevřete ho ve Writeru a uložte jako ODT.')
    return _t('Soubor nelze přečíst jako dokument ODT (%s).') % e


class Styly:
    def __init__(self, *koreny):
        self.st, self.vych, self.seznamy, self.osnova = {}, {}, {}, None
        self.layout, self.master = {}, OrderedDict()
        self.pisma, self.pevna = {}, {}
        self._c = {}
        for k in koreny:
            for e in k.iter(N('style:font-face')):
                self.pevna[A(e, 'style:name')] = A(e, 'style:font-pitch')
                self.pisma[A(e, 'style:name')] = A(e, 'svg:font-family', '').strip("'\" ")
            for e in k.iter(N('style:default-style')):
                self.vych[A(e, 'style:family')] = self._vlastnosti(e)
            for e in k.iter(N('style:style')):
                self.st[(A(e, 'style:family'), A(e, 'style:name'))] = e
            for e in k.iter(N('text:list-style')):
                self.seznamy[A(e, 'style:name')] = {int(A(x, 'text:level', '1')): x for x in e}
            for e in k.iter(N('text:outline-style')):
                self.osnova = {int(A(x, 'text:level', '1')): x for x in e}
            for e in k.iter(N('style:page-layout')):
                self.layout[A(e, 'style:name')] = e
            for e in k.iter(N('style:master-page')):
                self.master[A(e, 'style:name')] = e

    @staticmethod
    def _vlastnosti(e):
        v = {}
        for p in e:
            if q(p).endswith('-properties'):
                at = {k.split('}')[-1]: h for k, h in p.attrib.items()}
                if q(p) == 'style:text-properties' and 'background-color' in at:
                    at['zvyrazneni'] = at.pop('background-color')      # podklad písma, ne odstavce nebo buňky
                for k in ('border', 'padding', 'margin'):  # zkrácený zápis platí pro všechny strany
                    if k in at and not at[k].endswith('%'):
                        for st in ('top', 'bottom', 'left', 'right'):
                            at.setdefault(k + '-' + st, at[k])
                v.update(at)
        for k in ('master-page-name', 'list-style-name'):
            if A(e, 'style:' + k) is not None:
                v[k] = A(e, 'style:' + k)
        return v

    def predci(self, rodina, jmeno):
        r, videl = [], set()
        while jmeno and jmeno not in videl:
            videl.add(jmeno)
            e = self.st.get((rodina, jmeno))
            r.append(jmeno.replace('_20_', ' ').replace('_5f_', '_'))
            if e is None:
                break
            jmeno = A(e, 'style:parent-style-name')
        return r

    def __call__(self, rodina, jmeno, vychozi=True):
        klic = (rodina, jmeno, vychozi)
        if klic in self._c:
            return self._c[klic]
        retez, n, videl = [], jmeno, set()
        while n and n not in videl:
            videl.add(n)
            e = self.st.get((rodina, n))
            if e is None:
                break
            retez.append(self._vlastnosti(e))
            n = A(e, 'style:parent-style-name')
        v = dict(self.vych.get(rodina, {})) if vychozi else {}
        for x in reversed(retez):
            zdedit(v, x)
        # list-style-name a zalomení strany se berou z nejbližšího stylu
        self._c[klic] = v
        return v

    def pismo(self, v):
        f = v.get('font-family') or self.pisma.get(v.get('font-name', '')) or v.get('font-name', '')
        return re.sub(r'[%#{}\\$&~^\[\]]', '', f.split(';')[0]).strip("'\" ")


# ------------------------------------------------------------------ převod

class Prevod:
    def __init__(self, odt, prac, nast, hlas, urovne=None, kde=None, kresby=None):
        self.prac, self.nast, self.hlas = Path(prac), nast, hlas
        self.urovne = urovne or {}                         # co se minule nevešlo na stranu a jak moc
        self.odst_stylu = []                               # odstavce, které se nakonec uzavřou do prostředí
        self.texty, self.videne = [], set()                # pojistka proti ztrátě textu
        try:
            self.zip = zipfile.ZipFile(odt)
            tmava.stary_writer = stary_writer(self.zip)
            nacti = lambda n: ET.fromstring(self.zip.read(n))
            self.content, self.styles = nacti('content.xml'), nacti('styles.xml')
        except (zipfile.BadZipFile, KeyError, ET.ParseError) as e:
            raise Chyba(proc_nejde(odt, e))
        if b'encryption-data' in (self.zip.read('META-INF/manifest.xml') if 'META-INF/manifest.xml' in self.zip.namelist() else b''):
            raise Chyba(proc_nejde(odt, None))
        if self.content.find('.//' + N('office:text')) is None:
            raise Chyba(_t('Soubor není textový dokument Writeru.'))
        self.kresby = {}                                   # kresby, které makro uložilo jako SVG
        if kresby:
            self.vloz_kresby(Path(kresby))
        for k in (self.content, self.styles):
            for x in k.iter(N('draw:frame')):
                if x.find(N('draw:image')) is not None and 'rotate' in A(x, 'draw:transform', ''):
                    self.rozmer_otoceneho(x)
        jaz = wriset_citace.jazyk_dokumentu(self.styles)
        cit = wriset_citace.prepis(self.content, self.styles, nast['citace'].lower(), Jazyk.kod if jaz in ('', 'none', 'zxx') else jaz)
        self.S = Styly(self.styles, self.content)
        self.upoz = OrderedDict()
        for x in nast.get('chyby', ()):
            self.pozn('V souboru nastavení wriset.ini je chyba', x)
        if cit and not cit[1]:
            self.pozn('Dokument má citace, ale ne seznam literatury (WriSet: seznam literatury)')
        self.kod, self.dalsi_pisma = False, OrderedDict()
        self.scitat = self._scitat_mezery()
        self.skryto = []
        self.najdi_mista()
        for k in (self.content.find('.//' + N('office:text')), self.styles.find(N('office:master-styles'))):
            if k is not None:
                self.bez_skryteho(k)
        if self.skryto:
            self.pozn('Skrytý text jsem vynechal')
            for s, e in self.skryto:
                self.pozn('Skrytý text jsem vynechal', s, e)
        self.obr, self.pocet = OrderedDict(), Counter()
        self.citace, self.vtab, self.uvod, self.v_boxu = {}, 0, True, 0
        self.sl = None                                     # sloupce, ve kterých se právě sází
        self.obteka = False                                # od posledního obtékaného objektu může text stále obtékat
        self.byl_text = False                              # za titulní částí se smějí přesouvat obrázky
        self.v_krabici, self.v_plov, self.okoli, self.hrube = 0, False, None, False
        self.tmave = False                                 # text leží na tmavém pozadí
        self.svg_znak = self.svg_pamet = None
        self.prazdne_svg, self.bez_svg = set(), ''             # bez_svg = proč obrázky SVG nejde převést
        self.svg_hotovo, self.kde = 0, kde                 # kde = (dokument .odt, výsledné PDF)
        self.rozmery = {}                                  # původní velikost obrázků v mm, kvůli oříznutí
        self.zaklad = self._zaklad()
        jaz = self.zaklad.get('language') or ''            # jazyk dokumentu; bez zadání podle jazyka programu
        self.jazyk = Jazyk.kod if jaz in ('', 'none', 'zxx') else jaz
        self.odkazy = {A(a, 'xlink:href', '')[1:] for a in self.content.iter(N('text:a'))
                       if A(a, 'xlink:href', '').startswith('#')}
        self.odkazy |= {A(a, 'text:ref-name') for a in self.content.iter()
                        if q(a) in ('text:bookmark-ref', 'text:reference-ref', 'text:sequence-ref', 'text:note-ref')}
        self.nadp_odkaz = {}
        for o in list(self.odkazy):
            if o and '|outline' in o:
                self.nadp_odkaz[re.sub(r'\W|\d', '', o.rsplit('|', 1)[0])] = o

    def vloz_kresby(self, d):
        """Kresby, grafy a vzorce, které makro ve Writeru uložilo do SVG, nahradí v dokumentu obyčejnými obrázky.

        Soubor kresby.txt: na řádku jméno SVG a tvary, ze kterých se skládá: pořadí ve vrstvách (draw:z-index) = levý okraj v setinách mm."""
        try:
            radky = (d / 'kresby.txt').read_text('utf8').splitlines()
        except OSError:
            return
        kde = {}                                           # draw:z-index -> (strom, rodič, prvek)
        for k in (self.content, self.styles):
            for rod in k.iter():
                for x in rod:
                    if q(x).startswith('draw:') and A(x, 'draw:z-index') and q(rod) != 'draw:g':
                        kde.setdefault(A(x, 'draw:z-index'), []).append((k, rod, x))
        poradi = {x: i for i, x in enumerate(self.content.iter())}
        for r in radky:
            jm, _, tvary = r.partition('\t')
            cleny = [t.split('=') for t in tvary.split()]
            if not cleny or any(len(kde.get(n, ())) != 1 for n, _ in cleny) or not (d / jm).exists():
                continue
            prvky = [(kde[n][0], float(x)) for n, x in cleny]
            if len({id(p[0]) for p, _ in prvky}) > 1 or len(prvky) == 1 and self.textovy_tvar(prvky[0][0][2]):
                continue
            data = okraj_svg((d / jm).read_bytes())
            roz = rozmer_obrazku(data, '.svg') if data else None
            if not roz or min(roz) <= 0:
                continue
            prvky.sort(key=lambda y: poradi.get(y[0][2], 0))
            (_, rod, x), vlevo = prvky[0]
            y1 = A(x, 'svg:y') or (min(A(x, 'svg:y1'), A(x, 'svg:y2', '0mm'), key=mm) if A(x, 'svg:y1') else None)
            self.kresby['kresba:' + jm] = data
            f = ET.Element(N('draw:frame'), {N(a): A(x, a) for a in (
                'draw:name', 'draw:style-name', 'text:anchor-type', 'text:anchor-page-number', 'draw:z-index') if A(x, a) is not None})
            tr = re.search(r'translate\s*\(\s*([-\d.]+\w*)', A(x, 'draw:transform', ''))
            if y1:
                f.set(N('svg:y'), y1)
            sx = A(x, 'svg:x') or (min(A(x, 'svg:x1'), A(x, 'svg:x2', '0mm'), key=mm) if A(x, 'svg:x1') else tr[1] if tr else None)
            if sx:
                f.set(N('svg:x'), '%.2fmm' % (mm(sx) - (vlevo - min(y[1] for y in prvky)) / 100))
            if q(x) == 'draw:frame':                       # graf a vzorec mají rozměr z dokumentu
                roz = mm(A(x, 'svg:width')) or roz[0], mm(A(x, 'svg:height')) or roz[1]
            f.set(N('svg:width'), '%.2fmm' % roz[0])
            f.set(N('svg:height'), '%.2fmm' % roz[1])
            ET.SubElement(f, N('draw:image'), {N('xlink:href'): 'kresba:' + jm})
            f.set('kresba', '1')
            f.tail = x.tail
            rod[list(rod).index(x)] = f
            for (_, rod, x), _ in prvky[1:]:
                i = list(rod).index(x)
                if x.tail:
                    if i:
                        rod[i - 1].tail = (rod[i - 1].tail or '') + x.tail
                    else:
                        rod.text = (rod.text or '') + x.tail
                rod.remove(x)
            rod = prvky[0][0][1]                           # kresba pod prvním řádkem odstavce patří až za jeho text
            if q(rod) == 'text:p' and A(f, 'text:anchor-type') in ('paragraph', 'char') and mm(y1) > 3:
                i = list(rod).index(f)
                if i:
                    rod[i - 1].tail = (rod[i - 1].tail or '') + (f.tail or '')
                else:
                    rod.text = (rod.text or '') + (f.tail or '')
                f.tail = None
                rod.remove(f)
                rod.append(f)

    @staticmethod
    def rozmer_otoceneho(f):
        """Otočený obrázek dál vystupuje jako obrázek velký tak, aby se do něj vešel; úhel a původní rozměr jsou v atributu."""
        w, h, uhel = mm(A(f, 'svg:width')), mm(A(f, 'svg:height')), 0.0
        rohy = [(0, 0), (w, 0), (0, h), (w, h)]
        for co, arg in re.findall(r'(\w+)\s*\(([^)]*)\)', A(f, 'draw:transform', '')):
            c = re.split(r'[,\s]+', arg.strip())
            try:
                if co == 'rotate':                         # kladný úhel otáčí proti hodinovým ručičkám, osa y vede dolů
                    a = float(c[0])
                    uhel += a
                    rohy = [(x * math.cos(a) + y * math.sin(a), y * math.cos(a) - x * math.sin(a)) for x, y in rohy]
                elif co == 'translate':
                    dx, dy = mm(c[0]), mm(c[1]) if len(c) > 1 else 0
                    rohy = [(x + dx, y + dy) for x, y in rohy]
            except ValueError:
                return
        uhel = math.degrees(uhel) % 360
        if w <= 0 or h <= 0 or min(uhel, 360 - uhel) < 0.05:
            return
        xx, yy = [r[0] for r in rohy], [r[1] for r in rohy]
        f.set('otoceni', '%.2f %.3f %.3f' % (uhel, w, h))
        f.set(N('svg:width'), '%.3fmm' % (max(xx) - min(xx)))
        f.set(N('svg:height'), '%.3fmm' % (max(yy) - min(yy)))
        if A(f, 'svg:x') is None:
            f.set(N('svg:x'), '%.3fmm' % min(xx))

    @staticmethod
    def textovy_tvar(x):
        """Obdélník s delším textem je lepší vysázet jako rámeček: text se láme a dělí jako ostatní."""
        geo = x.find(N('draw:enhanced-geometry'))
        obdelnik = q(x) == 'draw:rect' or q(x) == 'draw:custom-shape' and geo is not None and A(geo, 'draw:type') == 'rectangle'
        return obdelnik and 'rotate' not in A(x, 'draw:transform', '') and sum(len(cisty_text(p)) for p in x.iter(N('text:p'))) > 150

    def bez_skryteho(self, e):
        """Odstraní z dokumentu všechno, co má ve Writeru skrytý text, pole nebo oddíl."""
        def vyhod(rod, x):
            i = list(rod).index(x)
            if x.tail:
                if i:
                    rod[i - 1].tail = (rod[i - 1].tail or '') + x.tail
                else:
                    rod.text = (rod.text or '') + x.tail
            telo = x.find(N('text:note-body'))
            s = ''.join((x if telo is None else telo).itertext()).strip()
            if s:
                self.skryto.append((s, x))
            rod.remove(x)

        def skryte(rodina, x, zdedene):
            d = self.S(rodina, A(x, 'text:style-name'), False).get('display')
            return zdedene if d is None else d == 'none'

        def uvnitr(x, skr):                                # úseky odstavce; skr = je tu text skrytý?
            zmena = False
            if skr and x.text:
                zmena, s = bool(x.text.strip()), x.text.strip()
                if s:
                    self.skryto.append((s, x))
                x.text = ''
            for y in list(x):
                t = q(y)
                if skr and y.tail:                         # nejdřív text za prvkem, ten je skrytý také
                    if y.tail.strip():
                        self.skryto.append((y.tail.strip(), y))
                        zmena = True
                    y.tail = ''
                if t in ('text:hidden-text', 'text:hidden-paragraph') and A(y, 'text:is-hidden') == 'true':
                    vyhod(x, y)
                    zmena = True
                elif t in ('text:span', 'text:a', 'text:meta', 'text:ruby'):
                    zmena |= uvnitr(y, skryte('text', y, skr) if t == 'text:span' else skr)
                elif skr:
                    vyhod(x, y)
                    zmena = True
                elif t in ('text:note', 'draw:frame', 'draw:g'):
                    self.bez_skryteho(y)
            return zmena

        for x in list(e):
            t = q(x)
            if t == 'text:section' and (A(x, 'text:display') == 'none' or
                                        A(x, 'text:display') == 'condition' and A(x, 'text:is-hidden') == 'true'):
                vyhod(e, x)
            elif t in ('text:p', 'text:h'):
                pole = next((y for y in x.iter() if q(y) == 'text:hidden-paragraph' and A(y, 'text:is-hidden') == 'true'), None)
                if pole is not None:
                    vyhod(e, x)
                elif uvnitr(x, skryte('paragraph', x, False)) and not ''.join(x.itertext()).strip() \
                        and not any(q(y) in ('draw:frame', 'text:note') for y in x.iter()):
                    e.remove(x)                            # po skrytém odstavci nezůstane prázdný řádek
            else:
                bylo = len(x)
                self.bez_skryteho(x)
                if bylo and not len(x) and t in ('text:list-item', 'text:list', 'text:list-header'):
                    e.remove(x)

    # ---------- kde to ve zdrojovém dokumentu je
    def najdi_mista(self):
        """Ke každému prvku stranu ve Writeru, kapitolu a nejbližší text. Zalomení stran ukládá Writer do souboru."""
        self.mista, stav = {}, {'strana': 1, 'kapitola': '', 'text': '', 'po': False, 'zacalo': False}
        telo = self.content.find('.//' + N('office:text'))
        zna = A(telo, 'text:use-soft-page-breaks') == 'true'
        self.zna_strany = zna

        def zlom(rodina, x, jm):
            v = self.S(rodina, A(x, jm))
            if stav['zacalo'] and (stav['po'] or v.get('break-before') == 'page' or v.get('master-page-name')):
                stav['strana'] += 1
            stav['po'], stav['zacalo'] = v.get('break-after') == 'page', True

        def jdi(e, odst, vnoreny):
            for x in e:
                t, o = q(x), odst
                if t == 'text:soft-page-break':
                    stav['strana'] += 1
                elif t in ('text:p', 'text:h') and not vnoreny:
                    zlom('paragraph', x, 'text:style-name')
                    if not (x.text or '').strip():
                        for y in x:                        # strana se láme před odstavcem
                            if q(y) == 'text:soft-page-break':
                                stav['strana'] += 1
                                y.set('_mimo', '1')
                            elif not q(y).startswith(('text:bookmark', 'text:reference-mark')):
                                break
                            if (y.tail or '').strip():
                                break
                elif t == 'table:table' and not vnoreny:
                    zlom('table', x, 'table:style-name')
                if x.get('_mimo'):
                    stav['strana'] -= 1
                    del x.attrib['_mimo']
                if t in ('text:p', 'text:h'):
                    o = x
                    s = cisty_text(x).strip()
                    if t == 'text:h' and s:
                        stav['kapitola'] = s
                st = A(x, 'text:anchor-page-number')
                self.mista[x] = (int(st) if (st or '').isdigit() else stav['strana'], stav['kapitola'], o, stav['text'])
                jdi(x, o, vnoreny or t in ('text:p', 'text:h', 'table:table'))
                if t in ('text:p', 'text:h') and s:
                    stav['text'] = s
        jdi(telo, None, False)

    def misto(self, e, okoli=True):
        """Popis místa: strana 3, kapitola „Tabulka“, u textu „Napětí…“"""
        if e is None:
            return ''
        if e not in self.mista:
            return _t('v záhlaví nebo zápatí')
        strana, kap, odst, pred = self.mista[e]
        r = [_t('strana %d') % strana] if self.zna_strany else []
        if kap:
            r.append(_t('kapitola „%s“') % zkrat(kap, 40))
        if okoli:
            s = cisty_text(odst).strip() if odst is not None else ''
            if s and s != kap:
                r.append(_t('u textu „%s“') % zkrat(s, 45))
            elif pred and pred != kap:
                r.append(_t('za textem „%s“') % zkrat(pred, 45))
        return ', '.join(r)

    def s_mistem(self, kde, e, okoli=False):
        m = self.misto(e, okoli)
        kde = zkrat(re.sub(r'\s+', ' ', kde).strip(), 60)
        return (m + ': ' + kde if not okoli else kde + ' – ' + m) if m and kde else m or kde

    def pozn(self, co, kde='', e=None, okoli=False):
        """Hlášení; e = prvek dokumentu, kterého se týká, okoli = připsat i text vedle něj."""
        self.upoz.setdefault(co, [])
        s = self.s_mistem(kde, e, okoli or not kde)
        if s:
            self.upoz[co].append(s)

    def popis_objektu(self, x):
        """obdélník 30 × 10 mm, „Tvar1“"""
        t = q(x).split(':')[1]
        geo = x.find(N('draw:enhanced-geometry'))
        druh = A(geo, 'draw:type', '') if geo is not None else ''
        jm = {'line': _t('čára'), 'connector': _t('spojovací čára'), 'rect': _t('obdélník'), 'ellipse': _t('elipsa'), 'circle': _t('kruh'), 'polyline': _t('lomená čára'),
              'polygon': _t('mnohoúhelník'), 'path': _t('křivka'), 'measure': _t('kóta'), 'g': _t('skupina tvarů'), 'control': _t('formulářový prvek'), 'caption': _t('popisek'),
              'custom-shape': _t('tvar'), 'frame': ''}.get(t, _t('kresba'))
        if t == 'custom-shape':
            jm = {'rectangle': _t('obdélník'), 'round-rectangle': _t('zaoblený obdélník'), 'ellipse': _t('elipsa'), 'line': _t('čára'),
                  'isosceles-triangle': _t('trojúhelník')}.get(druh, _t('šipka') if 'arrow' in druh else _t('bublina') if 'callout' in druh else 'text' if 'fontwork' in druh else jm)
        if A(x, 'svg:x1'):
            w, h = abs(mm(A(x, 'svg:x2')) - mm(A(x, 'svg:x1'))), abs(mm(A(x, 'svg:y2')) - mm(A(x, 'svg:y1')))
        else:
            w, h = mm(A(x, 'svg:width')), mm(A(x, 'svg:height'))
        cis = lambda x: ('%.0f' % x if x >= 1 or not x else '%.1g' % x).replace('.', ',' if Jazyk.kod == 'cs' else '.')
        r = (jm + (' %s × %s mm' % (cis(w), cis(h)) if w or h else '')).strip()
        n = A(x, 'draw:name', '')
        return r + ((', ' if r else '') + _t('„%s“') % n if n else '')

    def najdi_znak(self, znak):
        return next((x for x in self.content.iter() if q(x) in ('text:p', 'text:h') and znak in cisty_text(x)), None)

    def najdi_pismo(self, f):
        """První text v daném písmu a styl, ze kterého se písmo bere."""
        for x in self.content.iter():
            t = q(x)
            if t in ('text:p', 'text:h', 'text:span') and ''.join(x.itertext()).strip():
                rod = 'text' if t == 'text:span' else 'paragraph'
                if self.S.pismo(self.S(rod, A(x, 'text:style-name'), rod == 'paragraph')) == f:
                    st = next((j for j in self.S.predci(rod, A(x, 'text:style-name')) if not re.match(r'[PT]\d+$', j)), '')
                    return x, ceske_jmeno(st) if st else ''
        return None, ''

    def dopln_mista(self):
        """K hlášením z LaTeXu připíše, kde ve zdrojovém dokumentu hledat."""
        for co, s in self.upoz.items():
            if co.startswith('Znak chybí v písmu'):
                s[:] = [self.s_mistem(x, self.najdi_znak(x), True) for x in s]
            elif co.startswith('Písmo není'):
                for i, f in enumerate(s):
                    e, st = self.najdi_pismo(f.strip())
                    if e is not None:
                        s[i] = f + (_t(', styl „%s“') % st if st else '') + ' – ' + self.misto(e)

    def _scitat_mezery(self):
        """Writer mezery mezi odstavci sčítá, nebo (podle nastavení dokumentu) bere větší."""
        n = {}
        try:
            r = ET.fromstring(self.zip.read('settings.xml'))
            for x in r.iter():
                if x.tag.endswith('config-item'):
                    n[next((h for k, h in x.attrib.items() if k.endswith('}name')), '')] = (x.text or '').strip()
        except (KeyError, ET.ParseError):
            pass
        self.mez_nahore = n.get('AddParaTableSpacingAtStart', 'true') != 'false'
        self.tab_od_odsazeni = n.get('TabsRelativeToIndent', 'true') != 'false'
        return n.get('AddParaTableSpacing', 'true') != 'false'

    def _zaklad(self):
        """Styl, ve kterém je nejvíc běžného textu. Výpisy kódu se nepočítají, i kdyby jich byla většina."""
        self.jmeno_zakladu = 'Text body'

        def kod(jm):
            pr = [x.casefold() for x in self.S.predci('paragraph', jm)]
            return 'preformatted text' in pr or 'latex' in pr or any(x in pr for x in PREAMBULE) or self.je_mono(self.S('paragraph', jm))
        c = Counter()
        def pocitej(rod):
            for e in rod:
                if q(e) == 'text:p':
                    c[A(e, 'text:style-name')] += len(cisty_text(e))
                elif q(e) == 'text:section' and not A(e, 'text:name', '').startswith(wriset_citace.ODDIL):   # v krátkém textu by převážil seznam literatury
                    pocitej(e)
        pocitej(self.content.find('.//' + N('office:text')))
        if not any(n and not kod(jm) for jm, n in c.items()):   # běžný text je jen v seznamech
            for e in self.content.iter(N('text:list')):
                pocitej(y for x in e for y in x)
        for jm, n in c.most_common():
            if n and not kod(jm):
                self.jmeno_zakladu = next((x for x in self.S.predci('paragraph', jm) if not re.match(r'P\d+$', x)), jm)
                return self.S('paragraph', jm)
        for jm in ('Text_20_body', 'Standard'):            # v dokumentu je jen kód
            if ('paragraph', jm) in self.S.st:
                return self.S('paragraph', jm)
        return self.S('paragraph', c.most_common(1)[0][0] if c else 'Standard')

    # ---------- vložený kód LaTeXu (styl znaku nebo odstavce LaTeX)
    def je_latex(self, rodina, x, jmeno='latex'):
        if q(x) != ('text:span' if rodina == 'text' else 'text:p'):
            return False
        s = A(x, 'text:style-name')
        if (rodina, s, jmeno) not in self.latexy:
            self.latexy[rodina, s, jmeno] = any(j.casefold() in (jmeno if isinstance(jmeno, tuple) else (jmeno,)) for j in self.S.predci(rodina, s))
        return self.latexy[rodina, s, jmeno]

    def surovy(self, e):
        """Text beze změn; vrátí se jen to, co při psaní změnily automatické opravy Writeru."""
        s = []

        def jdi(x):
            s.append(re.sub(r'[ \t\r\n]+', ' ', x.text or ''))
            for y in x:
                t = q(y)
                if t == 'text:s':
                    s.append(' ' * int(A(y, 'text:c', '1')))
                elif t == 'text:tab':
                    s.append(' ')
                elif t == 'text:line-break':
                    s.append('\n')
                elif t not in ('text:note', 'office:annotation') and not t.startswith('draw:'):
                    jdi(y)
                s.append(re.sub(r'[ \t\r\n]+', ' ', y.tail or ''))
        jdi(e)
        return ''.join(s)

    @staticmethod
    def neopravuj(s):
        s = vycisti_kod(s)
        pomlcka = '--' if 'tikz' in s or not re.search(r'\$|\\\(|\\\[|\\begin\{', s) else '-'
        for a, b in (('\u201e', '"'), ('\u201c', '"'), ('\u201d', '"'), ('\u201a', "'"), ('\u2018', "'"), ('\u2019', "'"),
                     ('\u2013', pomlcka), ('\u2014', '---'), ('\u2212', '-'), ('\u2011', '-'), ('\u00a0', ' '), ('\u202f', ' '),
                     ('\u2026', '...'), ('\u00bd', '1/2'), ('\u00bc', '1/4'), ('\u00be', '3/4'),
                     ('\u200b', ''), ('\u2060', ''), ('\u00ad', '')):
            s = s.replace(a, b)
        return s

    # ---------- pojistka proti ztrátě textu
    def znacka(self, s, e=None):
        """Neviditelná značka na konci odstavce. Zapíše se, až když se strana opravdu uloží do PDF."""
        s = re.sub(r'\s+', ' ', s).strip()
        if not s or self.hrube:
            return ''
        self.texty.append((s, e))
        return r'\sazbaz{%d}' % (len(self.texty) - 1)

    def id_prvku(self, e):
        """Číslo prvku, který se nedělí mezi strany; při opakované sazbě zůstává stejné."""
        return self.cisla_prvku.get(e, 0)

    def uroven(self, e):
        return self.urovne.get(self.id_prvku(e), 0)

    def predci_prvku(self, n):
        """Čísla všech nedělitelných prvků, ve kterých prvek leží."""
        e, r = self.prvky.get(n), [n]
        while e is not None:
            e = self.rodice.get(e)
            if e is not None and q(e) in ('draw:frame', 'text:p', 'table:table') or \
                    e is not None and q(e).startswith('draw:'):
                r.append(self.cisla_prvku[e])
        return r

    def nevidene(self, telo):
        """Odstavce s textem, ke kterým se převod vůbec nedostal."""
        r = []

        def jdi(e):
            for x in e:
                t = q(x)
                if t in ('text:table-of-content', 'text:illustration-index', 'text:table-index', 'text:tracked-changes',
                         'office:annotation', 'text:alphabetical-index-source') or t.endswith('-source') or t.startswith('svg:'):
                    continue
                if t in ('text:p', 'text:h') and x not in self.videne and cisty_text(x).strip():
                    r.append((cisty_text(x).strip(), x))
                jdi(x)
        jdi(telo)
        return r

    def kus(self, kod, blok=False, e=None):
        """Odloží kód stranou a vrátí značku, kterou nahradí až hotový soubor."""
        kod = self.neopravuj(kod).strip()
        chyba = zkontroluj_kod(kod)
        if chyba:
            raise Chyba(_t('Chyba v kódu LaTeX, %s:\n\n%s%s') % (chyba, zkrat(kod), _t('\n\nMísto: ') + self.misto(e, False) if self.misto(e, False) else ''))
        self.mista_kodu.setdefault(kod, self.misto(e, False))
        self.pocet['vložených kódů LaTeXu'] += 1
        self.kody.append((kod, blok))
        return '\x03%d\x04' % (len(self.kody) - 1)

    def blok_latexu(self, odstavce):
        """Sousední odstavce stylu LaTeX tvoří jeden kód; prázdné řádky uvnitř rovnice by TeX odmítl."""
        self.videne.update(odstavce)
        r = '\n'.join(self.surovy(p) for p in odstavce)
        r = re.sub(r'(\\\[.*?\\\]|\$\$.*?\$\$|\\begin\{(%s)\}.*?\\end\{\2\})' % ROVNICE,
                   lambda m: re.sub(r'\n\s*(?=\n)', '', m[0]), r, flags=re.S)
        return self.kus(r, True, odstavce[0]) if r.strip() else ''

    def kod_bez_stylu(self, e):
        """Formátovaný text vložený do prázdného odstavce LaTeX přijde i se svým stylem a prázdný odstavec zůstane až za ním."""
        if e is None or q(e) not in ('text:p', 'text:list') or self.je_latex('paragraph', e):
            return
        p = [x for x in e.iter() if q(x) == 'text:p'][-1:]
        if p and re.search(r'\\(?:end|begin|frac|label|text)\s*\{|\\\]\s*$|\$\$\s*$|^\s*\$.*\$\s*$', self.surovy(p[0])):
            self.pozn('Vložený kód nemá styl LaTeX, vysázel se jako obyčejný text. Označte ho a zvolte WriSet: odstavec je kód LaTeX', '', p[0], True)

    def dosad(self, s):
        """Vrátí odložené kódy na místo a zapamatuje si, na kterých řádcích jsou."""
        out, r = [], 1
        s = s.replace('\x13', '').replace('\x15', '')
        s = re.sub('\x05(\\d+)\x06', self.cislo_kapitoly, s)
        for i, x in enumerate(re.split('\x03(\\d+)\x04', s)):
            if i % 2:
                kod, blok = self.kody[int(x)]
                x = kod
                if blok == 'preambule':
                    x += '\n'
                elif blok:
                    if re.match(r'\\\[|\$\$|\\begin\{(%s)\}' % ROVNICE, kod):
                        x = '\\sazbarovnice\n' + kod + '\n'
                    elif re.search("``|''|--|[a-zA-Z]'", kod):        # uvozovky, apostrof a pomlčky jako v LaTeXu
                        x = '\\sazbakod\n' + kod + '\n\\sazbakodkonec\n'
                    else:
                        x += '\n'
                else:                                      # každý kód na vlastním řádku, aby šla najít chyba
                    out.append('%\n')
                    r += 1
                    x += '\n' if re.search(r'(?<!\\)%', kod.split('\n')[-1]) else ''
                self.radky_kodu.append((r, r + x.count('\n'), kod))
            out.append(x)
            r += x.count('\n')
        return ''.join(out)

    def matematika(self, jaz, pismo):
        """Balíčky pro kód LaTeXu. Načtou se, jen když ho dokument obsahuje."""
        if not self.kody and not self.preambule:
            return ''
        p = pismo.lower()
        rada = [m for vzor, m in (('libertin', 'Libertinus Math'), ('termes|times|liberation serif|tinos', 'TeX Gyre Termes Math'),
                                  ('termes|times|liberation serif|tinos', 'STIX Two Math'), ('pagella|palatino', 'TeX Gyre Pagella Math'),
                                  ('bonum|bookman', 'TeX Gyre Bonum Math'), ('schola|century', 'TeX Gyre Schola Math'),
                                  ('dejavu', 'TeX Gyre DejaVu Math'), ('cambria|caladea', 'Cambria Math'), ('garamond', 'Garamond-Math'),
                                  ('stix', 'STIX Two Math')) if re.search(vzor, p)]
        r = '%% --- vložený LaTeX\n\\usepackage{amsmath}\n\\usepackage[mathrm=sym]{unicode-math}\n'
        for m in rada:
            r += '\\IfFontExistsTF{%s}{\\setmathfont{%s}}{' % (m, m)
        r += '\\setmathfont{latinmodern-math.otf}' + '}' * len(rada) + '\n'
        r += r"""\makeatletter
%% znaky z těchto balíků už unicode-math má, načtení by skončilo chybou
\@namedef{ver@amssymb.sty}{2099/01/01}\@namedef{ver@amsfonts.sty}{2099/01/01}
\newcommand\sazbarovnice{\par\nopagebreak\vskip-\parskip\nopagebreak
  \noindent\abovedisplayshortskip\abovedisplayskip\belowdisplayshortskip\belowdisplayskip\jot=2mm\relax}
"""
        if jaz != 'english':                               # desetinná čárka bez mezery: 3,14
            r += r"""\AtBeginDocument{\Umathcharnumdef\sazbacarka=\Umathcodenum`\,\relax\mathcode`\,="8000 }
\newcommand\sazbacarkab{\let\sazbacarkac\sazbacarka
  \@tfor\sazbacis:=0123456789\do{\expandafter\ifx\sazbacis\sazbadalsi\gdef\sazbacarkac{\mathord{\sazbacarka}}\fi}\sazbacarkac}
\begingroup\lccode`\~=`\,\lowercase{\endgroup\protected\def~}{\futurelet\sazbadalsi\sazbacarkab}
"""
        r += '\\makeatother\n'
        if self.preambule:
            kod = self.neopravuj('\n'.join(self.preambule)).strip()
            chyba = zkontroluj_kod(kod)
            if chyba:
                raise Chyba(_t('Chyba v odstavci LaTeX preambule, %s:\n\n%s') % (chyba, zkrat(kod)))
            self.kody.append((kod, 'preambule'))
            r += '\x03%d\x04' % (len(self.kody) - 1)
        return r

    # ---------- text uvnitř odstavce
    def _sloty(self, e, r, jaz=''):
        """Textové úseky odstavce v pořadí čtení (bez poznámek a rámečků) a jejich jazyk."""
        r.append((e, 'text', jaz))
        for x in e:
            if q(x) == 'text:s':
                x.set('_s', '1')
            if self.je_latex('text', x):
                r.append((None, 'X', jaz))                 # kód LaTeXu se neupravuje, jen drží místo
            elif q(x) not in ('text:note', 'office:annotation', 'text:s') and not q(x).startswith('draw:'):
                self._sloty(x, r, self.S('text', A(x, 'text:style-name')).get('language') or jaz if q(x) == 'text:span' else jaz)
            r.append((x, 'tail', jaz))
        return r

    def uprav_mezery(self, p):
        self.videne.add(p)
        sj = self._sloty(p, [], self.S('paragraph', A(p, 'text:style-name')).get('language') or self.jazyk)
        sl = [(e, a, 'X' if e is None else re.sub(r'[ \t\r\n]+', ' ', getattr(e, a) or '')) for e, a, _ in sj]
        s = ''.join(x[2] for x in sl)
        if self.kod:
            for e, a, t in sl:
                if e is not None:
                    setattr(e, a, t)
            return
        puvodni = s
        pevne = s.count('\u00a0')
        if pevne > 8 and pevne > 0.5 * (pevne + s.count(' ')):
            s = s.replace('\u00a0', ' ')
            self.pozn('Odstavec měl skoro všechny mezery nezlomitelné, nahradil jsem je běžnými', puvodni, p)
        if self.nast['mezery']:
            ces = [(self.jazyk if j in ('none', 'zxx', '') else j) in ('cs', 'sk') for _, _, j in sj]
            if len(set(ces)) == 1:
                s = pevne_mezery(s, ces[0])
            else:                                          # v odstavci je víc jazyků, každý úsek má svá pravidla
                a, b = pevne_mezery(s, True), pevne_mezery(s, False)
                s, i = '', 0
                for (_, _, x), c in zip(sl, ces):
                    s += (a if c else b)[i:i + len(x)]
                    i += len(x)
        assert len(s) == len(puvodni)
        i = 0
        for e, a, t in sl:
            if e is not None:
                setattr(e, a, s[i:i + len(t)])
            i += len(t)

    def tabulatory_kodu(self, p, v):
        """Tabulátory ve výpisu kódu jako mezery: písmo je neproporcionální, sloupce tak zůstanou pod sebou."""
        znak = (pt(v.get('font-size')) or 10) * 0.6 * 25.4 / 72
        krok = max(round((mm(v.get('tab-stop-distance'), 12.5) or 12.5) / znak), 1)
        za = sorted(max(round(x / znak), 1) for x, druh, _ in self.zarazky(A(p, 'text:style-name')) if druh == 'left' and x > 0)
        sl = [0]

        def jdi(e):
            sl[0] += len(e.text or '')
            for x in e:
                t = q(x)
                if t == 'text:tab':
                    n = next((z for z in za if z > sl[0]), None) or (sl[0] // krok + 1) * krok
                    x.set('_n', str(n - sl[0]))
                    sl[0] = n
                elif t == 'text:line-break':
                    sl[0] = 0
                elif t == 'text:s':
                    sl[0] += int(A(x, 'text:c', '1'))
                elif t not in ('text:note', 'office:annotation') and not t.startswith('draw:'):
                    jdi(x)
                sl[0] += len(x.tail or '')
        jdi(p)

    def obal(self, s, v, zakl):
        """Formátování znaků oproti okolí."""
        # mezery a tabulátory na okrajích patří ven, LaTeX by je po změně barvy nebo písma spolkl
        m = re.match('((?:\\\\quad \x15?|\\\\ |\\s)*)(.*?)((?:\\\\quad \x15?|\\\\ |\\s)*)$', s, re.S)
        if not m[2] or re.match('(?:\x0e[^\x0f]*\x0f\\s*)+$', m[2]):
            return s
        s = m[2]
        if s.endswith('\\') and m[3]:                     # konec příkazu \\ nerozdělit
            return m[1] + s + m[3]
        if self.je_mono(v) and not self.je_mono(zakl):
            s = '{%s %s}' % (self.pismo_prikaz(self.S.pismo(v), True), s)
        if v.get('font-weight', 'normal') != zakl.get('font-weight', 'normal'):
            s = (r'\textbf{%s}' if v.get('font-weight') in ('bold', '600', '700', '800', '900')
                 else r'\textmd{%s}') % s
        if v.get('font-style', 'normal') != zakl.get('font-style', 'normal'):
            s = (r'\textit{%s}' if v.get('font-style') in ('italic', 'oblique') else r'\textup{%s}') % s
        if v.get('font-variant', 'normal') != zakl.get('font-variant', 'normal'):
            s = r'\textsc{%s}' % s
        if v.get('text-underline-style', 'none') not in ('none', zakl.get('text-underline-style', 'none')):
            dr, dv = v['text-underline-style'], v.get('text-underline-type') == 'double'
            s = '\\%s{%s}' % ('uwave' if dr == 'wave' else 'uuline' if dv else 'dotuline' if dr == 'dotted' else 'dashuline' if 'dash' in dr else 'uline', s)
        if v.get('text-line-through-style', 'none') not in ('none', zakl.get('text-line-through-style', 'none')):
            s = r'\sout{%s}' % s
            self.skrt = True
        pol = v.get('text-position', '')
        if pol and pol != zakl.get('text-position', ''):
            if pol.startswith('super') or re.match(r'[1-9]\d*%', pol):
                s = r'\textsuperscript{%s}' % s
            elif pol.startswith(('sub', '-')):
                s = r'\textsubscript{%s}' % s
        ja, jb = v.get('language'), zakl.get('language')
        if ja != jb and ja in DELENI and jb in DELENI and re.search(r'(?<!\\)\b[^\W\d_]{5}', s) and not self.kod:
            s = r'\sazbajazyk{%s}{%s}' % (DELENI[ja], s)
        a, b = pt(v.get('font-size')), pt(zakl.get('font-size'))
        if a and b and abs(a - b) > 0.3:
            s = r'{\fontsize{%g}{%g}\selectfont %s}' % (a * self.pomer, a * self.pomer * 1.2, s)
        ba = v.get('color') or (('#FFFFFF' if self.tmave else '#000000') if zakl.get('color') else None)
        if ba and ba != zakl.get('color') and re.match(r'#[0-9a-fA-F]{6}$', ba) and (
                ba != '#000000' or self.tmave or re.match(r'#[0-9a-fA-F]{6}$', zakl.get('color', ''))):   # černé slovo v barevném odstavci
            s = r'\textcolor[HTML]{%s}{%s}' % (ba[1:].upper(), s)
        pro = prostrkani(v)
        if abs(pro - prostrkani(zakl)) > 0.02:
            s = r'\sazbaprostrk{%.2fpt}{%s}' % (pro, s)
        zv = zvyr(v)
        if zv != zvyr(zakl):                               # podklad patří i pod mezery na okrajích úseku
            zac = '' if '\\quad' in m[1] else m[1]
            return m[1][len(zac):] + r'\sazbazvyr{%s}{%s}' % (zv or '-', zac + s + m[3])
        return m[1] + s + m[3]

    # ---------- písma a neproporcionální text
    def je_mono(self, v):
        f = self.S.pismo(v)
        return bool(f) and (v.get('font-pitch') == 'fixed' or v.get('font-family-generic') == 'modern' and 'ono' in f
                            or self.S.pevna.get(v.get('font-name')) == 'fixed'
                            or bool(re.search(r'\b(Mono|Courier|Consolas|Menlo|Monaco)|Code\b', f)))

    def pismo_prikaz(self, f, mono=False):
        """Příkaz LaTeXu, který přepne na písmo f."""
        if f not in self.dalsi_pisma:
            self.dalsi_pisma[f] = ('\\pismo' + cislice(len(self.dalsi_pisma) + 1, 'A'), mono)
        return self.dalsi_pisma[f][0]

    def najdi(self, f, prikaz, mono=False):
        """Kód, který najde písmo f. Latin Modern se bere přímo ze souborů, v Writeru má jiný název než v TeXu."""
        m = re.match(r'(?:LM|Latin Modern) ?(Roman|Sans|Mono)\b', f, re.I)
        if m:
            rada = {'roman': ('lmroman10-regular', 'lmroman10-bold', 'lmroman10-italic', 'lmroman10-bolditalic'),
                    'sans': ('lmsans10-regular', 'lmsans10-bold', 'lmsans10-oblique', 'lmsans10-boldoblique'),
                    'mono': ('lmmono10-regular', 'lmmonolt10-bold', 'lmmono10-italic', 'lmmonolt10-boldoblique')}[m[1].lower()]
            if m[1].lower() == 'roman':                    # skloněné písmo, kapitálky a řezy pro větší velikosti
                if re.search(r'slant', f, re.I):
                    rada = ('lmromanslant10-regular', 'lmromanslant10-bold') + rada[2:]
                elif re.search(r'\bcaps', f, re.I):
                    rada = ('lmromancaps10-regular', rada[1], 'lmromancaps10-oblique', rada[3])
                elif re.search(r'\b12$', f):
                    rada = ('lmroman12-regular', 'lmroman12-bold', 'lmroman12-italic', rada[3])
                elif re.search(r'\b17$', f):
                    rada = ('lmroman17-regular', 'lmroman12-bold', 'lmroman12-italic', rada[3])
            return '\\sazbasoubor{%s}{%s.otf}{%s.otf}{%s.otf}{%s.otf}\n' % ((prikaz,) + rada)
        r = '\\najdi%s{%s}{%s}\n' % ('mono' if mono else 'pismo', f, prikaz)
        rezy = pisma_libreoffice().get(f, {})
        if 0 in rezy:                                      # písmo jen v LibreOffice: vezme se ze souborů vedle dokumentu
            jm = [self.soubor_pisma(rezy.get(i, rezy[0])) for i in range(4)]
            return '\\IfFontExistsTF{%s}{%s}{\\sazbasoubor{%s}{%s}{%s}{%s}{%s}}\n' % ((f, r.strip(), prikaz) + tuple(jm))
        return r

    def soubor_pisma(self, f):
        if not (self.prac / f.name).exists():
            shutil.copyfile(str(f), str(self.prac / f.name))
        return f.name

    def definice_pisem(self):
        return ''.join('\\newcommand%sdef{\\newfontfamily%s}\n' % (c, c) + self.najdi(f, c + 'def', mono)
                       for f, (c, mono) in self.dalsi_pisma.items())

    def radek(self, e, v, nadpis=False):
        """Obsah odstavce -> LaTeX."""
        T1 = T0 = (lambda s: tex(s).replace(' ', '\\ ')) if self.kod else tex
        zmena = {'uppercase': str.upper, 'lowercase': str.lower,
                 'capitalize': lambda s: re.sub(r"(?<![\w'’])\w", lambda m: m[0].upper(), s)}.get(v.get('text-transform'))
        kap = v.get('font-variant') == 'small-caps' and not nadpis
        if zmena or kap:
            # kapitálky označí malá písmena; písmo bez pravých kapitálek je dostane jako zmenšená velká
            zm = zmena or str
            T1 = lambda s: ''.join('\\sazbamale{%s}' % T0(x) if i % 2 else T0(x) for i, x in enumerate(re.split(MALA, zm(s)))) \
                if kap else T0(zm(s))
        # podtržení, přeškrtnutí, kapitálky a index nastavené celému odstavci; úseky textu je zdědí a smějí je zrušit
        T, u = T1, v
        if q(e) in ('text:p', 'text:h') and not nadpis:
            u = {k: x for k, x in v.items() if k not in CELY_ODST}
            if len(u) != len(v):
                T = lambda s: self.obal(T1(s), v, u) if s.strip() else T1(s)
        out = [T(e.text or '')]
        deti = list(e)
        for por, x in enumerate(deti):
            t = q(x)
            if self.je_latex('text', x):                   # sousední úseky jednoho kódu spojit
                self.rozdel = self.rozdel + self.surovy(x)
                if not x.tail and por + 1 < len(deti) and self.je_latex('text', deti[por + 1]):
                    continue
                kod, self.rozdel = self.rozdel, ''
                if kod.strip():
                    out.append(self.kus(kod, False, x))
            elif t == 'text:span':
                sv = self.S('text', A(x, 'text:style-name'), False)
                w = zdedit(dict(v), sv)
                tmave, zv = self.tmave, zvyr(sv)
                if nadpis:
                    w.pop('zvyrazneni', None)
                    w.pop('letter-spacing', None)
                    w['language'] = v.get('language')
                elif zv:                                   # automatická barva se řídí i podkladem ze zvýraznění
                    self.tmave = tmava(zv)
                    if 'color' not in w and self.tmave != tmave:
                        w['color'] = '#ffffff' if self.tmave else '#000000'
                obsah = self.radek(x, w, nadpis)
                self.tmave = tmave
                out.append(self.obal(obsah, w, u))
            elif t == 'text:a':
                o = self.odkaz(x, v, nadpis)               # podtržení odstavce se na odkaz nepřenáší
                out.append(o if u is v else self.obal(o, {k: h for k, h in v.items() if 'line' not in k}, {k: h for k, h in u.items() if 'line' not in k}))
            elif t == 'text:line-break':
                out.append(' ' if nadpis else r'\zlom\hbox{}' if self.kod else r'\zlom ')
            elif t == 'text:tab':
                if self.kod:
                    out.append('\\ ' * int(x.get('_n', '4')))
                else:                                      # \x15 = podtržený tabulátor, v řádku z něj bude čára
                    cara = v.get('text-underline-style', 'none') != 'none' and not nadpis
                    if por and q(deti[por - 1]) == 'text:line-break' and not (deti[por - 1].tail or '').strip() and not nadpis:
                        out.append(r'\hbox{}')              # mezeru za zalomením by TeX zahodil
                    out.append('\\quad \x15' if cara else r'\quad ')
            elif t == 'text:s':
                out.append('\\ ' * min(int(A(x, 'text:c', '1')), 200) if self.kod else ' ')
            elif t in ('text:bookmark', 'text:bookmark-start', 'text:reference-mark', 'text:reference-mark-start'):
                if A(x, 'text:name') in self.odkazy and not nadpis:
                    out.append(self.kotva(A(x, 'text:name')))
            elif t in ('text:bookmark-ref', 'text:reference-ref', 'text:sequence-ref', 'text:note-ref'):
                out.append(self.krizovy(x, v, nadpis))
            elif t == 'text:sequence':
                jm = A(x, 'text:ref-name')
                out.append((self.kotva(jm) if jm in self.odkazy and not nadpis else '') + T(self.poradi.get(x, ''.join(x.itertext()))))
            elif t == 'text:note':
                telo = x.find(N('text:note-body'))
                if nadpis:
                    out.append(T(x.tail or ''))
                    continue
                if A(x, 'text:note-class') == 'endnote':
                    self.pozn('Koncové poznámky jsou vysázené pod čarou', ' '.join(cisty_text(y) for y in telo) if telo is not None else '', x)
                jm = A(x, 'text:id')
                if telo is not None:
                    out.append(self.poznamka(telo, self.kotva(jm) if jm in self.odkazy else ''))
            elif t == 'draw:frame':
                if not nadpis:
                    s = self.ramec(x)
                    out.append('\x13%s\x13' % s if s and '\x0e' not in s and 'minipage' not in s else s)
            elif t == 'draw:a':                            # obrázek s odkazem
                s = '' if nadpis else self.radek(x, v)
                out.append(s if '\x0e' in s or not s.strip() else r'\href{%s}{%s}' % (tex_url(ascii_url(self.adresa(A(x, 'xlink:href', '')))), s))
            elif t == 'text:page-number':
                out.append(self.cislo_strany(x))
            elif t == 'text:page-count':
                out.append(r'\pageref*{sazba:konec}')
            elif t == 'text:chapter':
                rez = {'number': 1, 'plain-number': 1, 'name': 2}.get(A(x, 'text:display', 'name'), 0)
                rez = '%d %s' % (rez, {'uppercase': r'\let\sazbapisma\MakeUppercase', 'lowercase': r'\let\sazbapisma\MakeLowercase'}.get(v.get('text-transform'), ''))
                out.append(r'{\sazbakap=%s%s}' % (rez, r'\sazbaleva' if A(x, 'text:outline-level', '1') == '1' else r'\sazbaprava'))
            elif t in ('office:annotation', 'office:annotation-end', 'text:soft-page-break', 'text:bookmark-end',
                       'text:reference-mark-end', 'text:change', 'text:change-start', 'text:change-end',
                       'text:alphabetical-index-mark-end', 'text:toc-mark'):
                pass
            elif t in ('text:alphabetical-index-mark', 'text:alphabetical-index-mark-start'):
                if x in self.rej_znacky and not nadpis:
                    out.append(self.rej_kotva(x))
            elif t.startswith('draw:'):
                if not nadpis:
                    out.append(self.tvar(x))
            elif t == 'text:script':
                pass
            elif t == 'text:ruby-text':
                out.append(T(' (%s)' % ''.join(x.itertext())))
            else:                              # pole: datum, název, pořadí…
                out.append(self.obal(self.radek(x, v, nadpis), v, u))
            out.append(T(x.tail or ''))
        return ''.join(out)

    def poznamka(self, telo, kotva=''):
        """Poznámka pod čarou. V tabulce a rámečku by se její text ztratil, proto se tam odloží a vysází až za ním."""
        ulo = self.v_krabici, self.vtab, self.okoli, self.v_boxu, self.sirka
        nova, self.v_krabici, self.vtab, self.v_boxu = self.v_krabici, 1, 0, 1
        kod, self.kod = self.kod, False
        self.sirka = self.sirka_strany
        v = self.S('paragraph', 'Footnote')
        self.okoli = ((pt(v.get('font-size')) or 9), None)
        casti = []
        for p in telo:
            if q(p) in ('text:p', 'text:h'):
                casti.append(self.odst_text(p) + self.znacka(cisty_text(p), p))
            else:                                          # seznam nebo tabulka v poznámce
                casti.append(self.bloky([p], v_ramci=True).strip())
        self.v_krabici, self.vtab, self.okoli, self.v_boxu, self.sirka = ulo
        self.kod = kod
        self.pocet['poznámek pod čarou'] += 1
        # vzhled podle stylu Poznámka pod čarou, ne podle odstavce, ve kterém je poznámka ukotvená
        pre, f, ba = '', self.S.pismo(v), v.get('color', '')
        if ('paragraph', 'Footnote') in self.S.st:
            if f and f != self.S.pismo(self.zaklad) and self.nast['pismo'].lower() == 'dokument':
                pre += self.pismo_prikaz(f, self.je_mono(v)) + ' '
            if v.get('font-style') in ('italic', 'oblique'):
                pre += r'\itshape '
            if v.get('font-weight') in ('bold', '600', '700', '800', '900'):
                pre += r'\bfseries '
            if re.match(r'#[0-9a-fA-F]{6}$', ba) and ba != '#000000':
                pre += r'\color[HTML]{%s}' % ba[1:].upper()
        return r'\%s{%s%s%s}' % ('sazbapozna' if nova else 'footnote', pre, kotva, r'\par '.join(c for c in casti if c))

    def cislo_strany(self, x):
        f, posun = A(x, 'style:num-format'), A(x, 'text:page-adjust', '0')
        posun = int(posun) if re.match(r'-?\d+$', posun) else 0
        posun += {'previous': -1, 'next': 1}.get(A(x, 'text:select-page'), 0)
        if not posun and (not f or f not in 'aAiI1'):
            return r'\thepage{}'
        return r'\sazbacisstr{%s}{%d}' % (CISLA_STRAN.get(f, r'\sazbafmt'), posun)

    def klic(self, jm):
        k = re.sub(r'\W|\d', '', jm.rsplit('|', 1)[0]) if '|outline' in jm else jm
        if k not in self.citace:
            self.citace[k] = 'c%d' % (len(self.citace) + 1)
        return self.citace[k]

    def kotva(self, jm):
        k = self.klic(jm)
        return r'\sazbakotva{%s}' % k + (r'\label{s:%s}' % k if jm in self.s_cislem else '')

    def najdi_cile(self, telo):
        """Pořadí obrázků, tabulek a podobně, cíle křížových odkazů."""
        self.poradi, self.popisky, self.cisla_nadpisu, self.cekaji = {}, OrderedDict(), {}, []
        self.s_cislem, self.zname = set(), set()
        rodic = {}
        for p in telo.iter():
            if q(p) in ('text:p', 'text:h'):
                for x in p.iter():
                    if q(x) == 'text:sequence':
                        rodic[x] = p                       # platí nejbližší (vnořený) odstavec
        rady = OrderedDict()
        for x in telo.iter():
            t = q(x)
            if t == 'text:sequence':
                if not A(x, 'text:ref-name'):
                    x.set(N('text:ref-name'), 'wxporadi%d' % len(self.poradi))
                self.poradi[x] = ''.join(x.itertext())
                rady.setdefault(A(x, 'text:name', ''), []).append(x)
                self.popisky[A(x, 'text:ref-name')] = (x, rodic.get(x))
            elif t in ('text:bookmark', 'text:bookmark-start', 'text:reference-mark', 'text:reference-mark-start'):
                self.zname.add(A(x, 'text:name'))
            elif t == 'text:note':
                self.zname.add(A(x, 'text:id'))
                self.s_cislem.add(A(x, 'text:id'))
            elif t in ('text:bookmark-ref', 'text:reference-ref', 'text:sequence-ref') and A(x, 'text:reference-format') == 'page':
                self.s_cislem.add(A(x, 'text:ref-name'))
        self.zname |= set(self.popisky)
        # tabulky, obrázky, rámečky a oddíly, na které vede odkaz (Vložit → Hypertextový odkaz → Dokument → Cíl)
        self.cile = {}
        for x in telo.iter():
            druh = {'table:table': 'table', 'text:section': 'region', 'draw:frame': 'frame' if x.find(N('draw:text-box')) is not None else 'graphic'}.get(q(x))
            jm = '%s|%s' % (A(x, 'table:name') or A(x, 'text:name') or A(x, 'draw:name'), druh)
            if druh and jm in self.odkazy:
                self.cile[x] = jm
                self.zname.add(jm)
        for jm, r in rady.items():                         # Writer čísla někdy nepřepočítá
            jednoduche = all(re.sub(r'\s|ooow:', '', A(x, 'text:formula', '')) == re.sub(r'\s', '', jm) + '+1'
                             and A(x, 'style:num-format', '1') == '1' for x in r)
            if jednoduche and sorted(self.poradi[x] for x in r) != sorted(str(i + 1) for i in range(len(r))) \
                    and all(re.match(r'\d*$', self.poradi[x]) for x in r):
                for i, x in enumerate(r):
                    self.poradi[x] = str(i + 1)
                self.pozn('Popisky měly ve Writeru zastaralá čísla, v PDF jsou přečíslované', jm)

    def cast_popisku(self, jm, druh):
        """Obrázek 3 | 3 | text popisku | celý popisek"""
        x, p = self.popisky[jm]
        cis = self.poradi[x]
        if druh == 'value' or p is None:
            return cis
        pred, po, za = [], [], [False]

        def jdi(e):
            for y in e:
                if y is x:
                    za[0] = True
                elif q(y) not in ('text:note', 'office:annotation') and not q(y).startswith('draw:'):
                    (po if za[0] else pred).append(' ' if q(y) == 'text:s' else self.poradi.get(y, y.text or ''))
                    if y not in self.poradi:
                        jdi(y)
                (po if za[0] else pred).append(y.tail or '')
        pred.append(p.text or '')
        jdi(p)
        pred, po = (re.sub(r'\s+', ' ', ''.join(s)) for s in (pred, po))
        if druh == 'category-and-value':
            return (pred + cis).strip() if re.match(r'[\w\s.]{1,30}$', pred) else None
        if druh == 'caption':
            return re.sub(r'^[\s:.–-]+', '', po).strip()
        return (pred + cis + po).strip()

    def krizovy(self, x, v, nadpis):
        """Křížový odkaz: číslo strany, obrázku nebo kapitoly podle skutečného stavu v PDF."""
        jm, druh = A(x, 'text:ref-name', ''), A(x, 'text:reference-format', '')
        ulozeny = self.radek(x, v, nadpis)
        if jm not in self.zname:
            self.pozn('Křížový odkaz nemá cíl (cíl byl nejspíš smazaný nebo skrytý)', ''.join(x.itertext()), x, True)
            return ulozeny
        k = self.klic(jm)
        if nadpis:                                         # do obsahu a záložek smí jen čistý text
            if druh == 'page':
                return r'\getpagerefnumber{s:%s}' % k
            if jm in self.popisky and druh in ('value', 'category-and-value', 'caption', 'text'):
                c = self.cast_popisku(jm, druh)
                return tex(pevne_mezery(c)) if c else ulozeny
            if druh in ('chapter', 'number', 'number-all-superior'):
                self.cekaji.append((jm, druh, ulozeny))
                return '\x05%d\x06' % (len(self.cekaji) - 1)
            return ulozeny
        if druh == 'page':
            return r'\pageref{s:%s}' % k
        s = ulozeny
        if q(x) == 'text:note-ref' and druh != 'direction':
            s = r'\ref*{s:%s}' % k
        elif jm in self.popisky and druh in ('value', 'category-and-value', 'caption', 'text'):
            c = self.cast_popisku(jm, druh)
            s = tex(pevne_mezery(c)) if c else ulozeny
        elif druh in ('chapter', 'number', 'number-all-superior'):
            self.cekaji.append((jm, druh, ulozeny))
            s = '\x05%d\x06' % (len(self.cekaji) - 1)
        return r'\hyperlink{%s}{%s}' % (k, s)

    def cislo_kapitoly(self, m):
        """Čísla kapitol jsou známá až po převodu celého dokumentu."""
        jm, druh, ulozeny = self.cekaji[int(m[1])]
        c = self.cisla_nadpisu.get(jm, '').strip().rstrip('.')
        u = ulozeny.strip().rstrip('.')
        if not c or c == u or u and (c.endswith('.' + u) and druh == 'number' or c.startswith(u + '.') and druh == 'chapter'):
            return ulozeny                                 # Writer smí ukázat jen část čísla
        return c

    def odkaz(self, x, v, nadpis):
        h = A(x, 'xlink:href', '')
        cisty = ''.join(x.itertext()).replace('\u200b', '').replace('\u2060', '').strip()
        if nadpis:
            return self.radek(x, v, nadpis)
        if not h or h.startswith('#') and h[1:] not in self.zname and '|outline' not in h:
            if h:
                self.pozn('Odkaz uvnitř dokumentu nemá cíl', cisty, x, True)
            return self.cisty_radek(x, v)
        if h.startswith('#'):
            return r'\hyperlink{%s}{%s}' % (self.klic(h[1:]), self.cisty_radek(x, v))
        h = self.adresa(h)
        if re.match(r'(https?://|www\.)\S+$', cisty):
            return r'\href{%s}{\nolinkurl{%s}}' % (tex_url(ascii_url(h)), tex_url(cisty))
        return r'\href{%s}{%s}' % (tex_url(ascii_url(h)), self.cisty_radek(x, v))

    def adresa(self, h):
        """Relativní odkaz na soubor Writer počítá zevnitř souboru .odt; v PDF musí platit od složky, kde leží PDF."""
        if self.kde and not re.match(r'[a-zA-Z][a-zA-Z0-9+.-]*:|/', h):
            c, hn, kot = h.partition('#')
            odt, pdf = self.kde
            cil = os.path.normpath(os.path.join(odt, unquote(c)))
            h = quote(os.path.relpath(cil, os.path.dirname(pdf))) + hn + kot
        return h

    def cisty_radek(self, x, v):
        """Text odkazu bez barvy a podtržení ze stylu odkazu."""
        r = self.radek(x, v)
        return re.sub(r'\\textcolor\[HTML\]\{\w+\}|\\(?:u|uu|dotu|dashu)line(?=\{)|\\uwave(?=\{)', '', r)

    def odst_text(self, p):
        self.uprav_mezery(p)
        pred, t, za = self.rozdel_bloky(self.radek(p, self.S('paragraph', A(p, 'text:style-name'))).strip())
        return ''.join(self.blok_ramu(*b) for b in pred) + t + ''.join(self.blok_ramu(*b) for b in za)

    # ---------- obrázky a rámečky
    @staticmethod
    def zabal(umist, obsah):
        """Obrázek nebo rámeček, který stojí na vlastním řádku. O místě rozhodne až odstavec."""
        return '\x0e%s\x10%s\x0f' % (umist, obsah)

    @staticmethod
    def rozdel_bloky(t):
        """Vyjme z odstavce samostatné obrázky a rámečky: (před textem, text, za textem)."""
        pred, za = [], []
        while True:
            m = re.search('\x0e([^\x10]*)\x10([^\x0e\x0f]*)\x0f', t)
            if not m:
                return pred, t, za
            zac = re.sub(r'\\[a-zA-Z]+\*?(?:\[[^\]]*\]\{\w*\})?|[{}\s~\\]', '', t[:m.start()])
            (za if zac else pred).append((m[1], m[2]))
            t = t[:m.start()] + t[m.end():]

    def obtekani(self, f):
        """Má text ve Writeru objekt obtékat? Vrátí stranu objektu (l, r) a mezeru k textu, jinak None."""
        gs = self.S('graphic', A(f, 'draw:style-name'))
        w = gs.get('wrap', 'none')
        if self.sl or not self.nast['obtekani'] or w in ('none', 'run-through') or self.vtab or self.v_boxu or self.v_krabici or self.v_plov \
                or A(f, 'text:anchor-type', 'paragraph') not in ('paragraph', 'char') or self.uroven_nad(f):
            return None
        sir = mm(A(f, 'svg:width'))
        if not sir and f.find(N('draw:text-box')) is not None:
            sir = mm(A(f.find(N('draw:text-box')), 'fo:min-width'))
        if not sir or self.sirka - sir < max(35, self.sirka * 0.25):
            return None                                    # vedle objektu by zbyl příliš úzký sloupec
        um = self.umisteni(f, gs, sir)
        if w in ('left', 'right'):                         # text jen vlevo = objekt stojí vpravo
            kde = 'r' if w == 'left' else 'l'
        elif um in ('left', 'right'):
            kde = um[0]
        elif um == 'center':
            return None
        else:                                              # odsazení zleva: blíž ke kterému okraji
            x, volno = float(um[:-2]), self.sirka - sir
            if min(x, volno - x) > 12:
                return None
            kde = 'l' if x < volno / 2 else 'r'
        return kde, max(mm(gs.get('margin-right' if kde == 'l' else 'margin-left')), 2.5)

    @staticmethod
    def blok_ramu(umist, obsah):
        if umist.startswith('obtek'):
            umist = 'left' if umist[5] == 'l' else 'right'
        if umist == 'dole':
            return '\\par\\vspace*{\\fill}\n{\\parskip=0pt\\relax\n%s}' % obsah
        if umist == 'volne':                               # rámeček delší než strana se láme jako běžný text
            return '\\par\n%s\\par ' % obsah
        pr = {'left': '\\raggedright\\noindent ', 'right': '\\raggedleft\\noindent ', 'center': '\\centering '}.get(
            umist, '\\raggedright\\noindent\\hspace*{%s}' % umist)
        return '\\par{%s%s\\par}' % (pr, obsah)

    def umisteni(self, f, gs, sirka):
        """Vodorovné umístění obrázku nebo rámečku podle stylu: left, right, center nebo odsazení zleva."""
        h, vuci = gs.get('horizontal-pos', 'center'), gs.get('horizontal-rel', 'paragraph')
        volno = self.sirka - sirka
        if volno < 0.5:
            return 'center'
        if h in ('left', 'right', 'center'):
            return h
        if h in ('inside', 'outside'):
            return 'left' if h == 'inside' else 'right'
        x = mm(A(f, 'svg:x'))
        if vuci.startswith('page') and 'content' not in vuci and 'margin' not in vuci:
            x -= self.okraj_vlevo                          # poloha měřená od kraje papíru
        x = min(max(x, 0), volno)
        return 'left' if x < 0.5 else 'right' if volno - x < 0.5 else '%.2fmm' % x

    @staticmethod
    def cara(h):
        """Čára z Writeru „0.5pt solid #f10d0c“ -> (tloušťka v bodech, barva, druh), nebo None."""
        if not h or h in ('none', 'hidden'):
            return None
        t, b = re.search(r'([\d.]+)(pt|mm|cm|in)', h), re.search(r'#([0-9a-fA-F]{6})', h)
        w = mm(t[0]) / 25.4 * 72.27 if t else 0.5
        if w <= 0:
            return None
        druh = 'dashed' if re.search('dash', h) else 'dotted' if 'dot' in h else \
            'double' if re.search('double|groove|ridge|inset|outset|thin|thick', h) else 'solid'
        return round(max(w, 0.3), 2), b[1].upper() if b else '000000', druh

    @staticmethod
    def lua_cara(c):
        return '{%g,"%s","%s"%s}' % (c[:3] + (',' + Prevod.lua_cara(c[3]) if len(c) > 3 else '',)) if c else 'false'

    def krabice(self, obsah, okraj, cary, pozadi):
        """Obsah s okrajem, čarami a pozadím; pořadí stran: nahoře, vpravo, dole, vlevo."""
        return '\\sazbakrabice{{okraj={%s},cary={%s},pozadi=%s}}{%s}' % (
            ','.join('%.2f' % x for x in okraj), ','.join(self.lua_cara(c) for c in cary),
            '"%s"' % pozadi if pozadi else 'nil', obsah)

    def vzhled_ramu(self, gs):
        """Okraje, čáry a pozadí obrázku nebo rámečku: (okraj, čáry, pozadí, místo vodorovně, svisle)."""
        st = ('top', 'right', 'bottom', 'left')
        cary = [self.cara(gs.get('border-' + s)) for s in st]
        poz = gs.get('background-color', 'transparent')
        if not re.match(r'#[0-9a-fA-F]{6}$', poz) or gs.get('fill') == 'none' or gs.get('background-transparency') == '100%':
            poz = ''
        okraj = [mm(gs.get('padding-' + s)) if any(cary) or poz else 0 for s in st]
        t = [c[0] * 0.3515 if c else 0 for c in cary]
        return okraj, cary, poz[1:].upper(), okraj[1] + okraj[3] + t[1] + t[3], okraj[0] + okraj[2] + t[0] + t[2]

    def obsah_ramu(self, prvky, sirka):
        """Odstavce uvnitř rámečku nebo tvaru, vysázené na danou šířku."""
        ulo = self.pred, self.kod, self.prazdne, self.sirka
        self.pred, self.kod, self.prazdne, self.sirka = ('jine', '', 0), False, 0, min(sirka, self.sirka)
        self.v_boxu += 1
        self.v_krabici += 1
        telo = self.bloky(prvky, v_ramci=True)
        self.v_krabici -= 1
        self.v_boxu -= 1
        self.pred, self.kod, self.prazdne, self.sirka = ulo
        return telo

    def cil(self, x, nahore=None):
        """Cíl odkazu na tabulku nebo oddíl (stojí mezi odstavci), u obrázku a rámečku u jeho horního okraje."""
        if x not in self.cile:
            return ''
        k = self.klic(self.cile[x])
        return r'\par\hypertarget{%s}{}\nobreak ' % k if nahore is None else r'\raisebox{%.0fmm}[0pt][0pt]{\hypertarget{%s}{}}' % (nahore, k)

    def ramec(self, f):
        """Obrázek nebo textový rámeček. Co není ukotvené jako znak, vrátí se zabalené jako samostatný blok."""
        gs = self.S('graphic', A(f, 'draw:style-name'))
        kotveni = A(f, 'text:anchor-type', 'paragraph')
        box, img = f.find(N('draw:text-box')), f.findall(N('draw:image'))
        okraj, cary, poz, mx, my = self.vzhled_ramu(gs)
        ozdoba = any(cary) or poz
        obt = self.obtekani(f)
        obt = 'obtek%s%.2f' % obt if obt else ''
        w, h = mm(A(f, 'svg:width')) or mm(A(box, 'fo:min-width') if box is not None else ''), mm(A(f, 'svg:height'))
        zalomeni = '\\sazbapozt ' if not self.v_krabici else ''
        if box is not None:
            dole = gs.get('vertical-pos') == 'bottom' and 'page' in gs.get('vertical-rel', '')
            cela = not w or A(f, 'style:rel-width') or w >= self.sirka
            sirka = self.sirka if cela else w
            volne = self.uroven(f) and not self.v_plov
            if volne:
                ulo, self.pred = self.pred, ('jine', '', 0)
                telo = self.bloky(list(box), v_ramci=True)
                self.pred = ulo
                self.pozn('Textový rámeček delší než strana jsem vysázel jako běžný text', ' '.join(cisty_text(y) for y in box), f)
                return self.zabal('volne', telo)
            tmave, self.tmave = self.tmave, tmava(poz) if poz else self.tmave
            telo = self.obsah_ramu(list(box), sirka - mx)
            self.tmave = tmave
            self.pocet['textových rámečků'] += 1
            if dole:
                return self.zabal('dole', telo + zalomeni)
            if not any(self.je_popisek(y) for y in box.iter(N('text:p'))) and kotveni != 'as-char':
                self.pozn('Textový rámeček je vysázený v místě, kde je ukotven', ' '.join(cisty_text(y) for y in box), f)
            r = '\\begin{minipage}{%s}\\sazbaid{%d}\n%s\\end{minipage}' % (
                r'\linewidth' if cela and not ozdoba else '%.2fmm' % (sirka - mx), self.id_prvku(f), telo)
            r = (self.krabice(r, okraj, cary, poz) if ozdoba else r) + zalomeni
            r = self.cil(f, h or 5) + r
            return r if kotveni == 'as-char' else self.zabal(obt or self.umisteni(f, gs, sirka), r)
        if f.find(N('draw:object')) is not None or f.find(N('draw:object-ole')) is not None:
            self.pozn('Vložený objekt (vzorec, graf) nebyl převeden', self.popis_objektu(f), f, True)
            return r'\fbox{\textbf{%s}}' % _t('OBJEKT')
        if not img:
            text = ''.join(f.itertext()).strip()
            if f.find(N('table:table')) is not None:
                return self.zabal('left', self.obsah_ramu(list(f), self.sirka) + zalomeni)
            self.pozn('Neznámý objekt byl vynechán', text or self.popis_objektu(f), f, True)
            return ''
        # Writer ukládá k SVG i náhradní PNG; přednost má SVG
        img.sort(key=lambda i: not A(i, 'xlink:href', '').lower().endswith(('.svg', '.pdf')))
        pred = OrderedDict((k, list(x)) for k, x in self.upoz.items())
        for i in img:                                      # když je obrázek vadný, zkusí se náhradní
            cesta = A(i, 'xlink:href', '')
            jm = self.obrazek(cesta, f)
            if jm:
                self.upoz = pred
                if self.bez_svg and i is not img[0]:
                    self.upoz.setdefault('Místo obrázku SVG je v PDF jeho náhrada s nižším rozlišením, není čím ho převést', []).append(self.bez_svg)      # rada celá, bez zkrácení
                    self.pozn('Místo obrázku SVG je v PDF jeho náhrada s nižším rozlišením, není čím ho převést', self.popis_objektu(f), f, True)
                break
        if not jm:
            return r'\fbox{\textbf{%s}}' % _t('CHYBÍ OBRÁZEK')
        if cesta in self.prazdne_svg:
            self.pozn('Obrázek SVG je po převodu prázdný, v PDF není nic vidět', self.popis_objektu(f), f, True)
        if w <= 0 or h <= 0:                               # rozměr v dokumentu chybí: vezme se skutečná velikost
            r = self.rozmery.get(cesta) or (40, 30)
            w, h = (w, w * r[1] / r[0]) if w > 0 else (h * r[0] / r[1], h) if h > 0 else r
        if w < 0.8 or h < 0.8:
            self.pozn('Obrázek je menší než 1 mm, zkontrolujte, jestli není v dokumentu omylem', self.popis_objektu(f), f, True)
        self.pocet['kreseb a grafů' if f.get('kresba') else 'obrázků'] += 1
        rod = self.rodice.get(f)
        if f.get('kresba') and rod is not None and any(q(y) == 'draw:frame' and not y.get('kresba') and y.find(N('draw:image')) is not None for y in rod):
            self.pozn('Kresba u obrázku stojí v PDF samostatně, ne přes obrázek (spojte je ve Writeru do jednoho obrázku)', self.popis_objektu(f), f, True)
        w, h = max(w - mx, min(w, 1)), max(h - my, min(h, 1))
        if w > self.sirka - mx:
            h, w = h * (self.sirka - mx) / w, self.sirka - mx
        # vyšší než strana: zmenšit; když se strana i tak nevejde (dlouhý popisek), zkusit to znovu s menším
        meze = self.vyska * (0.9 if self.v_plov == 'popisek' else 0.97) * 0.8 ** self.uroven_nad(f) - my
        if h > meze:
            self.pozn('Obrázek vyšší než strana jsem zmenšil', self.popis_objektu(f), f, True)
            w, h = w * meze / h, meze
        wo, ho, uhel = w, h, 0.0                           # rozměr před otočením
        if f.get('otoceni'):
            uhel, wo, ho = (float(c) for c in f.get('otoceni').split())
            a = math.radians(uhel)
            k = min(w / (wo * abs(math.cos(a)) + ho * abs(math.sin(a))), h / (wo * abs(math.sin(a)) + ho * abs(math.cos(a))))
            wo, ho = wo * k, ho * k
        vyr = self.vyrez(gs, cesta, wo, ho, f)
        r = r'%s[width=%.2fmm,height=%.2fmm]%s{%s}' % (r'\sazbavyrez' if vyr else r'\includegraphics', wo, ho, vyr, jm)
        zrc = gs.get('mirror', 'none').split()
        zrc = ('h' if 'horizontal' in zrc else '') + ('v' if 'vertical' in zrc else '')
        if uhel or zrc:
            r = r'\sazbaotoc[width=%.2fmm,height=%.2fmm]{%g}{%s}{%s}' % (w, h, uhel, zrc, r)
        r = r'{\sazbaid{%d}%s}' % (self.id_prvku(f), r)
        if ozdoba:
            r = self.krabice(r, okraj, cary, poz)
        dolu = h + mm(A(f, 'svg:y')) if f.get('kresba') and kotveni == 'as-char' and A(f, 'svg:y') else 0
        if 0.1 < dolu < h:                                 # vzorec stojí na účaří řádku, ne na něm celý
            r = r'\raisebox{-%.2fmm}{%s}' % (dolu, r)
        r = self.cil(f, h) + r
        return r if kotveni == 'as-char' else self.zabal(obt or self.umisteni(f, gs, w + mx), r)

    def uroven_nad(self, e):
        n = 0
        while e is not None:
            n = max(n, self.uroven(e))
            e = self.rodice.get(e)
        return n

    def tvar(self, x):
        """Kreslený tvar: kresbu neumíme, ale text a obrázky z něj se ztratit nesmí (tak ukládá textová pole Word)."""
        if q(x) == 'draw:g' and not any(q(y) == 'draw:frame' or q(y) == 'text:p' and cisty_text(y).strip() for y in x.iter()):
            self.pozn('Kresbu z Writeru neumím převést, v PDF chybí (nahraďte ji obrázkem SVG)', self.popis_objektu(x), x, True)
            return ''
        if q(x) in ('draw:g', 'draw:a'):
            return ''.join(self.ramec(y) if q(y) == 'draw:frame' else self.tvar(y) for y in x
                           if q(y).startswith('draw:') and q(y) != 'draw:glue-point')
        if q(x) == 'draw:frame':
            return self.ramec(x)
        prvky = [y for y in x if q(y) in ('text:p', 'text:list', 'text:h')]
        if not any(cisty_text(y).strip() or y.find('.//' + N('draw:frame')) is not None for y in prvky):
            self.pozn('Kresbu z Writeru neumím převést, v PDF chybí (nahraďte ji obrázkem SVG)', self.popis_objektu(x), x, True)
            return ''
        self.pozn('Z kresleného tvaru jsem převzal jen text', ' '.join(cisty_text(y) for y in prvky), x)
        gs = self.S('graphic', A(x, 'draw:style-name'))
        w = mm(A(x, 'svg:width'))
        sirka = self.sirka if not w or w > self.sirka else max(w, 15)
        barva = gs.get('stroke-color', '#000000')
        cary = [None if gs.get('stroke', 'solid') == 'none' or not re.match('#[0-9a-fA-F]{6}$', barva) else (
            round(max(mm(gs.get('stroke-width')) / 25.4 * 72.27, 0.4), 2), barva[1:].upper(), 'solid')] * 4
        poz = gs.get('fill-color', '')
        poz = poz[1:].upper() if gs.get('fill') == 'solid' and re.match('#[0-9a-fA-F]{6}$', poz) else ''
        okraj = [mm(gs.get('padding-' + s), 1.25 if s in ('top', 'bottom') else 2.5) if poz or cary[0] else 0
                 for s in ('top', 'right', 'bottom', 'left')]
        vnitrek = sirka - okraj[1] - okraj[3] - (2 * cary[0][0] * 0.3515 if cary[0] else 0)
        if self.uroven(x) and not self.v_plov:
            ulo, self.pred = self.pred, ('jine', '', 0)
            telo = self.bloky(prvky, v_ramci=True)
            self.pred = ulo
            return self.zabal('volne', telo)
        tmave, self.tmave = self.tmave, tmava(poz) if poz else self.tmave
        telo = self.obsah_ramu(prvky, vnitrek)
        self.tmave = tmave
        r = self.krabice('\\begin{minipage}{%.2fmm}\\sazbaid{%d}\n%s\\end{minipage}' % (vnitrek, self.id_prvku(x), telo), okraj, cary, poz)
        r += '\\sazbapozt ' if not self.v_krabici else ''
        return r if A(x, 'text:anchor-type') == 'as-char' else self.zabal(self.umisteni(x, gs, sirka), r)

    def vyrez(self, gs, cesta, w, h, f):
        """Oříznutí obrázku (Vlastnosti → Oříznout): posun zleva a shora a velikost celého obrázku v měřítku výřezu."""
        m = re.match(r'rect\((.*)\)', gs.get('clip', ''))
        o = [mm(x) for x in re.split(r'[,\s]+', m[1].strip())] if m else []
        if len(o) != 4 or max(abs(x) for x in o) < 0.005:
            return ''
        t, r, b, l = o                                     # v mm původní velikosti obrázku
        W, H = self.rozmery.get(cesta) or (0, 0)
        if W - l - r < 0.001 or H - t - b < 0.001:
            self.pozn('Oříznutí obrázku se nepodařilo převést, je vidět celý', self.popis_objektu(f), f, True)
            return ''
        kx, ky = w / (W - l - r), h / (H - t - b)
        return '{%.3fmm}{%.3fmm}{%.3fmm}{%.3fmm}' % (l * kx, t * ky, W * kx, H * ky)

    def obrazek(self, cesta, f=None):
        if cesta in self.obr:
            return self.obr[cesta]
        pr = Path(cesta).suffix.lower()
        jm = 'obr%03d' % (len(self.obr) + 1)
        try:
            data = self.kresby.get(cesta) or self.zip.read(cesta)
        except KeyError:
            self.pozn('Obrázek není uložený v dokumentu (je jen odkazem na soubor)', cesta, f, True)
            return None
        (self.prac / 'obr').mkdir(exist_ok=True)
        data, pr = pozna_obrazek(data, pr)
        self.rozmery[cesta] = rozmer_obrazku(data, pr)
        if not obrazek_cely(data, pr):
            self.pozn('Obrázek je poškozený, v PDF je místo něj rámeček', self.popis_objektu(f) if f is not None else cesta, f, True)
            self.obr[cesta] = None
        elif pr in ('.png', '.jpg', '.pdf', '.svg'):
            (self.prac / 'obr' / (jm + pr)).write_bytes(data)
            self.obr[cesta] = 'obr/' + jm + ('.pdf' if pr == '.svg' else pr)
            if pr == '.svg' and not self.preved_svg(self.prac / 'obr' / (jm + pr)):
                if self.bez_svg:
                    self.upoz.setdefault('Obrázky SVG, kresby, grafy a vzorce z editoru Math v PDF chybí, není čím je převést', []).append(self.bez_svg)      # rada celá, bez zkrácení
                    self.pozn('Obrázky SVG, kresby, grafy a vzorce z editoru Math v PDF chybí, není čím je převést', self.popis_objektu(f) if f is not None else cesta, f, True)
                else:
                    self.pozn('Obrázek SVG se nepodařilo převést, v PDF je místo něj rámeček', self.popis_objektu(f) if f is not None else cesta, f, True)
                self.obr[cesta] = None
            elif pr == '.svg' and prazdne_pdf((self.prac / 'obr' / (jm + '.pdf')).read_bytes()):
                self.prazdne_svg.add(cesta)
        elif self.na_png(data, pr, jm):
            self.obr[cesta] = 'obr/' + jm + '.png'
            if not self.rozmery[cesta]:
                self.rozmery[cesta] = rozmer_obrazku((self.prac / 'obr' / (jm + '.png')).read_bytes(), '.png')
        else:
            if pr in FORMATY:
                pr += _t(' bez programu ImageMagick') + ' (%s)' % prikaz_instalace('imagemagick')
            self.pozn('Formát obrázku %s neumím převést' % pr, self.popis_objektu(f) if f is not None else cesta, f, True)
            self.obr[cesta] = None
        return self.obr[cesta]

    def na_png(self, data, pr, jm):
        """GIF, BMP, TIFF a WebP převede na PNG, pokud je v systému ImageMagick nebo knihovna Pillow."""
        if pr not in FORMATY:
            return False
        cil = self.prac / 'obr' / (jm + '.png')
        if cil.exists():
            return True
        zdroj = self.prac / ('puvodni' + pr)
        zdroj.write_bytes(data)
        try:
            from PIL import Image
            with Image.open(str(zdroj)) as o:
                o.convert('RGBA' if 'transparency' in o.info or o.mode in ('RGBA', 'LA', 'PA') else 'RGB').save(str(cil))
        except Exception:
            prog = shutil.which('magick') or not WINDOWS and shutil.which('convert')     # convert je ve Windows převod disku
            if prog:
                program([prog, str(zdroj) + '[0]', str(cil)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
        zdroj.unlink()
        return cil.exists()

    def otisk_svg(self, data):
        return hashlib.sha256(self.svg_znak + data).hexdigest()[:32]

    def svg_z_davky(self, soubor, ink):
        """PDF obrázku z minulého převodu, nebo z hromadného převodu všech SVG v dokumentu; jinak None."""
        slozka = self.prac / 'svg'
        if self.svg_znak is None:
            # jiný Inkscape nebo nově nainstalovaná písma mohou dát jiný obrázek
            self.svg_znak = repr([ink, VERZE] + [x.stat().st_mtime_ns for x in [Path(ink)] + slozky_pisem()]).encode('utf8')
            self.svg_pamet = mezipamet('svg') if WINDOWS or os.environ.get('WRISET_PAMET_SVG') else None
            slozka.mkdir(exist_ok=True)
            self.davka_svg(slozka, ink)
        jm = self.otisk_svg(soubor.read_bytes()) + '.pdf'
        for d in (slozka, self.svg_pamet):
            f = d / jm if d else None
            try:
                if f and f.stat().st_size:
                    if d is self.svg_pamet:
                        os.utime(str(f))
                    return f
            except OSError:
                pass
        return None

    def davka_svg(self, slozka, ink):
        jmena = {h for k in (self.content, self.styles) for x in k.iter(N('draw:image')) for h in [A(x, 'xlink:href', '')] if h}
        cekaji = []
        for cesta in sorted(jmena | set(self.kresby)):
            try:
                data = self.kresby.get(cesta) or self.zip.read(cesta)
            except KeyError:
                continue
            data, pr = pozna_obrazek(data, Path(cesta).suffix.lower())
            if pr != '.svg' or not obrazek_cely(data, pr):
                continue
            jm = self.otisk_svg(data)
            f = slozka / (jm + '.svg')
            if f.exists() or (slozka / (jm + '.pdf')).exists() or self.svg_pamet and (self.svg_pamet / (jm + '.pdf')).exists():
                continue
            f.write_bytes(data)
            if not vadne_xml(f):
                cekaji.append(jm)
        for i in range(0, len(cekaji), 30):
            self.hlas(_t('Převádím obrázky SVG (%d)…') % (i + 1))
            Beh.zkontroluj()
            cast = cekaji[i:i + 30]
            try:
                program([ink, '--export-type=pdf'] + [x + '.svg' for x in cast], cwd=str(slozka), stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL, timeout=120 + 5 * len(cast))
            except (OSError, subprocess.TimeoutExpired):   # zbylé se zkusí po jednom a chyba se ohlásí tam
                for x in cast:
                    if (slozka / (x + '.pdf')).exists():   # poslední může být nedopsaný
                        (slozka / (x + '.pdf')).unlink()
                return
            for x in cast:
                f = slozka / (x + '.pdf')
                if self.svg_pamet and f.exists() and f.stat().st_size:
                    uloz_do_mezipameti(self.svg_pamet, f.name, f.read_bytes())

    def preved_svg(self, soubor):
        """SVG na vektorové PDF; False = soubor je vadný."""
        c = soubor.with_suffix('.pdf')
        if c.exists():                                     # hotový z předchozího pokusu
            return True
        rsvg, ink = shutil.which('rsvg-convert'), shutil.which('inkscape')
        if not (rsvg or ink):
            self.bez_svg = _t('Chybí program na převod SVG.') + ' ' + rada_svg()
        if self.bez_svg:                                   # zbytek dokumentu se vysází i bez něj
            return False
        if not rsvg:                                       # start Inkscapu trvá dlouho: převede všechny obrázky najednou
            hotovy = self.svg_z_davky(soubor, ink)
            if hotovy:
                shutil.copyfile(str(hotovy), str(c))
                return True
        self.svg_hotovo += 1
        if self.svg_hotovo % 40 == 1:
            self.hlas(_t('Převádím obrázky SVG (%d)…') % self.svg_hotovo)
        Beh.zkontroluj()
        nejde, pro_rsvg = None, soubor
        if rsvg:
            data = soubor.read_bytes()
            upr = rozbal_orez(data)
            if upr is not data:
                pro_rsvg = soubor.with_name(soubor.stem + '-orez.svg')
                pro_rsvg.write_bytes(upr)
        for cmd in ([rsvg, '-f', 'pdf', '-o', str(c), str(pro_rsvg)] if rsvg else None,
                    [ink, str(soubor), '--export-type=pdf', '--export-filename=' + str(c)] if ink else None):
            if cmd and cmd[0] == ink and vadne_xml(soubor):    # Inkscape by z něj bez chyby udělal prázdný obrázek
                continue
            if cmd:
                try:
                    r = program(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, timeout=120)
                    if not r.returncode and c.exists() and c.stat().st_size:
                        if cmd[0] == ink and self.svg_pamet:
                            uloz_do_mezipameti(self.svg_pamet, self.otisk_svg(soubor.read_bytes()) + '.pdf', c.read_bytes())
                        return True
                except subprocess.TimeoutExpired:
                    pass
                except OSError as e:
                    nejde = '%s (%s)' % (cmd[0], e.strerror or e)
                if c.exists():
                    c.unlink()
        if nejde:                                          # obrázek za to nemůže
            self.bez_svg = _t('Program na převod SVG nejde spustit: %s') % nejde + '. ' + rada_svg()
        return False

    # ---------- číslování nadpisů
    def cislo(self, h, uroven, seznam):
        v = self.S('paragraph', A(h, 'text:style-name'))
        if A(h, 'text:is-list-header') == 'true':
            return ''
        s = seznam if seznam is not None else v.get('list-style-name')
        if s == '':
            return ''
        uro = self.S.seznamy.get(s) if s else self.S.osnova
        if not uro:
            uro, s = self.S.osnova or {}, None
        L = uro.get(uroven)
        c = self.citac.setdefault(s or '', {})
        c[uroven] = c.get(uroven, int(A(L, 'text:start-value', '1')) - 1 if L is not None else 0) + 1
        for k in [k for k in c if k > uroven]:
            del c[k]
        return self.popis_cisla(uro, uroven, c)

    @staticmethod
    def popis_cisla(uro, uroven, c):
        """Číslo tak, jak ho ukazuje Writer, i složené z více úrovní (1.2, b.ii.1.)."""
        L = uro.get(uroven)
        if L is None or not A(L, 'style:num-format'):
            return ''
        zobr = int(A(L, 'text:display-levels', '1'))
        cast = {}
        for k in range(1, uroven + 1):
            f = A(uro[k], 'style:num-format') if k in uro else ''
            if f:
                cast[k] = cislice(c.get(k, int(A(uro[k], 'text:start-value', '1'))), f)
        vzor = A(L, 'style:num-list-format') or A(L, 'loext:num-list-format')
        if vzor and '%' in vzor:                           # novější zápis s vlastními oddělovači
            ur = [int(k) for k in re.findall(r'%(\d+)%', vzor)]
            if uroven in ur and all(k in cast for k in ur):
                return re.sub(r'%(\d+)%', lambda m: cast[int(m[1])], vzor)
        return A(L, 'style:num-prefix', '') + '.'.join(cast[k] for k in range(uroven - zobr + 1, uroven + 1) if k in cast) \
            + A(L, 'style:num-suffix', '')

    def vzhled_nadpisu(self, v, u):
        """Písmo, velikost, řez, barva a zarovnání nadpisu jako příkazy LaTeXu."""
        hl, volba = self.S.pismo(self.zaklad), self.nast['pismo_nadpisu']
        f = self.S.pismo(v) if volba.lower() == 'dokument' else volba
        if volba.lower() == 'dokument' and self.nast['pismo'].lower() != 'dokument':
            f = ''                                         # písmo textu změněné v nastavení platí i pro nadpisy
        fmt = r'\normalfont'
        if f and f != hl:
            fmt += self.pismo_prikaz(f, self.je_mono(v) and f == self.S.pismo(v))
        vel = (pt(v.get('font-size', '')) or {1: 14.4, 2: 12}.get(u, pt(self.zaklad.get('font-size'), 11))) * self.pomer
        fmt += r'\fontsize{%g}{%g}\selectfont' % (vel, self.radkovani(v, vel, 1.18))
        if v.get('font-weight', 'normal') not in ('normal', '400'):
            fmt += r'\bfseries'
        if v.get('font-style') in ('italic', 'oblique'):
            fmt += r'\itshape'
        ba = v.get('color', '')
        if re.match(r'#[0-9a-fA-F]{6}$', ba) and ba != '#000000':
            fmt += r'\color[HTML]{%s}' % ba[1:].upper()
        fmt += {'center': r'\centering', 'end': r'\RaggedLeft', 'right': r'\RaggedLeft'}.get(v.get('text-align'), r'\RaggedRight')
        # slova v nadpisu se nedělí, volný okraj proto smí být libovolně široký
        fmt += r'\sazbanedel' + {'center': '', 'end': r'\advance\leftskip 0pt plus 1fil', 'right': r'\advance\leftskip 0pt plus 1fil'}.get(
            v.get('text-align'), r'\advance\rightskip 0pt plus 1fil')
        for st, reg in (('left', 'leftskip'), ('right', 'rightskip')):
            x = mm(v.get('margin-' + st))
            if abs(x) > 0.3:
                fmt += r'\advance\%s%.2fmm\relax' % (reg, x)
        return fmt

    def styly_nadpisu(self, parskip):
        """Vzhled nadpisů (písmo, velikost, mezery) podle stylů dokumentu."""
        v_tab = {id(h) for t in self.content.iter(N('table:table')) for h in t.iter(N('text:h'))}
        v_obs = {id(h) for t in self.content.iter(N('text:index-title')) for h in t.iter(N('text:h'))}
        pouz = {}
        for h in self.content.iter(N('text:h')):
            if id(h) not in v_tab and id(h) not in v_obs and ''.join(h.itertext()).strip():
                pouz.setdefault(min(int(A(h, 'text:outline-level', '1')), 5), Counter())[A(h, 'text:style-name')] += 1
        out, self.fmt_nadpisu = '', {}
        for u, druh in enumerate(['section', 'subsection', 'subsubsection', 'paragraph', 'subparagraph'], 1):
            jm = pouz[u].most_common(1)[0][0] if u in pouz else 'Heading_20_%d' % u
            v = self.S('paragraph', jm)
            for jiny in pouz.get(u, ()):
                if self.ohraniceni(self.S('paragraph', jiny)) != self.ohraniceni(v):
                    self.pozn('Nadpis má jiné ohraničení než ostatní téže úrovně, nastavte ho ve stylu nadpisu', _t('úroveň %d') % u)
            fmt = self.vzhled_nadpisu(v, u)
            self.fmt_nadpisu[u] = fmt
            nad, pod = mm(v.get('margin-top'), 4), mm(v.get('margin-bottom'), 2)
            out += '\\expandafter\\def\\csname nad%s\\endcsname{%.2fmm}\\expandafter\\def\\csname pod%s\\endcsname{%.2fmm}\n' % (
                druh, nad if self.scitat else max(nad, pod), druh, 0 if self.scitat else pod)
            o = self.ohraniceni(v)
            za = '[{\\vspace{%.2fmm}\\color[HTML]{%s}\\nobreak\\titlerule[%.2fpt]}]' % (o['bottom'][2] + 0.6, o['bottom'][1], o['bottom'][0]) \
                if 'bottom' in o else ''
            if set(o) - {'bottom'}:
                self.pozn('U nadpisu převádím jen spodní čáru ohraničení', jm.replace('_20_', ' '))
            tvar, cislo, mezc = 'hang', '\\the' + druh, '0.6em'
            L = (self.S.osnova or {}).get(u)
            zar = L.find('.//' + N('style:list-level-label-alignment')) if L is not None else None
            if zar is not None and A(zar, 'loext:label-followed-by') == 'newline':     # číslo na vlastním řádku: Kapitola 1
                tvar, mezc = 'display', '0pt'
            zn = self.S('text', A(L, 'text:style-name'), False) if L is not None and A(L, 'text:style-name') else {}
            if pt(zn.get('font-size', '')):                # znakový styl čísla: velikost a řez
                x = pt(zn['font-size']) * self.pomer
                cislo = '\\fontsize{%g}{%g}\\selectfont' % (x, x * 1.18) + cislo
            if zn.get('font-weight') and u:
                cislo = ('\\bfseries' if zn['font-weight'] not in ('normal', '400') else '\\mdseries') + cislo
            out += '\\titleformat\\%s[%s]{%s\\sazbajinak}{%s}{%s}{}%s\n' % (druh, tvar, fmt, cislo, mezc, za)
            out += '\\titlespacing*\\%s{0pt}{%.2fmm plus 1.2mm minus 0.4mm}{%.2fmm}\n' % (
                druh, max(nad if self.scitat else nad - parskip, 1), max(pod - parskip, 0))
        return out

    def nadpis(self, h, seznam=None, tabulka=False):
        self.uvod = False
        u = int(A(h, 'text:outline-level', '1'))
        v = self.S('paragraph', A(h, 'text:style-name'))
        self.uprav_mezery(h)
        uloz = Counter(self.pocet)
        t = self.radek(h, v, True).strip()                 # čistý text pro obsah, záložky a záhlaví
        # celý nadpis s poznámkami, obrázky a odkazy patří jen na své místo v textu
        slozity = any(q(x).startswith('draw:') or q(x) in ('text:note', 'text:bookmark-ref', 'text:reference-ref', 'text:sequence-ref',
                                                           'text:note-ref', 'text:a', 'text:line-break') for x in h.iter()) \
            or zvyr(v) or prostrkani(v) or any(zvyr(sv) or prostrkani(sv) for sv in (
                self.S('text', A(x, 'text:style-name'), False) for x in h.iter(N('text:span')))) \
            or v.get('text-underline-style', 'none') != 'none' or v.get('text-line-through-style', 'none') != 'none' or 'small-caps' == v.get('font-variant')
        pred, cely, za = [], t, []
        if slozity:
            self.pocet = uloz
            pred, cely, za = self.rozdel_bloky(self.radek(h, v).strip())
        bloky = ''.join(self.blok_ramu(*b) + '\\nopagebreak\n' for b in pred + za)
        if not t and not cely:
            if bloky:
                return bloky if not tabulka else ('', bloky)
            self.pozn('Vynechal jsem prázdný nadpis (Writer ho do číslování počítá)', '', h)
            return '' if not tabulka else ('', '')
        c = tex(self.cislo(h, u, seznam)).strip()
        self.pocet['nadpisů'] += 1
        cisty = ''.join(h.itertext())
        kot = self.znacka(cisty_text(h), h)
        kot += ''.join(self.kotva(A(x, 'text:name')) for x in h.iter()
                       if q(x) in ('text:bookmark-start', 'text:bookmark', 'text:reference-mark', 'text:reference-mark-start')
                       and A(x, 'text:name') in self.odkazy)
        for x in h.iter():
            if A(x, 'text:name') in self.odkazy:
                self.cisla_nadpisu[A(x, 'text:name')] = c
        kot += ''.join(self.rej_kotva(x) for x in h.iter() if x in self.rej_znacky)
        k = re.sub(r'\W|\d', '', cisty)
        if k in self.nadp_odkaz:
            kot += self.kotva(self.nadp_odkaz[k])
        druh = ['section', 'subsection', 'subsubsection', 'paragraph', 'subparagraph'][min(u, 5) - 1]
        marka = r'\sazbaznak{%d}{%s}' % (u, r'\sazbacn{%s}{%s}' % (c, t) if c else t) if u < 3 else ''
        if tabulka:
            return marka, r'\tabnadpis{%s}{%s}{%s}{%s}{%s}' % (druh, c, t, kot, cely) + bloky
        zlom = '\\clearpage\n' if v.get('break-before') == 'page' else ''
        if cely == t:                                      # obvyklý nadpis: číslo, název, případně kotvy odkazů
            n, marka = '\\sazbanadpis%s{%s}{%s}{%s}' % ('[%s]' % kot if kot else '', druh, c, t), ''
        elif c:
            n = '\\renewcommand\\the%s{%s}\\%s[{%s}]{%s%s}' % (druh, c, druh, t, kot, cely)
        else:
            n = '\\%s*{\\phantomsection\\addcontentsline{toc}{%s}{%s}%s\\ifvmode\\nobreak\\fi %s}' % (druh, druh, t, kot, cely)
        jinak = self.vzhled_nadpisu(v, min(u, 5))          # tento nadpis vypadá jinak než ostatní stejné úrovně
        if jinak != self.fmt_nadpisu[min(u, 5)]:
            n, marka = '\\def\\sazbajinak{%s}%%\n%s' % (jinak, n), marka + '\\let\\sazbajinak\\relax '
        return '\n%s%s%s\\nopagebreak%s%%nadpis\n' % (zlom, n, marka, bloky)

    def nadpis_na_strane(self, e, seznam=None):
        """Nadpis včetně stylu stránky, kterou začíná."""
        v = self.S('paragraph', A(e, 'text:style-name'))
        prvni = self.pred is None
        pred = self.strana(v) if v.get('master-page-name') in self.S.master or \
            self.dalsi_format and v.get('break-before') == 'page' or v.get('break-before') == 'column' else ''
        n = self.nadpis(e, seznam)
        nova = prvni or 'clearpage' in pred or n.startswith('\n\\clearpage')
        if pred:                                           # po obsahu nebo úvodu se stránka zalomí jen jednou
            n = n.replace('\\clearpage\n', '', 1)
        if n and nova and self.mez_nahore:                 # mezera nad nadpisem platí i nahoře na straně
            n = n.replace('\\clearpage\n', '\\clearpage\\sazbahore\\kern-\\parskip ', 1) if n.startswith('\n\\clearpage') else '\\sazbahore\\kern-\\parskip ' + n
        self.zacalo = True
        if n:
            self.pred = ('nadpis', '', 0)
        return '\n' + pred + n if pred else n

    # ---------- bloky
    @staticmethod
    def pruh(m, druh, jaky=''):
        """Záhlaví nebo zápatí stylu stránky; jaky: '' pravé, '-left' levé, '-first' na první straně."""
        for p in ('style:', 'loext:'):
            e = m.find(N(p + druh + jaky)) if m is not None else None
            if e is not None:
                return None if A(e, 'style:display') == 'false' else e
        return None

    def miry(self, m):
        """Rozměry stránky daného stylu v mm."""
        lay = self.S.layout.get(A(m, 'style:page-layout-name')) if m is not None else None
        g = {}
        if lay is not None:
            for p in lay:
                if q(p) == 'style:page-layout-properties':
                    g.update({k.split('}')[-1]: w for k, w in p.attrib.items()})
            for d in ('header', 'footer'):
                h = lay.find(N('style:%s-style' % d))
                for p in (h if h is not None else []):
                    g[d + '-h'] = A(p, 'fo:min-height') or A(p, 'svg:height')
                    g[d + '-s'] = A(p, 'fo:margin-bottom' if d == 'header' else 'fo:margin-top')
                    g[d + '-l'], g[d + '-r'] = A(p, 'fo:margin-left'), A(p, 'fo:margin-right')
        maz, mpa = self.pruh(m, 'header') is not None, self.pruh(m, 'footer') is not None
        r = {'W': mm(g.get('page-width'), 210), 'H': mm(g.get('page-height'), 297),
             'zrc': lay is not None and A(lay, 'style:page-usage') == 'mirrored', 'cis': g.get('num-format') or '1'}
        for k, j in (('ml', 'left'), ('mr', 'right'), ('mt', 'top'), ('mb', 'bottom')):
            r[k] = mm(g.get('margin-' + j, g.get('margin')), 25 if not g else 0)
        for d, je in (('header', maz), ('footer', mpa)):
            r[d[0] + 's'] = mm(g.get(d + '-s'), 5) if je else 0
            # nejmenší výška z Writeru v sobě má i mezeru k textu; vyšší obsah si místo přidá až při sazbě
            r[d[0] + 'h'] = max(mm(g.get(d + '-h'), 5) - r[d[0] + 's'], 0) if je else 0
            r[d[0] + 'l'], r[d[0] + 'r'] = mm(g.get(d + '-l')), mm(g.get(d + '-r'))
        r['sirka'] = r['W'] - r['ml'] - r['mr']
        r['vyska'] = r['H'] - r['mt'] - r['mb'] - max(r['hh'], 5 * maz) - r['hs'] - max(r['fh'], 5 * mpa) - r['fs']
        return r

    def klic_strany(self, m):
        """Zapíše rozměry a záhlaví stylu stránky do úvodu souboru a vrátí jeho označení."""
        jm = A(m, 'style:name')
        if jm not in self.strany:
            k = 's%d' % (len(self.strany) + 1)
            self.strany[jm] = k
            g = self.miry(m)
            self.oboustranny |= g['zrc'] or self.pruh(m, 'header', '-left') is not None or self.pruh(m, 'footer', '-left') is not None
            s = '\\sazbadefstr{%s}{\\def\\sazbafmt{%s}' % (k, CISLA_STRAN.get(g['cis'], 'arabic'))
            for n, x in (('W', g['W']), ('H', g['H']), ('lic', g['ml']), ('rub', g['mr'] if g['zrc'] else g['ml']), ('top', g['mt']),
                         ('bot', g['mb']), ('sir', g['sirka']), ('hh', g['hh']), ('hs', g['hs']), ('fh', g['fh']), ('fs', g['fs'])):
                s += '\\def\\sg%s{%.2fmm}' % (n, x)
            self.def_stran += s + '}\n'
            for druh, vys in (('header', 'hh'), ('footer', 'fh')):
                for jaky in ('', '-left', '-first'):
                    e = self.pruh(m, druh, jaky)
                    if e is not None:
                        o = self.obsah_pruhu(e, g, druh[0])
                        self.def_stran += '\\sazbadefpruh{%s%s%s}{%s}\n' % (k, druh[0], jaky[1:2], o)
                        self.mereni += '\\sazbazmer{%s}{%s}{%s%s}{%.2fmm}\n' % (k, druh[0], druh[0], jaky[1:2], g[vys])
        return self.strany[jm]

    def styly_pruhu(self, m, k):
        """Názvy stylů záhlaví: (běžné strany, první strana)."""
        ma = {(d, j): self.pruh(m, d, j) is not None for d in ('header', 'footer') for j in ('', '-left', '-first')}
        if not any(ma.values()):
            return 'empty', 'empty'
        self.def_pruhu.setdefault(k, '\\sazbastylstr{%s}{%s}{%s}{%s}{%s}\n' % ((k,) + tuple(
            k + d[0] + ('l' if s and ma[d, '-left'] else '') if ma[d, ''] else '' for d in ('header', 'footer') for s in (0, 1))))
        if not (ma['header', '-first'] or ma['footer', '-first']):
            return k, k
        self.def_pruhu.setdefault(k + 'P', '\\sazbastylstr{%sP}{%s}{%s}{%s}{%s}\n' % ((k,) + tuple(
            k + d[0] + ('f' if ma[d, '-first'] else '') if ma[d, ''] else '' for d in ('header', 'footer') for s in (0, 1))))
        return k, k + 'P'

    def strana(self, v, pocitat=True):
        """Začátek nové stránky nebo změna stylu stránky u odstavce."""
        m = v.get('master-page-name')
        if not m or m not in self.S.master:
            if v.get('break-before') == 'column' and self.sl and self.zacalo:
                return '\\columnbreak\n'
            if v.get('break-before') != 'page':
                return ''
            if not self.dalsi_format:
                return self.konec_obtekani() + '\\clearpage\n' if self.zacalo else ''
            m = self.dalsi_format                          # následuje styl, který určil Writer
        e = self.S.master[m]
        lay = self.S.layout.get(A(e, 'style:page-layout-name'))
        uz = A(lay, 'style:page-usage', '') if lay is not None else ''
        r = self.konec_obtekani() + self.konec_sloupcu() + '\\clearpage' if self.zacalo else ''
        if self.zacalo and uz in ('left', 'right') and not str(v.get('page-number', '')).isdigit():
            r += '\\sazbastrana{%s}' % ('even' if uz == 'left' else 'odd')
        k, a, z = self.klic_strany(e), self.miry(e), self.zaklad_strany
        self.sirka = self.sirka_strany = a['sirka']
        if self.sl and not self.sl_strany:                 # změna stylu stránky uvnitř oddílu se sloupci
            self.sirka = (a['sirka'] - (self.sl[0] - 1) * self.sl[1]) / self.sl[0]
        self.vyska, self.okraj_vlevo = a['vyska'], a['ml']
        if pocitat and (abs(a['W'] - z['W']) > 2 or abs(a['H'] - z['H']) > 2):
            self.pocet['stran na šířku' if a['W'] > a['H'] else 'stran jiného formátu'] += 1
        r += '\\sazbastranka{%s}' % k
        cs = v.get('page-number', '')
        if cs.isdigit() and int(cs):
            r += '\\setcounter{page}{%s}' % cs
        styl, prvni = self.styly_pruhu(e, k)
        # styl jen pro jednu stranu (např. titulní): další strany mají „následující styl“
        dalsi = self.S.master.get(A(e, 'style:next-style-name', ''))
        self.dalsi_format = None
        if dalsi is not None and dalsi is not e:
            b, k2 = self.miry(dalsi), self.klic_strany(dalsi)
            papir = abs(a['W'] - b['W']) > 1 or abs(a['H'] - b['H']) > 1
            if papir or abs(a['sirka'] - b['sirka']) > 0.3 or bool(self.sloupce_stylu(lay)) != bool(self.sloupce_stylu(self.S.layout.get(A(dalsi, 'style:page-layout-name')))):
                self.dalsi_format = A(dalsi, 'style:name')  # šířku textu lze změnit až na začátku nové strany
            if not papir:
                styl = self.styly_pruhu(dalsi, k2)[0]
                r += '\\sazbapotom{%s{%s}}' % ('\\sazbasvisle' if self.dalsi_format else '\\sazbaposun', k2)
        r += '\\pagestyle{%s}' % styl + ('\\thispagestyle{%s}' % prvni if prvni != styl else '') + '\n'
        sl = self.sloupce_stylu(lay)
        if sl and not self.sl:                             # sloupce celé strany; obsah mezi značkami se do nich zabalí až nakonec
            if sl[3]:
                self.pozn('Sloupce mají ve Writeru různou šířku, vysázel jsem je stejně široké', _t('styl stránky ') + ceske_jmeno(m))
            self.sl = self.sl_strany = sl
            self.sirka = (a['sirka'] - (sl[0] - 1) * sl[1]) / sl[0]
            self.sloupce_stran.append(sl)
            r += '\x17Z%d\x17' % (len(self.sloupce_stran) - 1)
        return r

    def konec_sloupcu(self):
        if not self.sl_strany:
            return ''
        self.sl = self.sl_strany = None
        return '\x17K\x17'

    # ---------- řádkování
    def radkovani(self, v, vel, nas):
        """Vzdálenost řádků v bodech podle stylu; nas = násobek velikosti písma při jednoduchém řádkování."""
        r, lh = vel * nas, v.get('line-height', '')
        m = re.match(r'([\d.]+)%$', lh)
        if m:
            p = max(float(m[1]), 60) / 100
            # Writer násobí výšku písma (asi 1,15 velikosti), v LaTeXu už je vzdušnost započítaná; nesmí se přidat dvakrát
            r = r * p if p < 1 else max(r, vel * 1.15 * p * float(self.nast['radkovani'].replace(',', '.')) / 1.05)
        elif mm(lh) > 0:
            return max(mm(lh) / 25.4 * 72.27 * self.pomer, vel * 0.8)
        nejm = mm(v.get('line-height-at-least')) / 25.4 * 72.27 * self.pomer
        return max(r, nejm) + max(mm(v.get('line-spacing')), 0) / 25.4 * 72.27 * self.pomer

    def bezny(self, v):
        """Obyčejný odstavec, na který platí volba "odstavce" z nastavení."""
        z = self.zaklad
        return self.nast['odstavce'].lower() in ('odsazeni', 'mezera') and not self.kod and not self.uvod \
            and mm(v.get('margin-left')) < 0.5 and mm(v.get('margin-right')) < 0.5 \
            and v.get('text-align', 'start') in ('start', 'left', 'justify') and v.get('font-size') == z.get('font-size') \
            and v.get('font-weight') == z.get('font-weight') and v.get('keep-with-next') != 'always' \
            and mm(v.get('text-indent')) > -0.5 and not self.ohraniceni(v) \
            and v.get('background-color', 'transparent') in ('transparent', '#ffffff')

    def mezera(self, v, jm, v_ramci):
        """Svislá mezera nad odstavcem navíc k \\parskip."""
        nad, pod = mm(v.get('margin-top')), mm(v.get('margin-bottom'))
        ps = 0 if v_ramci or self.v_plov else self.parskip   # v prostředí figure je \parskip=0pt
        if self.bezny(v) and not v_ramci:
            nad, pod = 0, self.parskip
        kontext = v.get('contextual-spacing') == 'true'
        if self.pred is None:                              # začátek dokumentu nebo stránky
            self.pred = ('p', jm, pod)
            return '\\sazbahore\\vspace{%.2fmm}' % (nad - ps) if nad > 0.2 and self.mez_nahore else ''
        elif self.pred[0] == 'nadpis':                     # mezeru pod nadpisem už přidal nadpis
            m = ps + nad
        elif kontext and self.pred[1] == jm:
            m = 0
        else:
            m = self.pred[2] + nad if self.scitat else max(self.pred[2], nad)
        self.pred = ('p', jm, pod)
        m -= ps
        if abs(m) < 0.2:
            return ''
        return '\\vspace{%.2fmm}' % m

    def odstavec(self, p, v_ramci=False, bunka=False):
        jm = A(p, 'text:style-name')
        if self.je_latex('paragraph', p, PREAMBULE):
            self.videne.add(p)
            return ''
        if self.je_latex('paragraph', p):
            return self.blok_latexu([p]) + ('\\par ' if bunka else '')
        v = self.S('paragraph', jm)
        rod = [x for x in self.S.predci('paragraph', jm) if not re.match(r'P\d+$', x)]
        jms = rod[0] if rod else jm
        self.kod = 'Preformatted Text' in rod or self.je_mono(v) and not self.je_mono(self.zaklad)
        try:
            return self._odstavec(p, v, jms, v_ramci, bunka)
        finally:
            self.kod = False

    @staticmethod
    def ohraniceni(v):
        """Strany ohraničení odstavce: {strana: (tloušťka v bodech, barva, mezera v mm)}"""
        r = {}
        for st in ('top', 'bottom', 'left', 'right'):
            h = v.get('border-' + st, v.get('border', 'none'))
            if h in ('none', '', 'hidden'):
                continue
            t = re.search(r'([\d.]+)(pt|mm|cm|in)', h)
            b = re.search(r'#([0-9a-fA-F]{6})', h)
            sir = mm(t[0]) / 25.4 * 72.27 if t else 0.5
            r[st] = (max(sir, 0.3), b[1].upper() if b else '000000',
                     mm(v.get('padding-' + st, v.get('padding'))), h)
        return r

    @staticmethod
    def celo_ram(v, o):
        """Je potřeba celý rámeček, nebo stačí čáry nad a pod textem?"""
        return bool({'left', 'right'} & set(o)) or bool(re.match(r'#[0-9a-fA-F]{6}$', v.get('background-color', ''))) \
            or any(re.search('dash|dot', x[3]) for x in o.values())

    def oramuj(self, telo, v, o, L, R, delit=False, delka=0):
        """Obalí odstavec čarami. Značky \\x01 umožní spojit sousední odstavce do jednoho rámečku."""
        poz = v.get('background-color', 'transparent')
        poz = poz[1:].upper() if re.match(r'#[0-9a-fA-F]{6}$', poz) else ''
        if any(re.search(r'double|groove|ridge|inset|outset', x[3]) for x in o.values()):
            self.pozn('Dvojité a prostorové ohraničení se vysází jednoduchou čarou', '')
        klic = re.sub(r'[\x01\x02]', '', repr((sorted(o.items()), L, R, poz)))
        if v.get('join-border') == 'false':
            self.ramcu += 1
        klic = '%d:%s' % (self.ramcu, klic)
        if delit:
            self.klice_delit.add(klic)
        if not self.celo_ram(v, o):     # jen nahoře a dole: obyčejné čáry
            arg = lambda st: '{%.2fmm}{%.2fmm}{%.2fpt}{%s}{%.2fmm}' % ((L, R) + o[st][:2] + (o[st][2] + 0.6,))
            zac = '\\sazbanad' + arg('top') if 'top' in o else '\\par\\vskip\\parskip '
            kon = '\\sazbapod' + arg('bottom') if 'bottom' in o else ''
        else:
            self.box = True
            def bar(c):
                self.barvy.add(c)
                return 'wx' + c
            odst = lambda st: o[st][2] + o[st][0] * 0.3515 + (0.6 if st in ('top', 'bottom') else 0) if st in o else (mm(v.get('padding-' + st)) or 1) if poz else 0
            cary = ''
            for st, sv in (('top', 'north'), ('bottom', 'south'), ('left', 'west'), ('right', 'east')):
                if st in o:
                    vz = ',dashed' if 'dash' in o[st][3] else ',dotted' if 'dot' in o[st][3] else ''
                    cary += ',borderline %s={%.2fpt}{0pt}{%s%s}' % (sv, o[st][0], bar(o[st][1]), vz)
            zac = '\\par\\begin{tcolorbox}[%s,enhanced,frame hidden,sharp corners,boxrule=0pt,boxsep=0pt,parbox=false,' \
                  'before skip=%.2fmm,after skip=%.2fmm,left skip=%.2fmm,right skip=%.2fmm,%s,' \
                  'top=%.2fmm,bottom=%.2fmm,left=%.2fmm,right=%.2fmm%s]' % (
                      ('breakable' if (delka or len(telo)) > 900 else 'unbreakable', max(self.parskip, 1.2), max(self.parskip, 1.2), L, R,
                       'colback={%s}' % bar(poz) if poz else 'interior hidden') +
                      tuple(odst(x) for x in ('top', 'bottom', 'left', 'right')) + (cary,))
            kon = '\\end{tcolorbox}' + ('' if self.v_krabici else '\\sazbapozt ')
        if self.po_prazdnem and self.posl_ram:             # rámečky oddělené prázdným odstavcem
            zac = '\\par\\vskip 2.5mm\\relax ' + zac
        self.novy_ram = True
        return '\x01Z%s\x02%s\x01z\x02{\\parskip=0pt\\relax %s\\par}\x01K%s\x02%s\x01k\x02' % (klic, zac, telo, klic, kon)

    def spoj_ramce(self, s):
        # krátký rámeček se nedělí, složený z více odstavců ano
        klice = Counter(re.findall(r'\x01Z([^\x01\x02]*)\x02', s))
        s = re.sub(r'\x01Z([^\x01\x02]*)\x02[^\x01]*', lambda m: m[0].replace('[unbreakable', '[breakable')
                   if klice[m[1]] > 3 or m[1] in self.klice_delit else m[0], s)
        # konec a začátek stejného rámečku hned po sobě: čáry mezi nimi vypustit
        s = re.sub(r'\x01K([^\x01\x02]*)\x02[^\x01]*\x01k\x02\s*(?:\\nopagebreak)?\s*((?:\{\\fontsize[^\n]*?\\vspace\{[^}]*\}\}|\\vspace\*?\{[^}]*\})*)'
                   r'\x01Z\1\x02[^\x01]*\x01z\x02', lambda m: m[2] + '\\par\\vskip%.2fmm\\relax ' % self.parskip, s)
        return re.sub(r'\x01[ZK][^\x01\x02]*\x02|\x01[zk]\x02', '', s)

    def _odstavec(self, p, v, jms, v_ramci, bunka):
        pred = '' if bunka or v_ramci else self.strana(v)
        if 'clearpage' in pred or 'pagestyle' in pred:
            self.pred = None
        self.zacalo = self.zacalo or not bunka
        self.byl_text = self.byl_text or not bunka and not v_ramci and len(cisty_text(p)) > 200
        self.uprav_mezery(p)
        o = {} if bunka else self.ohraniceni(v)
        pozadi = bool(re.match(r'#[0-9a-fA-F]{6}$', v.get('background-color', ''))) and v['background-color'].lower() != '#ffffff'
        ram = not bunka and (pozadi or bool(o) and self.celo_ram(v, o))
        self.v_krabici += ram
        if self.kod:
            self.tabulatory_kodu(p, v)
        tmave = self.tmave
        if re.match(r'#[0-9a-fA-F]{6}$', v.get('background-color', '')):
            self.tmave = tmava(v['background-color'])
        na_tmavem = self.tmave
        bpred, t, bza = self.rozdel_bloky(self.radek(p, v))
        self.tmave = tmave
        self.v_krabici -= ram
        t = re.sub('\x13(\\s*)\x13', lambda m: m[1] + ('\\penalty0 ' if v.get('text-align') in ('center', 'end', 'right') else '\\sazbamezio '), t).replace('\x13', '')
        t = t.strip(' \n') if not self.kod else mezery_kodu(re.sub(r'(\\ )+$', '', t))
        if not re.sub(r'[{}\s]|\\sazbapozt', '', t) and (bpred or bza):   # v odstavci je jen obrázek nebo rámeček
            if bunka == 999 and len(bpred) == 1 and not bza and bpred[0][0] not in ('dole', 'volne'):
                return '\\leavevmode %s%s\\par ' % (bpred[0][1], t)       # položka seznamu: vedle odrážky
            vse = bpred + bza
            if not bunka and not v_ramci and len(vse) == 1 and vse[0][0].startswith('obtek'):
                return pred + self.obtek(*vse[0])          # text obtéká až od dalšího odstavce
            return pred + self.konec_obtekani() * (not bunka and not v_ramci) + ''.join(self.blok_ramu(*b) + '\n' for b in vse) + t
        if not t:
            if self.kod and not bunka:                     # prázdný řádek uvnitř kódu
                self.prazdne += 1
                self.kod_vel = (pt(v.get('font-size')) or 10) * self.pomer
                return pred
            self.po_prazdnem = True
            self.ramcu += 1                                # prázdný odstavec oddělí dva rámečky
            return pred + ('\\medskip\n' if v_ramci else '')
        if bunka == 999:                                   # obrázek nesmí odtrhnout odrážku od textu
            bpred, bza = [], bpred + bza
        obt = ''
        volny = not bunka and not v_ramci and not self.v_plov
        if volny and not ram and not o:
            for sk in (bpred, bza):
                for b in sk:
                    if b[0].startswith('obtek') and not obt:
                        obt = self.obtek(*b)
                        sk.remove(b)
                        break
        if volny and (ram or o or bpred or bza):
            obt = self.konec_obtekani() + obt
        elif volny and self.obteka and not obt:
            obt = '\\sazbaobtekzkus\n'
        obr = ''.join(self.blok_ramu(*b) + '\\nopagebreak\n' for b in bpred)
        zaobr = ''.join('\\nopagebreak' + self.blok_ramu(*b) + '\n' for b in bza)
        if v_ramci and self.je_popisek(p):                 # popisky vedle sebe ve stejné výšce
            t += r'\strut '
        z = self.zaklad
        k = OrderedDict()                                  # vlastnosti odstavce, názvy jako v souboru .tex
        fs = pt(v.get('font-size')) or 11
        okv, okr = self.okoli or (pt(z.get('font-size'), 11), self.rad_zakl)
        jina = abs(fs - okv) > 0.3
        rad = self.radkovani(v, fs * self.pomer, 1.22 if jina or self.kod else self.nas_radku if self.okoli is None else 1.2)
        if jina or self.kod or okr and abs(rad - okr) > 0.3:
            k['velikost'] = '%g/%.4g' % (fs * self.pomer, rad)
        f = self.S.pismo(v)
        mono = self.je_mono(v)
        if f and f != self.S.pismo(z) and (mono or not bunka and self.nast['pismo'].lower() == 'dokument'):
            k['pismo'] = self.pismo_prikaz(f, mono)
        # řez a barvu píše i odstavec základního stylu: \normalsize nastaví jen velikost, řádkování a písmo
        if v.get('font-weight', 'normal') in ('bold', '600', '700', '800', '900'):
            k['tucne'] = 'ano'
        if v.get('font-style') in ('italic', 'oblique'):
            k['kurziva'] = 'ano'
        ba = v.get('color', '')
        if re.match(r'#[0-9a-fA-F]{6}$', ba) and ba != '#000000':
            k['barva'] = ba[1:].upper()
        elif na_tmavem:                                    # automatická barva je na tmavém pozadí bílá, zadaná černá ne
            k['barva'] = '000000' if ba else 'FFFFFF'
        ze_zakladu = {x for x, y in (('tucne', 'font-weight'), ('kurziva', 'font-style'), ('barva', 'color')) if v.get(y) == z.get(y)}
        zar = v.get('text-align', 'start' if self.kod else 'justify')
        vzdy = self.nast['deleni'] and zar not in ('center', 'end', 'right') and self.v_rejstriku is None
        jaz = v.get('language')
        if self.kod or jaz == 'zxx' or v.get('hyphenate') == 'false' and not vzdy:
            k['deleni'] = 'ne'
        elif jaz in DELENI and jaz != (z.get('language') or self.jazyk):
            k['jazyk'] = DELENI[jaz]
        L, R, I = mm(v.get('margin-left')), mm(v.get('margin-right')), mm(v.get('text-indent'))
        # tabulátory na začátku odstavce drží krok nastavený ve Writeru
        tm = re.match('(?:\\\\quad )+(?!\x15)', t)
        if tm and not bunka:
            krok = mm(v.get('tab-stop-distance'), 12.5) or 12.5
            poc = len(tm[0]) // 6                          # nejdřív zarážky ze stylu, za nimi pravidelný krok
            za = [x for x, druh, _ in self.zarazky(A(p, 'text:style-name')) if x > max(I, 0) + 0.1 and druh == 'left']
            x = za[poc - 1] if poc <= len(za) else (int((za[-1] if za else 0) / krok + 0.02) + poc - len(za)) * krok
            t = r'\hspace*{%.2fmm}' % x + t[tm.end():]
        elif tm:
            t = t[tm.end():]
        if zar == 'center':
            k['zarovnani'] = 'stred'
        elif zar in ('end', 'right'):
            k['zarovnani'] = 'vpravo'
        elif bunka and (zar in ('start', 'left') or bunka < 60):
            k['zarovnani'] = 'vlevo'
        elif zar in ('start', 'left') and (self.kod or z.get('text-align') == 'justify' and not v_ramci):
            k['zarovnani'] = 'vlevo'
        vpravo = False                                     # poslední tabulátor vede k pravému okraji
        if t.count(r'\quad ') == 1 and not bunka and not self.kod:
            za = [(self.sirka, 'right', True)] if self.v_seznamu else self.zarazky(A(p, 'text:style-name'))
            if za and (len(za) == 1 or self.v_rejstriku is not None) and za[-1][1] == 'right' and za[-1][0] + (L if self.v_rejstriku is None else 0) > self.sirka * 0.8 \
                    and vyrovnane(t.split(r'\quad ')[0]):
                a, b = t.split(r'\quad ')
                if self.v_rejstriku is not None:
                    h = self.rej_klic(''.join(p.itertext()) if p.find('.//' + N('text:tab')) is None else pred_tab(p))
                    self.v_rejstriku.add(h)
                    if h in self.rej_hesla and len(self.rej_druhy[h]) == 1:
                        b = r'\sazbastrany{%s}' % ','.join(self.rej_hesla[h])
                t, vpravo = a + (r'\sazbatecky ' if za[-1][2] or self.v_rejstriku is not None else r'\sazbavpravo{\hbox{}}') + b, True
        if not vpravo and not self.kod and zar not in ('center', 'end', 'right') and self.v_rejstriku is None and re.search(r'\\quad(?: |$)', t) \
                and not (I < -0.5 and re.match(r'([^\\]{1,24}?)\\quad ', t) and t.count('\\quad') == 1):
            t = self.zarazky_radku(A(p, 'text:style-name'), v, L, I) + re.sub('\\\\quad(?: |$)(\x15?)', lambda m: r'\sazbatabulator[1]' if m[1] else r'\sazbatabulator ', t)
        if not self.kod and bunka != 999 and I > -0.5:
            t = self.iniciala(A(p, 'text:style-name'), v, t)
        t += self.znacka(cisty_text(p), p)
        if bunka == 999 and self.ohraniceni(v):
            self.pozn('Ohraničení odstavce v seznamu neumím', cisty_text(p), p)
        elif bunka and (pozadi or self.ohraniceni(v)):     # odstavec s čarami nebo pozadím uvnitř buňky
            cary = [self.cara(v.get('border-' + s)) for s in ('top', 'right', 'bottom', 'left')]
            okraj = [mm(v.get('padding-' + s)) if any(cary) or pozadi else 0 for s in ('top', 'right', 'bottom', 'left')]
            w = bunka - okraj[1] - okraj[3] - sum(c[0] * 0.3515 for c in (cary[1], cary[3]) if c)
            if w > 5:
                t = '\\noindent' + self.krabice('\\vbox{\\hsize=%.2fmm\\linewidth\\hsize %s\\strut %s\\strut\\par}' % (w, deklarace(k), t),
                                              okraj, cary, v['background-color'][1:].upper() if pozadi else '')
                k = OrderedDict()
        if bunka:
            return obr + self.do_stylu(jms, k, t, t + '\\par ', False) + zaobr
        mez = self.mezera(v, jms, v_ramci)
        if self.kod and self.prazdne and self.posl_kod:
            mez = '{\\fontsize{%g}{%g}\\selectfont\\vspace{%d\\baselineskip}}' % (fs, fs * 1.22, self.prazdne) + mez
        elif self.prazdne and not v_ramci:                 # prázdné řádky mezi výpisem a běžným textem
            mez = self.prazdne_kodu() + mez
        self.prazdne = 0
        sed = mm(z.get('margin-left')) + 0.5
        OL, OR = L + min(I, 0) if L < -0.5 else max(L + min(I, 0), 0), R if R < -0.5 else max(R, 0)
        if ram:                                            # odsazení převezme rámeček
            L, R = L - OL, 0
        if I < -0.5:                                       # předsazený odstavec (literatura), i do okraje strany
            m = re.match(r'([^\\]{1,24}?)\\quad ', t)
            if m and m[1].count('{') == m[1].count('}'):   # značka, tabulátor, text
                t = r'\noindent\sazbastitek{%.2fmm}{%s}' % (-I, m[1]) + t[m.end():]
            k['predsazeni'] = '%.2fmm' % -I
            L += I
        elif self.bezny(v):
            pass
        elif abs(I - self.parindent) > 0.3 and (I > 0.5 or self.parindent and jms not in self.bezne):
            k['prvni'] = '%.2fmm' % max(I, 0)
        elif L > sed or R > 0.5 or min(L, R) < -0.5 or self.kod:
            k['prvni'] = '%.2fmm' % I if I > 0.5 and not self.kod else '0mm'
        if L > sed or L < -0.5:
            k['zleva'] = '%.2fmm' % L
        if abs(R) > 0.5:
            k['zprava'] = '%.2fmm' % R
        if vpravo:
            k['kokraji'] = '%.2fmm' % (max(R, 0) + 8)
        bez = '\\noindent ' if (self.uvod or v_ramci) and not set(k) - ze_zakladu else ''
        delka = len(deklarace(k) + bez + t) + 30
        s = self.do_stylu(jms, k, bez + t, bez + t + '\\par', not (v_ramci or self.v_plov or ram or o))
        self.novy_ram = False
        if ram:
            s = '{\\sazbaid{%d}%s}' % (self.id_prvku(p), s)
        if o or pozadi:
            s = self.oramuj(s, v, o, OL, OR, self.uroven(p), delka)
        self.posl_ram, self.po_prazdnem = self.novy_ram, False
        if v.get('keep-with-next') == 'always' or \
                self.v_rejstriku is not None and 'Index Separator' in self.S.predci('paragraph', A(p, 'text:style-name')):
            s += '\\nopagebreak'
        if v.get('break-after') == 'page' and not v_ramci:
            zaobr += '\\clearpage'
            self.pred = None
        return pred + mez + obt + obr + s + '\n' + zaobr

    # ---------- styly odstavců jako prostředí LaTeXu
    def do_stylu(self, jm, k, t, holy, slouc):
        """Odstavec daného stylu. Do prostředí se zabalí až nakonec, kdy je známé, co mají odstavce stylu společné."""
        jm, n = jm or 'Standard', len(self.odst_stylu)
        self.odst_stylu.append((jm, tuple(k.items()), t, holy, slouc))
        return '\x11Z%d\x12%s\x11K%d\x12' % (n, t, n)

    def styly_textu(self, casti):
        """Definice stylů a texty, ve kterých jsou odstavce uzavřené do prostředí pojmenovaných podle stylů."""
        O = self.odst_stylu
        spojit, mezera, nasl = {}, {}, set()
        VZOR = re.compile(r'\x11K(\d+)\x12\n(\{\\fontsize\{([\d.]+)\}\{([\d.]+)\}\\selectfont\\vspace\{(\d+)\\baselineskip\}\})?'
                          r'(?:\\vspace\{(-?[\d.]+)mm\})?(?=\x11Z(\d+)\x12)')
        for s in casti:                                    # sousední stejné odstavce patří do jednoho prostředí
            for m in VZOR.finditer(s):
                a, b = int(m[1]), int(m[7])
                A1, B1 = O[a], O[b]
                k = dict(A1[1])
                if A1[:2] != B1[:2] or not A1[4] or not B1[4] or not k or 'predsazeni' in k or 'kokraji' in k:
                    continue
                if m[2] and ('velikost' not in k or any(abs(float(x) - float(y)) > 0.006 for x, y in zip(k['velikost'].split('/'), m.group(3, 4)))):
                    continue
                x = m[6] or '0'
                if mezera.setdefault(a, x) != x:
                    continue
                mezera[b] = x
                spojit[a] = '\n\n' + ('\\sazbaprazdny%s\n' % ('' if m[5] == '1' else '[%s]' % m[5]) if m[2] else '')
                nasl.add(b)
        # definice stylu = nejčastější podoba odstavců, které mají jen svůj styl
        cetnost, jmena = OrderedDict(), {}
        for n, (jm, k, _, _, _) in enumerate(O):
            cetnost.setdefault(jm, Counter())[k] += 1
        zaklad = {jm: dict(c.most_common(1)[0][0]) for jm, c in cetnost.items()}
        mezi = {}
        for n, x in mezera.items():
            if n not in nasl:
                mezi.setdefault(O[n][0], Counter())[x] += 1
        for jm, c in mezi.items():
            if float(c.most_common(1)[0][0]):
                zaklad[jm]['mezi'] = c.most_common(1)[0][0] + 'mm'
        kod = '\n'.join(self.preambule + [x for x, _ in self.kody])
        obsazena = set(re.findall(r'[A-Za-z]+', kod))
        for jm in zaklad:
            jmena[jm] = jmeno_prostredi(jm, obsazena)
            obsazena.add(jmena[jm])
        pouzite = set()

        def zac(n):
            jm, k, t, holy, _ = O[n]
            k, d = dict(k), zaklad[jm]
            if n in mezera and float(mezera[n]):
                k['mezi'] = mezera[n] + 'mm'
            elif n not in mezera and 'mezi' in d:          # u jediného odstavce na ní nezáleží
                k['mezi'] = d['mezi']
            if not k and not {x for x in d if x != 'mezi'}:
                return None
            pouzite.add(jm)
            odch = [(x, k.get(x, 'ne' if x in ('tucne', 'kurziva') else 'ano' if x == 'deleni' else '-')) for x in KLICE if k.get(x) != d.get(x)]
            r = '\\begin{%s}' % jmena[jm]
            if odch:
                r += '[%s]' % ', '.join('%s=%s' % y for y in odch)
            return r + ('[]' if not odch and t.startswith('\x03') else '') + '\n'

        def nahrad(s):
            konce = {}

            def znak(m):
                n = int(m[2])
                if m[1] == 'Z':
                    if n in nasl:
                        return ''
                    r = zac(n)
                    jm = O[n]
                    konce[n] = '\n\\end{%s}' % jmena[jm[0]] if r else jm[3][len(jm[2]):]
                    return r or ''
                if n in spojit:
                    return ''
                while n in nasl:                           # konec patří prvnímu odstavci řady
                    n = zpet[n]
                return konce[n]
            return re.sub(r'\x11([ZK])(\d+)\x12', znak, s)
        zpet = {}

        def spoj(m):
            a = int(m[1])
            if a in spojit and int(m[7]) in nasl:
                zpet[int(m[7])] = a
                return m[0][:m[0].index('\x12') + 1] + spojit[a]
            return m[0]
        hotove = [nahrad(VZOR.sub(spoj, s)) for s in casti]
        defs = ''
        for jm in sorted(pouzite, key=lambda x: jmena[x]):
            defs += '%% %s\n\\sazbastyl{%s}{%s}\n' % (ceske_jmeno(jm), jmena[jm], ', '.join(
                '%s=%s' % (x, zaklad[jm][x]) for x in KLICE if x in zaklad[jm]))
        return defs, hotove

    @staticmethod
    def sloupce_stylu(e):
        """Sloupce ze stylu oddílu nebo stránky: (počet, mezera v mm, čára (tloušťka v bodech, barva) nebo None, různě široké), jinak None."""
        sl = e.find('.//' + N('style:columns')) if e is not None else None
        n = int(A(sl, 'fo:column-count', '1') or 1) if sl is not None else 1
        if n < 2:
            return None
        jedn = list(sl.iter(N('style:column')))
        mez = mm(A(sl, 'fo:column-gap')) or max([mm(A(a, 'fo:end-indent')) + mm(A(b, 'fo:start-indent')) for a, b in zip(jedn, jedn[1:])] or [0])
        c = sl.find(N('style:column-sep'))
        cara = (max(mm(A(c, 'style:width')) / 25.4 * 72.27, 0.3), A(c, 'style:color', '#000000')[1:].upper()) \
            if c is not None and A(c, 'style:style', 'solid') != 'none' and mm(A(c, 'style:width')) > 0 else None
        # poměrná šířka v sobě má i okraje sloupce, u krajních je jen jeden
        sir = [float((A(x, 'style:rel-width') or '0').rstrip('*') or 0) for x in jedn]
        return min(n, 10), mez, cara, len(sir) == n and min(sir) > 0 and max(sir) / min(sir) > 1.15

    def do_sloupcu(self, s, sl, hvezda=''):
        """Obalí text sloupci. Nová strana a změna stylu stránky musí být mimo ně, tam se sloupce přeruší."""
        n, mez, cara, _ = sl
        self.sloupce = True
        zac = '\\sazbasloupce{%.2fmm}{%s}{%s}\\begin{multicols%s}{%d}\\raggedcolumns\n' % (
            (mez,) + (('%.2fpt' % cara[0], cara[1]) if cara else ('0pt', '000000')) + (hvezda, n))
        kon = '\n\\end{multicols%s}\n' % hvezda
        out, posl, kusy = '', 0, []
        for m in ZLOM_STRANY.finditer(s):
            pred = s[:m.start()]
            if pred.count('\\begin{itemize}') == pred.count('\\end{itemize}'):       # uvnitř seznamu sloupce přerušit nejde
                kusy += [(s[posl:m.start()], ''), ('', m[0])]
                posl = m.end()
        for t, zl in kusy + [(s[posl:], '')]:
            out += zl or (zac + t.strip('\n') + kon if re.sub(r'\\sazba\w+(?:\{[^{}]*\})*|\s', '', t) else t)
        return out

    def oddil_ve_sloupcich(self, e, v_ramci):
        """Oddíl s více sloupci, nebo None, když se má vysázet obyčejně."""
        sl = self.sloupce_stylu(self.S.st.get(('section', A(e, 'text:style-name'))))
        if not sl:
            return None
        if v_ramci or self.vtab or self.sl:
            self.pozn('Text ve více sloupcích se tady vysází v jednom sloupci (oddíl je v tabulce, rámečku nebo v jiných sloupcích)', '', e)
            return None
        if sl[3]:
            self.pozn('Sloupce mají ve Writeru různou šířku, vysázel jsem je stejně široké', '', e)
        zac = self.konec_obtekani()
        s = self.S.st.get(('section', A(e, 'text:style-name')))
        vl = next((x for x in s if q(x) == 'style:section-properties'), None)
        nevyv = vl is not None and A(vl, 'text:dont-balance-text-columns') == 'true'
        prvni = next((x for x in e.iter() if q(x) in ('text:p', 'text:h', 'table:table')), None)      # mezera nad sloupci, uvnitř nich zmizí
        if self.pred is not None and prvni is not None:
            nad = mm(self.S('table' if q(prvni) == 'table:table' else 'paragraph', A(prvni, 'table:style-name') or A(prvni, 'text:style-name')).get('margin-top'))
            pod = self.parskip if self.pred[0] == 'nadpis' else self.pred[2]
            nad = pod + nad if self.scitat or self.pred[0] == 'nadpis' else max(pod, nad)
            zac += '\\par\\vspace{%.2fmm}' % nad if nad > 0.2 else ''
            zac += '\\nopagebreak\n' if self.pred[0] == 'nadpis' else '\n'
        self.sl, sirka, strana = sl, self.sirka, self.sirka_strany
        self.sirka = (sirka - (sl[0] - 1) * sl[1]) / sl[0]
        r = self.bloky(list(e), v_ramci)
        # uvnitř se mohl změnit styl stránky
        self.sl, self.sirka = None, sirka if self.sirka_strany == strana else self.sirka_strany
        self.pred = ('jine', '', self.parskip)
        return zac + self.do_sloupcu(r, sl, '*' if nevyv else '')

    def obtek(self, umist, obsah):
        """Objekt, který text obtéká. Místo na straně hlídá až LaTeX; když se nevejde, počká na další stranu."""
        self.obteka = True
        pozn = '\\sazbapozt\n' if '\\sazbapozt ' in obsah else ''
        return '\\sazbaobtek{%s}{%smm}{%s}\n' % (umist[5], umist[6:], obsah.replace('\\sazbapozt ', '')) + pozn

    def konec_obtekani(self):
        if not self.obteka:
            return ''
        self.obteka = False
        return '\\sazbaobtekkon\n'

    def je_popisek(self, p):
        return p is not None and q(p) == 'text:p' and p.find('.//' + N('text:sequence')) is not None \
            and 'Caption' in self.S.predci('paragraph', A(p, 'text:style-name'))

    def popisek_k(self, p, tabulka=False):
        """Je odstavec popiskem sousedního obrázku? Pozná i popisek napsaný ručně, bez automatického čísla."""
        if p is None or q(p) != 'text:p' or any(q(x).startswith('draw:') for x in p.iter()):
            return False
        t = cisty_text(p).strip()
        if self.je_popisek(p):
            return not tabulka or A(p.find('.//' + N('text:sequence')), 'text:name') not in ('Table', 'Tabulka')
        v = self.S('paragraph', A(p, 'text:style-name'))
        if not t or len(t) > 400 or re.match(r'(?:Tabulka|Tab\.|Table)\s*\d', t) or v.get('break-before') == 'page' or v.get('master-page-name'):
            return False
        # za číslem musí být dvojtečka, tečka nebo pomlčka; „Obrázek 3 ukazuje…“ je běžná věta
        if OBRAZEK_CISLO.match(t):
            return True
        return not tabulka and any(re.search('caption|popisek|titulek', x, re.I) for x in self.S.predci('paragraph', A(p, 'text:style-name')))

    def text_za(self, prvky, i):
        """Následuje za obrázkem text, který vyplní místo pod nadpisem, když se obrázek přesune na další stranu?"""
        while i < len(prvky) and q(prvky[i]) == 'text:p' and not cisty_text(prvky[i]).strip() and prvky[i].find('.//' + N('draw:frame')) is None \
                and self.S('paragraph', A(prvky[i], 'text:style-name')).get('break-before') != 'page':
            i += 1
        if i >= len(prvky) or q(prvky[i]) not in ('text:p', 'text:list') or not ''.join(prvky[i].itertext()).strip() or self.popisek_nad(prvky, i):
            return False
        p = prvky[i] if q(prvky[i]) == 'text:p' else next(prvky[i].iter(N('text:p')), None)
        if p is None or q(prvky[i]) == 'text:list' and next(prvky[i].iter(N('text:h')), None) is not None:
            return False
        v = self.S('paragraph', A(p, 'text:style-name'))
        return v.get('break-before') != 'page' and not v.get('master-page-name') and bool(cisty_text(p).strip())

    def obrazek_nadpisu(self, r, out):
        """Prostředí pro obrázek hned pod nadpisem bez dalšího textu; None = obrázek je skoro na celou stranu."""
        if max([float(x) for x in re.findall(r'height=([\d.]+)mm', r)] or [0]) > self.vyska * 0.85:
            return None
        i = len(out)
        while i and ('%nadpis' in out[i - 1][-12:] or not out[i - 1].strip()):
            i -= 1
        if any('%nadpis' in x for x in out[i:]) and not any('clearpage' in x for x in out[i:]):
            out.insert(i, '\n\\sazbapredobr')
        return 'obrazekpodnadpisem', ''

    def popisek_nad(self, prvky, i):
        """Popisek stojí nad obrázkem: před ním není nic, k čemu by mohl patřit, a obrázek nemá vlastní popisek pod sebou."""
        p, obr = prvky[i], prvky[i + 1] if i + 1 < len(prvky) else None
        return self.popisek_k(p, True) and self.samotny_obrazek(obr) and not self.popisek_k(prvky[i + 2] if i + 2 < len(prvky) else None) \
            and not (i and (q(prvky[i - 1]) == 'table:table' or any(q(x).startswith('draw:') for x in prvky[i - 1].iter())))

    def samotny_obrazek(self, p):
        """Odstavec, ve kterém je jen obrázek (i víc obrázků), bez textu a bez zalomení strany."""
        if p is None or q(p) != 'text:p' or p.find('.//' + N('draw:image')) is None or cisty_text(p).strip():
            return False
        v = self.S('paragraph', A(p, 'text:style-name'))
        return v.get('break-before') != 'page' and not v.get('master-page-name') and not any(self.obtekani(x) for x in p if q(x) == 'draw:frame')

    def plovouci(self, p, dalsi):
        """Kolik odstavců tvoří obrázek s popiskem, který se smí přesunout (0 = žádný)."""
        if self.sl or not self.nast['plovouci'] or self.uvod and not self.byl_text or self.vtab or q(p) != 'text:p' or p.find('.//' + N('draw:image')) is None:
            return 0
        v = self.S('paragraph', A(p, 'text:style-name'))
        if v.get('break-before') == 'page' or v.get('master-page-name'):
            return 0
        if self.je_popisek(p):                             # obrázek i popisek v jednom odstavci
            return 1
        ramy = [x for x in p if q(x) == 'draw:frame']
        mimo = (p.text or '') + ''.join((x.tail or '') + ('' if q(x) in ('draw:frame', 'text:soft-page-break', 'text:s')
                                                          else ''.join(x.itertext())) for x in p)
        if mimo.strip() or not ramy:
            return 0
        if any(self.je_popisek(y) for r in ramy for y in r.iter(N('text:p'))):
            return 1                                       # rámeček s obrázkem a popiskem
        if self.popisek_k(dalsi):
            return 2
        return 1 if self.jen_obrazky(p) else 0

    def jen_obrazky(self, p):
        """Odstavec, ve kterém jsou jen větší obrázky bez popisku. Malé (vzorec, ikona, čára) zůstávají na místě."""
        ramy = [x for x in p if q(x) == 'draw:frame']
        return self.nast['plovouci'] == 2 and bool(ramy) and max(mm(A(x, 'svg:height')) for x in ramy) >= 30 and all(
            x.find(N('draw:image')) is not None and x.find(N('draw:object')) is None and A(x, 'text:anchor-type') != 'page' for x in ramy)

    def volne_obrazky(self, p):
        """Obrázky bez popisku: rozdělí je do řádků jako Writer a každý vyšší řádek se smí přesunout zvlášť."""
        self.uprav_mezery(p)
        v = self.S('paragraph', A(p, 'text:style-name'))
        zar = {'center': 'center', 'end': 'right', 'right': 'right'}.get(v.get('text-align'), 'left')
        rady = []                                          # [umístění, šířka, výška, obrázky]
        for x in p:
            if q(x) != 'draw:frame':
                continue
            s = self.ramec(x)
            if not s:
                continue
            m = re.match('\x0e([^\x10]*)\x10(.*)\x0f$', s, re.S)
            um, s = m.groups() if m else ('', s)
            m = re.search(r'width=([\d.]+)mm,height=([\d.]+)mm', s)
            w, h = (float(m[1]), float(m[2])) if m else (40, 6)
            if not um and rady and not rady[-1][0] and rady[-1][1] + w <= self.sirka:
                rady[-1][1:] = [rady[-1][1] + w, max(rady[-1][2], h), rady[-1][3] + (' ' if (x.tail or '').strip(' ') != (x.tail or '') else '') + s]
            else:
                rady.append([um, w, h, s])
        skup, vys = [], 0
        for um, w, h, s in rady:                           # nízké řádky zůstanou pohromadě
            blok = self.blok_ramu(um or zar, s).strip()
            if skup and vys + h <= self.vyska * 0.55:
                skup[-1] += '\n' + blok
                vys += h
            else:
                skup.append(blok)
                vys = h
        kot = ''.join(self.kotva(A(x, 'text:name')) for x in p.iter() if q(x) in ('text:bookmark', 'text:bookmark-start')
                      and A(x, 'text:name') in self.odkazy)
        self.zacalo = True
        return [kot + s if i == 0 else s for i, s in enumerate(skup)]

    def tab_obrazku(self, tb, dalsi):
        """Tabulka, která jen skládá obrázky vedle sebe, se smí přesunout i s popisky."""
        if self.sl or not self.nast['plovouci'] or self.uvod and not self.byl_text or self.vtab or tb.find('.//' + N('draw:image')) is None \
                or tb.find('.//' + N('text:h')) is not None or len(list(tb.iter(N('table:table-row')))) > 8:
            return 0
        v = self.S('table', A(tb, 'table:style-name'))
        if v.get('break-before') == 'page' or v.get('master-page-name'):
            return 0
        pop = [p for p in tb.iter(N('text:p')) if self.je_popisek(p)]
        if any(len(cisty_text(p)) > 60 for p in tb.iter(N('text:p')) if not self.je_popisek(p)):
            return 0
        if pop:
            return 1
        return 2 if self.popisek_k(dalsi, True) else 0

    def bloky(self, prvky, v_ramci=False, seznam=None):
        out, prvky, preskoc = [], list(prvky), 0
        for por, e in enumerate(prvky):
            t = q(e)
            if preskoc:
                preskoc -= 1
                continue
            if self.obteka and not v_ramci and not self.vtab and (
                    t in ('table:table', 'text:table-of-content', 'text:alphabetical-index') or self.je_latex('paragraph', e) or t.startswith('draw:')
                    or t == 'text:list' and any(q(x) in ('table:table', 'draw:frame') for x in e.iter())):
                out.append(self.konec_obtekani())
            if self.je_latex('paragraph', e):
                if self.je_latex('paragraph', e, PREAMBULE):
                    continue
                sk = [e]
                while por + len(sk) < len(prvky) and self.je_latex('paragraph', prvky[por + len(sk)]) and \
                        not self.je_latex('paragraph', prvky[por + len(sk)], PREAMBULE):
                    sk.append(prvky[por + len(sk)])
                r = self.blok_latexu(sk)
                if not r:
                    self.kod_bez_stylu(prvky[por - 1] if por else None)
                if r:
                    out.append('' if v_ramci else self.strana(self.S('paragraph', A(e, 'text:style-name'))))
                    out.append('\n%s\\par\n' % r)
                    self.pred, self.posl_kod, self.uvod, self.zacalo = ('jine', '', 0), False, self.uvod, True
                self.prazdne, preskoc = 0, len(sk) - 1
                continue
            dalsi = prvky[por + 1] if por + 1 < len(prvky) else None
            obt = t == 'text:p' and not v_ramci and any(q(x) == 'draw:frame' and self.obtekani(x) for x in e)
            n = 0 if v_ramci or obt or seznam is not None or self.uroven(e) >= 3 else self.tab_obrazku(e, dalsi) if t == 'table:table' else self.plovouci(e, dalsi)
            nad = t == 'text:p' and not v_ramci and not self.vtab and seznam is None and self.popisek_nad(prvky, por)
            if nad and not n and self.nast['plovouci'] and not self.sl and not (self.uvod and not self.byl_text) and self.uroven(dalsi) < 3 \
                    and self.S('paragraph', A(e, 'text:style-name')).get('break-before') != 'page':
                n = 2
            if n:
                out.append(self.konec_obtekani())
                pm, self.pred = self.pred, ('jine', '', 0)
                sam = pm is not None and pm[0] == 'nadpis' and not self.text_za(prvky, por + n)
                if t == 'text:p' and n == 1 and not self.je_popisek(e) and self.jen_obrazky(e) and not any(
                        self.je_popisek(y) for y in e.iter(N('text:p'))):
                    self.v_plov, self.v_krabici = True, self.v_krabici + 1
                    for r in self.volne_obrazky(e):
                        pr = sam and self.obrazek_nadpisu(r, out) or ('figure', '[!htb]')
                        sam = False                        # další obrázky za prvním se smějí přesunout
                        out.append('\\begin{%s}%s\\sazbaid{%d}\\parskip=0pt\\relax\n%s\n\\end{%s}\n' % (*pr, self.id_prvku(e), r, pr[0]))
                    self.v_plov, self.v_krabici = False, self.v_krabici - 1
                    self.pred, self.posl_kod, self.prazdne = ('jine', '', self.parskip), False, 0
                    continue
                self.v_plov, self.v_krabici = 'popisek', self.v_krabici + 1
                r = ''.join(self.odstavec(x) if q(x) == 'text:p' else self.tabulka(x) for x in prvky[por:por + n])
                self.v_plov, self.v_krabici = False, self.v_krabici - 1
                r = re.sub(r'^(?:\s|\\vspace\*?\{[^}]*\})+', '', r).rstrip()
                r = re.sub(r'\\nopagebreak$', '', r)
                if t == 'text:p':                          # rámečky vedle sebe: krajní k okrajům textu
                    r = re.sub(r'\\end\{minipage\}(?:\s|\\ |~|\\quad)*\\begin\{minipage\}', lambda m: r'\end{minipage}\hfill\begin{minipage}', r)
                pr = sam and self.obrazek_nadpisu(r, out) or ('figure', '[!htb]')
                out.append('\\begin{%s}%s\\sazbaid{%d}\\parskip=0pt\\relax\n%s\n\\end{%s}\\sazbapozt\n' % (*pr, self.id_prvku(e), r, pr[0]))
                self.pred, self.posl_kod, self.prazdne, preskoc = ('jine', '', self.parskip), False, 0, n - 1
                continue
            if t != 'text:p':
                if t in ('text:list', 'table:table') and self.prazdne and not v_ramci and not self.vtab:
                    out.append(self.prazdne_kodu())
                self.prazdne = 0
            if t == 'text:h':
                n = self.nadpis_na_strane(e, seznam)
                out.append(n)
                self.posl_kod = False
            elif t == 'text:p':
                k = len(self.dalsi_pisma), self.prazdne
                o = self.odstavec(e, v_ramci)
                if (nad or self.samotny_obrazek(e) and self.popisek_k(dalsi)) and o.strip() and not o.rstrip().endswith('\\nopagebreak'):
                    o = o.rstrip('\n') + '\\nopagebreak\n'    # nepřesouvaný obrázek drží u svého popisku
                out.append(o)
                if o.strip():
                    self.posl_kod = self.prazdne == 0 and self.je_kod(e)
            elif t == 'text:list':
                r = self.seznam(e)
                out.append(r)
                self.pred = ('nadpis' if '%nadpis' in r[-12:] else 'jine', '', self.mez_seznamu)
                posl = list(e.iter(N('text:p')))
                if self.pred[0] == 'jine' and posl and q(dalsi) == 'text:p' if dalsi is not None else False:
                    nad = mm(self.S('paragraph', A(dalsi, 'text:style-name')).get('margin-top'))
                    if self.mezi_odstavci(posl[-1], dalsi) < 0.01 and self.mez_seznamu + nad > 0.3:   # „nepřidávat mezi odstavce stejného stylu“
                        self.pred = ('jine', '', -nad)
                self.posl_kod = False
            elif t == 'table:table':
                tv = self.S('table', A(e, 'table:style-name'))
                if not self.vtab and not v_ramci and (tv.get('master-page-name') in self.S.master or tv.get('break-before') == 'page' and self.zacalo):
                    out.append(self.strana(tv))
                    self.pred = None
                self.zacalo = self.zacalo or not self.vtab
                pm = self.pred
                r = self.cil(e) * (not self.vtab) + self.tabulka(e)
                nad, pod = mm(tv.get('margin-top')), mm(tv.get('margin-bottom'))
                if pod < 0.2 and dalsi is not None and (q(dalsi) == 'text:h' or q(dalsi) == 'text:list' and dalsi.find('.//' + N('text:h')) is not None):
                    pod = 0.21                             # nad nadpisem je mezera už ze stylu nadpisu
                pre = max(nad, 0.5) if pm is None else self.parskip + 0.5 + nad if pm[0] == 'nadpis' else \
                    max(pm[2] + nad if self.scitat else max(pm[2], nad), 1)
                drz = pm is not None and (pm[0] == 'nadpis' or 'nopagebreak' in (out[-1] if out else '')[-20:])
                out.append('\\setlength\\LTpre{%.2fmm}\\setlength\\LTpost{%.2fmm}\\sazbaLTpen=%d ' % (
                    pre, pod if pod > 0.2 else 3, 10000 if drz else 0) + r if not self.vtab else r)
                self.pred, self.posl_kod = ('jine', '', 0 if pod > 0.2 else self.parskip), False
            elif t == 'text:table-of-content':
                out.append(self.obsah(e))
            elif t == 'text:alphabetical-index':
                out.append(self.rejstrik(e, v_ramci))
            elif t in ('text:illustration-index', 'text:table-index') and e in self.seznamy_popisku:
                out.append(self.seznam_popisku(e, v_ramci))
            elif t in ('text:section', 'text:index-body', 'text:index-title', 'text:numbered-paragraph', 'text:illustration-index', 'text:table-index',
                       'text:bibliography', 'text:user-index', 'text:object-index'):
                if t not in ('text:section', 'text:index-body', 'text:index-title', 'text:numbered-paragraph', 'text:bibliography'):
                    self.pozn('Seznam obrázků, tabulek nebo literatury má čísla stran z Writeru, v PDF nemusí sedět', '', e)
                r = self.oddil_ve_sloupcich(e, v_ramci) if t == 'text:section' else None
                out.append(self.cil(e) + (self.bloky(list(e), v_ramci) if r is None else r))
            elif t == 'draw:frame' or t.startswith('draw:'):
                pr, s, za = self.rozdel_bloky(self.ramec(e) if t == 'draw:frame' else self.tvar(e))
                out.append(''.join(self.blok_ramu(*b) + '\n' for b in pr) + (s + '\\par\n' if s.strip() else ''))
            elif t.startswith('text:') and not t.endswith('-source') and t not in (
                    'text:sequence-decls', 'text:tracked-changes', 'text:variable-decls', 'text:user-field-decls'):
                out.append(self.bloky(list(e), v_ramci))   # neznámý oddíl: text z něj se nesmí ztratit
        for i in range(1, len(out)):              # dva nadpisy těsně po sobě
            if out[i - 1].endswith('%nadpis\n') and out[i].startswith('\n\\') and '%nadpis' in out[i] \
                    and 'clearpage' not in out[i]:
                d = [[x or y for x, y in re.findall(r'\\((?:sub)*section|(?:sub)?paragraph)[*\[]|\\sazbanadpis(?:\[[^\]]*\])?\{(\w+)\}', o)][-1] for o in (out[i - 1], out[i])]
                out[i] = '\n\\sazbamezinadpisy{%s}{%s}' % tuple(d) + out[i][1:]
        return self.spoj_ramce(''.join(self.retez_nadpisu(out)))

    @staticmethod
    def retez_nadpisu(out):
        """Nadpis drží u následujícího textu. Dlouhou řadu nadpisů je ale nutné smět rozdělit mezi strany."""
        i = 0
        while i < len(out):
            j = i
            while j < len(out) and (out[j].endswith('%nadpis\n') or i < j and not out[j].strip()):
                j += 1
            for k in range(i + 1, j - 2):
                if out[k].strip():
                    out[k] = '\n\\sazbasmizlomit' + out[k]
            i = j + 1
        return out

    def je_kod(self, p):
        jm = A(p, 'text:style-name')
        return 'Preformatted Text' in self.S.predci('paragraph', jm) or self.je_mono(self.S('paragraph', jm))

    def je_kapitola(self, p):
        """Je odstavec ve Writeru kapitolou 1. úrovně? Pak patří i do záhlaví."""
        if q(p) == 'text:h':
            return A(p, 'text:outline-level', '1') == '1'
        jm = A(p, 'text:style-name')
        while jm:
            st = self.S.st.get(('paragraph', jm))
            if st is None:
                return False
            if A(st, 'style:default-outline-level') is not None:
                return A(st, 'style:default-outline-level') == '1'
            jm = A(st, 'style:parent-style-name')
        return False

    def obsah(self, e):
        zd = e.find(N('text:table-of-content-source'))
        ur = int(A(zd, 'text:outline-level', '3')) if zd is not None else 3
        nad = next((x for t in e.iter(N('text:index-title')) for x in t.iter() if q(x) in ('text:p', 'text:h')), None)
        zahl = nad is not None and self.je_kapitola(nad)
        titul = ''.join(nad.itertext()) if nad is not None else 'Obsah'
        pred = ''
        if nad is not None:
            pred = self.strana(self.S('paragraph', A(nad, 'text:style-name')))
        hore = '\\sazbahore\\kern-\\parskip ' if self.mez_nahore and titul and ('clearpage' in pred or not self.zacalo) else ''    # mezera nad názvem i nahoře na straně
        self.zacalo, self.uvod = True, False
        self.pred = ('jine', '', self.parskip)
        return '\n%s\\hypersetup{pageanchor=true}\\renewcommand\\contentsname{%s}\\setcounter{tocdepth}{%d}' \
               '%s\\sazbaobsah{%s}\n' % (pred, tex(titul), min(ur, 5), hore, tex(titul) if zahl else '')

    # ---------- rejstřík
    def najdi_hesla(self, telo):
        """Značky rejstříku v textu: heslo -> štítky, z nichž se zjistí strana v PDF."""
        self.rej_znacky, self.rej_hesla, self.rej_druhy = {}, {}, {}
        if telo.find('.//' + N('text:alphabetical-index')) is None:
            return

        def text_za(p, z):                                 # text mezi začátkem a koncem značky
            s, stav = [], [0]

            def jdi(e):
                for x in e:
                    if x is z:
                        stav[0] = 1
                    elif q(x) == 'text:alphabetical-index-mark-end' and A(x, 'text:id') == A(z, 'text:id'):
                        stav[0] = 2
                    if stav[0] == 1 and x is not z:
                        s.append(x.text or '')
                    jdi(x)
                    if stav[0] == 1:
                        s.append(x.tail or '')
            jdi(p)
            return ''.join(s)
        for p in telo.iter():
            if q(p) not in ('text:p', 'text:h'):
                continue
            for x in p.iter():
                if q(x) not in ('text:alphabetical-index-mark', 'text:alphabetical-index-mark-start') or x in self.rej_znacky:
                    continue
                h = A(x, 'text:string-value') if q(x) == 'text:alphabetical-index-mark' else text_za(p, x)
                h = self.rej_klic(h or '')
                self.rej_znacky[x] = 'rej:%d' % (len(self.rej_znacky) + 1)
                self.rej_hesla.setdefault(h, []).append(self.rej_znacky[x])
                self.rej_druhy.setdefault(h, set()).add((A(x, 'text:key1'), A(x, 'text:key2')))

    @staticmethod
    def rej_klic(s):
        return re.sub(r'\s+', ' ', s).strip().casefold()

    def rej_kotva(self, x):
        return r'\leavevmode\phantomsection\label{%s}' % self.rej_znacky[x]

    def rejstrik(self, e, v_ramci):
        st = self.S.st.get(('section', A(e, 'text:style-name')))
        sl = st.find('.//' + N('style:columns')) if st is not None else None
        n = min(int(A(sl, 'fo:column-count', '1') or 1), 6) if sl is not None else 1
        mez = mm(A(sl, 'fo:column-gap')) if sl is not None else 0
        if n > 1 and not mez:
            mez = max([mm(A(c, 'fo:start-indent')) + mm(A(c, 'fo:end-indent')) for c in sl] or [0])
        mez, n = mez or 5, 1 if self.sl else n
        telo = e.find(N('text:index-body'))
        telo = telo if telo is not None else []
        tit = [x for x in telo if q(x) == 'text:index-title']
        nadp = ''.join(self.bloky(list(x), v_ramci) for x in tit)
        videna, sirka = set(), self.sirka
        self.v_rejstriku = videna
        if n > 1:
            self.sirka = (sirka - (n - 1) * mez) / n
        s = self.bloky([x for x in telo if q(x) != 'text:index-title'], v_ramci)
        self.sirka, self.v_rejstriku = sirka, None
        chybi = [h for h in self.rej_hesla if h and h not in videna]
        if chybi:
            self.pozn('Rejstřík ve Writeru není aktuální (pravým tlačítkem: Aktualizovat rejstřík), chybí v něm', ', '.join(chybi[:3]))
        self.pred = ('jine', '', self.parskip)
        if n > 1 and s.strip():
            self.sloupce = True
            m = re.match(r'\s*\\vspace\*?\{([\d.]+)mm\}', s)     # mezera na začátku sloupce by zmizela
            nad, s = (max(float(m[1]), 2), s[m.end():]) if m else (2, s)
            s = '\\vspace{%.2fmm}\\nopagebreak\\begin{multicols}{%d}\\raggedcolumns\n%s\\end{multicols}' % (nad, n, s)
        return '%s\n{\\hypersetup{linkcolor=black}\\setlength\\columnsep{%.2fmm}\\setlength\\columnseprule{0pt}\\setlength\\multicolsep{0pt}%s\\par}\n' % (nadp, mez, s) \
            if n > 1 else '%s\n{\\hypersetup{linkcolor=black}%s\\par}\n' % (nadp, s)

    # ---------- seznam obrázků a tabulek
    def pripravi_seznamy(self, telo):
        """Které popisky patří do kterého seznamu. Jejich čísla stran se zjistí v PDF."""
        self.seznamy_popisku = {}
        for e in telo.iter():
            if q(e) not in ('text:illustration-index', 'text:table-index'):
                continue
            zd = e.find(N(q(e) + '-source'))
            rada = A(zd, 'text:caption-sequence-name') if zd is not None and A(zd, 'text:use-caption', 'true') != 'false' else None
            jm = [k for k, (x, p) in self.popisky.items() if rada and A(x, 'text:name') == rada and p is not None]
            if jm:
                self.seznamy_popisku[e] = jm
                self.s_cislem |= set(jm)
                self.odkazy |= set(jm)

    def seznam_popisku(self, e, v_ramci):
        zd, telo = e.find(N(q(e) + '-source')), e.find(N('text:index-body'))
        druh = A(zd, 'text:caption-sequence-format', 'text')
        s, styl = '', None
        for x in (telo if telo is not None else []):
            if q(x) == 'text:index-title':
                nad = next((y for y in x if q(y) in ('text:p', 'text:h') and ''.join(y.itertext()).strip()), None)
                if nad is not None and q(nad) == 'text:p' and self.je_kapitola(nad):
                    zn = '\\sazbaznak{1}{%s}' % tex(''.join(nad.itertext()))
                    s += self.bloky(list(x), v_ramci) + zn + '\\nopagebreak\n'
                else:
                    s += self.bloky(list(x), v_ramci)
            elif q(x) == 'text:p' and styl is None:
                styl = A(x, 'text:style-name')
        if styl is None:
            sab = next((x for x in zd if q(x).endswith('-entry-template')), None)
            styl = A(sab, 'text:style-name', 'Standard') if sab is not None else 'Standard'
        self.uvod, self.v_seznamu = False, True
        for jm in self.seznamy_popisku[e]:
            x, p = self.popisky[jm]
            r = ET.Element(N('text:p'), {N('text:style-name'): styl})
            if druh == 'text' and any(self.je_latex('text', y) for y in p.iter()):
                self.opis(p, r)                            # vzorec v popisku zůstane vzorcem
            else:
                r.text = self.cast_popisku(jm, druh) or self.cast_popisku(jm, 'text')
            ET.SubElement(r, N('text:tab'))
            ET.SubElement(r, N('text:sequence-ref'), {N('text:ref-name'): jm, N('text:reference-format'): 'page'})
            o = self.odstavec(r, v_ramci)
            s += o
        self.v_seznamu = False
        self.pred = ('jine', '', self.parskip)
        return '\n{\\hypersetup{linkcolor=black}%s\\par}\n' % s

    def opis(self, p, cil):
        """Text popisku včetně úseků LaTeXu, bez obrázku a ostatního formátování."""
        def pridej(s):
            if len(cil):
                cil[-1].tail = (cil[-1].tail or '') + s
            else:
                cil.text = (cil.text or '') + s
        pridej(p.text or '')
        for x in p:
            if self.je_latex('text', x):
                y = ET.SubElement(cil, N('text:span'), dict(x.attrib))
                y.text = self.surovy(x)
            elif x in self.poradi:
                pridej(self.poradi[x])
            elif q(x) == 'text:s':
                pridej(' ')
            elif q(x) not in ('text:note', 'office:annotation') and not q(x).startswith('draw:'):
                self.opis(x, cil)
            pridej(x.tail or '')

    def zarazky(self, jm, znak=False):
        """Tabulátory stylu odstavce: (poloha, druh, výplň ano/ne nebo její znak)."""
        def vypln(x):
            c = (A(x, 'style:leader-text') or '').strip()
            je = A(x, 'style:leader-style', 'none') != 'none' or bool(c)
            return je if not znak else (c[:1] or '.') if je else ''
        while jm:
            st = self.S.st.get(('paragraph', jm))
            if st is None:
                return []
            z = st.find('.//' + N('style:tab-stops'))
            if z is not None:
                return [(mm(A(x, 'style:position')), A(x, 'style:type', 'left'), vypln(x)) for x in z]
            jm = A(st, 'style:parent-style-name')
        return []

    def iniciala(self, jm, v, t):
        """Velké písmeno přes několik řádků na začátku odstavce."""
        e = None
        while jm and e is None:
            st = self.S.st.get(('paragraph', jm))
            if st is None:
                return t
            e, jm = st.find('.//' + N('style:drop-cap')), A(st, 'style:parent-style-name')
        radku = int(A(e, 'style:lines', '1')) if e is not None else 1
        if radku < 2:
            return t
        delka = A(e, 'style:length', '1')
        m = re.match(r'((?:\\text(?:bf|it|color\[HTML\]\{\w+\})\{)*)([^\\{}~\s\x00-\x1f]%s)' % ('+' if delka == 'word' else '{1,%d}' % int(delka)), t)
        # odstavec kratší než řádek nechá Writer bez iniciály; jinak musí začínat písmenem, ne obrázkem nebo odkazem
        if not m or len(re.sub(r'\\\w+|[{}]', '', t)) * (pt(v.get('font-size')) or 11) * 0.16 < self.sirka:
            return t
        s = m[1] + m[2] + '}' * len(re.findall(r'\\text\w+', m[1]))
        if A(e, 'style:style-name'):
            w = zdedit(dict(v), self.S('text', A(e, 'style:style-name'), False))
            w['font-size'] = v.get('font-size', '')
            s = self.obal(s, w, v)
        return r'\sazbainiciala{%d}{%.2fmm}{%s}' % (min(radku, 9), mm(A(e, 'style:distance')), s) + m[1] + t[m.end():] + r'\par\sazbapodinicialou{%d}' % min(radku, 9)

    def zarazky_radku(self, jm, v, L, I):
        """Zarážky odstavce pro tabulátory uvnitř řádku; polohu tabulátoru spočítá až LaTeX, podle skutečné šířky textu."""
        r = []
        for x, druh, vypln in self.zarazky(jm, True):
            x -= 0 if self.tab_od_odsazeni else L
            zn = {'left': 'l', 'center': 'c', 'right': 'r', 'char': 'd'}.get(druh, 'l')
            r.append('%.2f%s%s' % (x, zn, {'': '', '_': '_', '-': '-'}.get(vypln, '.')))
        zac = I if I < -0.5 else 0             # předsazený odstavec začíná vlevo od svého okraje
        return r'\sazbazarazky{%s}{%.2f}{%.2f}' % (' '.join(r), mm(v.get('tab-stop-distance'), 12.5) or 12.5, zac)

    def prazdne_kodu(self):
        n, self.prazdne = self.prazdne, 0
        return '{\\fontsize{%g}{%g}\\selectfont\\vspace{%d\\baselineskip}}' % (self.kod_vel, self.kod_vel * 1.22, n) if n else ''

    def mezi_odstavci(self, a, b):
        """Mezera mezi dvěma odstavci podle stylů, jak ji dělá Writer (v mm)."""
        ja, jb = A(a, 'text:style-name'), A(b, 'text:style-name')
        va, vb = self.S('paragraph', ja), self.S('paragraph', jb)
        styl = lambda j: next((x for x in self.S.predci('paragraph', j) if not re.match(r'P\d+$', x)), j)
        stejne = styl(ja) == styl(jb)
        pod = 0 if stejne and va.get('contextual-spacing') == 'true' else max(mm(va.get('margin-bottom')), 0)
        nad = 0 if stejne and vb.get('contextual-spacing') == 'true' else max(mm(vb.get('margin-top')), 0)
        return pod + nad if self.scitat else max(pod, nad)

    def seznam(self, e, uroven=1, zdedeny=None, stav=None, bunka=False):
        jm = A(e, 'text:style-name') or zdedeny
        if e.find('.//' + N('text:h')) is not None:
            nad = []
            def projdi(x):
                for y in x:
                    if q(y) == 'text:h':
                        nad.append(self.nadpis_na_strane(y, jm))
                    elif q(y) in ('text:p', 'table:table'):
                        nad.append(self.bloky([y]))
                    else:
                        projdi(y)
            projdi(e)
            return ''.join(self.retez_nadpisu(nad))
        if stav is None:                                   # čítače všech úrovní; seznam může pokračovat v dřívějším
            pokr = A(e, 'text:continue-list')
            stav = self.sez_id.get(pokr) if pokr else self.sez_styl.get(jm) if A(e, 'text:continue-numbering') == 'true' else None
            stav = {} if stav is None else stav
            self.sez_styl[jm] = self.sez_id[e.get('{http://www.w3.org/XML/1998/namespace}id')] = stav
        polozky = [x for x in e if q(x) in ('text:list-item', 'text:list-header')]
        if not polozky:
            return ''
        L = self.S.seznamy.get(jm, {}).get(uroven)
        self.pocet['seznamů'] += uroven == 1
        # odsazení ze stylu seznamu, mezery mezi položkami ze stylu odstavce
        def poloha(X):
            if X is None:
                return None
            for y in X.iter():
                if A(y, 'fo:margin-left') is not None:
                    return mm(A(y, 'fo:margin-left')), -mm(A(y, 'fo:text-indent'))
            for y in X.iter():
                if A(y, 'text:min-label-width') is not None or A(y, 'text:space-before') is not None:
                    w = mm(A(y, 'text:min-label-width'))
                    return mm(A(y, 'text:space-before')) + w, w
            return None
        ted = poloha(L) or (6.0 * uroven, 5.0)
        nadr = poloha(self.S.seznamy.get(jm, {}).get(uroven - 1)) if uroven > 1 else (0, 0)
        lev = ted[0] - (nadr or (6.0 * (uroven - 1), 0))[0]
        lev = lev if lev > 0 else max(ted[1], 5.0)
        zn_sir = min(max(ted[1], 3.5), 25)
        op = polozky[0].find(N('text:p'))
        pv = self.S('paragraph', A(op, 'text:style-name')) if op is not None else {}
        mez = max(mm(pv.get('margin-top')), mm(pv.get('margin-bottom')))
        # mezeru mezi položkami určuje poslední odstavec položky, mezeru uvnitř položky první
        posl = max((x for x in polozky), key=lambda x: len(x.findall(N('text:p')))).findall(N('text:p'))
        kv = self.S('paragraph', A(posl[-1], 'text:style-name')) if posl else pv
        kon_mez = max(mm(kv.get('margin-top')), mm(kv.get('margin-bottom')))
        pokazde = [list(x.iter(N('text:p'))) for x in polozky]       # i s vnořenými seznamy
        self.mez_seznamu = mm(self.S('paragraph', A(pokazde[-1][-1], 'text:style-name')).get('margin-bottom')) if pokazde[-1] else kon_mez
        mez_konec = self.mez_seznamu
        vlastn = next((y for y in L.iter() if q(y) == 'style:list-level-properties'), None) if L is not None else None
        if vlastn is not None and A(vlastn, 'fo:text-align') in ('end', 'right') and ted[1] > 0:
            # číslo končí na místě odsazení, text začíná vždy stejně
            popisek = 'labelsep=%.2fmm,labelwidth=%.2fmm,align=right' % (max(ted[1], 1.2), max(lev - ted[1], 1))
        else:
            popisek = 'labelsep=1.2mm,labelwidth=%.2fmm,align=left' % (zn_sir - 1.2)
        rozm = 'leftmargin=%.2fmm,%s,itemsep=%.2fmm,parsep=%.2fmm plus 0.3mm' % (
            max(lev, zn_sir if uroven == 1 else lev), popisek, kon_mez - mez, mez)
        znak = A(L, 'text:bullet-char', '') if L is not None else ''
        if not znak or ord(znak[0]) >= 0xE000:             # značky z OpenSymbolu nahradit běžnými
            znak = '•–▪'[min(uroven, 3) - 1]
        ciselny = L is not None and q(L) == 'text:list-level-style-number'
        r = '\\begin{itemize}[label={},nosep,%s]\n' % rozm
        volne = not bunka and not self.v_boxu and not self.vtab
        if uroven == 1 and volne and self.pred is not None and self.pred[0] == 'p' and pokazde[0]:
            nad = mm(self.S('paragraph', A(pokazde[0][0], 'text:style-name')).get('margin-top'))
            nad = (self.pred[2] + nad if self.scitat else max(self.pred[2], nad)) - self.parskip
            r = ('\\vspace{%.2fmm}' % nad if abs(nad) > 0.3 else '') + r        # LaTeX sám přidá mezeru základního odstavce
        sirka, self.sirka = self.sirka, max(self.sirka - lev, 20)
        for por, p in enumerate(polozky):
            deti = [x for x in p if q(x) != 'text:number']
            op = deti[0] if deti and q(deti[0]) == 'text:p' else None
            ov = self.S('paragraph', A(op, 'text:style-name')) if op is not None else {}
            # záhlaví seznamu, odstavec s vypnutým číslováním a pouhá vnořená úroveň číslo nemají
            bez = q(p) == 'text:list-header' or op is None and deti and q(deti[0]) == 'text:list' or ov.get('list-style-name') == ''
            popis = ''
            if not bez:
                sv = A(p, 'text:start-value') or ''
                zac = int(A(L, 'text:start-value', '1')) if ciselny else 1
                stav[uroven] = int(sv) if sv.isdigit() else stav.get(uroven, zac - 1) + 1
                for k in [k for k in stav if k > uroven]:
                    del stav[k]
                popis = tex(self.popis_cisla(self.S.seznamy.get(jm, {}), uroven, stav) if ciselny else znak)
            if not bunka and (ov.get('break-before') == 'page' or ov.get('master-page-name') in self.S.master):
                s = self.strana(ov)
                r = s + r if por == 0 else r + s
                self.zacalo = True
            if por and pokazde[por - 1] and pokazde[por]:   # položky s jinou mezerou, než mají ostatní
                jinak = self.mezi_odstavci(pokazde[por - 1][-1], pokazde[por][0]) - kon_mez
                r += '\\vspace{%.2fmm}' % jinak if abs(jinak) > 0.3 else ''
            r += '\\item[{%s}] ' % popis
            for i, x in enumerate(deti):
                r += self.seznam(x, uroven + 1, jm, stav, bunka) if q(x) == 'text:list' else \
                    self.odstavec(x, bunka=999) + '\n' if q(x) == 'text:p' else self.bloky([x], v_ramci=bool(bunka))
                if i == 0 and len(deti) > 1:
                    r += '\\nopagebreak\n'
        self.sirka = sirka
        self.zacalo, self.mez_seznamu = self.zacalo or not bunka, mez_konec
        return r + '\\end{itemize}\n'

    # ---------- tabulky
    def bunka(self, c, sirka, jm):
        """Vrátí (značka do záhlaví, obsah buňky, je_nadpis)"""
        marka, out, nad = '', [], False

        def projdi(prvky, sez):
            nonlocal marka, nad
            for x in prvky:
                t = q(x)
                if t == 'text:h':
                    m, o = self.nadpis(x, sez, True)
                    marka, nad = m or marka, nad or bool(o)
                    out.append(o)
                elif t == 'text:p':
                    out.append(self.odstavec(x, bunka=sirka))
                elif t == 'text:list':
                    s = A(x, 'text:style-name') or sez
                    if x.find('.//' + N('text:h')) is not None:
                        for y in x:
                            projdi(list(y), s)
                    else:
                        out.append(self.seznam(x, bunka=True))
                elif t == 'table:table':
                    out.append(self.tabulka(x))
                elif t != 'text:soft-page-break':          # oddíl a podobně: text z něj se nesmí ztratit
                    if t.startswith('draw:'):
                        out.append(self.bloky([x], v_ramci=True))
                    else:
                        if t == 'text:section' and self.sloupce_stylu(self.S.st.get(('section', A(x, 'text:style-name')))):
                            self.pozn('Text ve více sloupcích se tady vysází v jednom sloupci (oddíl je v tabulce, rámečku nebo v jiných sloupcích)', '', x)
                        projdi(list(x), sez)
        cela, self.sirka = self.sirka, min(self.sirka, sirka)      # obrázek nesmí být širší než buňka
        self.v_krabici += 1
        projdi(list(c), None)
        self.v_krabici -= 1
        self.sirka = cela
        return marka, ''.join(o for o in out if o).strip(), nad

    def tabulka(self, tb):
        self.pocet['tabulek'] += 1
        self.vtab += 1
        cols, radky, hlav, pomery = [], [], 0, []

        def projdi(e, vhlav=False):
            nonlocal hlav
            for x in e:
                t = q(x)
                if t == 'table:table-column':
                    sv = self.S('table-column', A(x, 'table:style-name'))
                    w = mm(sv.get('column-width'))
                    pomer = re.match(r'(\d+)\*', sv.get('rel-column-width', ''))
                    pomery.extend([int(pomer[1]) if pomer and not w else 0] * min(int(A(x, 'table:number-columns-repeated', '1')), 60))
                    cols.extend([w or 20.0] * min(int(A(x, 'table:number-columns-repeated', '1')), 60))
                elif t == 'table:table-row':
                    for _ in range(min(int(A(x, 'table:number-rows-repeated', '1')), 50)):
                        radky.append(x)
                        hlav += vhlav
                elif t in ('table:table-header-rows', 'table:table-rows', 'table:table-columns',
                           'table:table-row-group', 'table:table-header-columns', 'table:table-column-group'):
                    projdi(x, vhlav or t == 'table:table-header-rows')
        projdi(tb)
        n = len(cols)
        if pomery and all(pomery):                         # šířky zadané jen poměrem vyplní tabulku
            cela = mm(self.S('table', A(tb, 'table:style-name')).get('width')) or self.sirka
            cols = [cela * x / sum(pomery) for x in pomery]
        tw = mm(self.S('table', A(tb, 'table:style-name')).get('width')) or sum(cols)
        maxw = self.sirka if self.vtab == 1 else min(self.sirka, sum(cols))
        k = min(1.0, maxw / sum(cols)) if sum(cols) else 1
        if abs(tw - self.sirka) < 3 and self.vtab == 1 and sum(cols):
            k = self.sirka / sum(cols)
        if self.S('table', A(tb, 'table:style-name')).get('rel-width') == '100%' and self.vtab == 1 and sum(cols):
            k = self.sirka / sum(cols)
        cols = [max(w * k, 3) for w in cols]
        # vodorovné umístění: vlevo, zleva s odsazením, vpravo, na střed
        tv = self.S('table', A(tb, 'table:style-name'))
        volno = self.sirka - sum(cols)
        umist, zleva = tv.get('align', ''), 0.0
        if volno < 1:
            umist = 'center'
        elif umist == 'left' or (umist in ('', 'margins') and tv.get('margin-left')):
            umist, zleva = 'left', min(max(mm(tv.get('margin-left')), 0), volno)
        elif umist != 'right':
            umist = 'center'

        # mřížka: která buňka zabírá které políčko
        mriz, bunky = [[None] * n for _ in radky], []
        for r, row in enumerate(radky):
            c = 0
            for x in row:
                if q(x) == 'table:covered-table-cell':
                    c += int(A(x, 'table:number-columns-repeated', '1'))
                    continue
                if q(x) != 'table:table-cell':
                    continue
                for _ in range(int(A(x, 'table:number-columns-repeated', '1'))):
                    if c >= n:
                        break
                    cs = min(int(A(x, 'table:number-columns-spanned', '1')), n - c)
                    rs = min(int(A(x, 'table:number-rows-spanned', '1')), len(radky) - r)
                    v = self.S('table-cell', A(x, 'table:style-name'))
                    b = {'e': x, 'r': r, 'c': c, 'cs': cs, 'rs': rs, 'v': v}
                    bunky.append(b)
                    for i in range(rs):
                        for j in range(cs):
                            mriz[r + i][c + j] = b
                    c += 1

        def hrana(a, sa, b, sb):                           # čára na hranici dvou buněk: platí silnější, jinak první
            if a is b:
                return None
            x = self.cara(a['v'].get('border-' + sa)) if a is not None else None
            y = self.cara(b['v'].get('border-' + sb)) if b is not None else None
            if x and y and x != y and not slita:           # různé čáry kreslí Writer obě, těsně vedle sebe
                return x + (y,)
            return y if x is None or y is not None and y[0] > x[0] + 0.01 else x
        slita = self.S('table', A(tb, 'table:style-name')).get('border-model') == 'collapsing'
        R = len(radky)
        svis = [[hrana(mriz[r][j - 1] if j else None, 'right', mriz[r][j] if j < n else None, 'left') for j in range(n + 1)] for r in range(R)]
        vod = [[hrana(mriz[i - 1][c] if i else None, 'bottom', mriz[i][c] if i < R else None, 'top') for c in range(n)] for i in range(R + 1)]
        barva = lambda b: b[1:].upper() if re.match(r'#[0-9a-fA-F]{6}$', b or '') else ''
        poz_tab = barva(self.S('table', A(tb, 'table:style-name')).get('background-color'))

        # písmo a velikost tabulky podle převažujícího stylu
        cs = Counter()
        for p in tb.iter(N('text:p')):
            cs[A(p, 'text:style-name')] += len(''.join(p.itertext()))
        tv = self.S('paragraph', cs.most_common(1)[0][0]) if cs else self.zaklad
        vel = (pt(tv.get('font-size')) or 11) * self.pomer
        lh = self.radkovani(tv, vel, 1.2)
        pism = '\\fontsize{%g}{%.4g}\\selectfont' % (vel, lh)
        ruzne = self.S.pismo(tv) != self.S.pismo(self.zaklad)
        if self.nast['pismo_tabulek'].lower() != 'dokument' or ruzne:
            pism = '\\tabpismo' + pism
        okoli, self.okoli = self.okoli, (pt(tv.get('font-size')) or 11, lh)

        obsahy, popis, jenad = [], [], [False] * R
        for i, b in enumerate(bunky, 1):
            v, w = b['v'], sum(cols[b['c']:b['c'] + b['cs']])
            okraj = [mm(v.get('padding-' + s), 0.97 if any(self.cara(v.get('border-' + t)) for t in ('top', 'right', 'bottom', 'left')) else 0) for s in ('top', 'right', 'bottom', 'left')]
            pul = [max(((2 * c[0] if len(c) > 3 else c[0]) for c in cc if c), default=0) * 0.3515 / 2 for cc in (
                [svis[r][b['c'] + b['cs']] for r in range(b['r'], b['r'] + b['rs'])], [svis[r][b['c']] for r in range(b['r'], b['r'] + b['rs'])])]
            okraj[1], okraj[3] = okraj[1] + pul[0], okraj[3] + pul[1]
            if w - okraj[1] - okraj[3] < 2:
                okraj[1] = okraj[3] = max((w - 2) / 2, 0)
            sirka = w - okraj[1] - okraj[3]
            poz = barva(v.get('background-color')) or barva(self.S('table-row', A(radky[b['r']], 'table:style-name')).get('background-color'))
            tmave, self.tmave = self.tmave, tmava(poz or poz_tab) if poz or poz_tab else self.tmave
            marka, obs, nd = self.bunka(b['e'], sirka, tb)
            self.tmave = tmave
            jenad[b['r']] = jenad[b['r']] or nd and b['cs'] == n
            obsahy.append('\\sazbabunka{%d}{%.2fmm}%% řádek %d, sloupec %d\n%s%s\\sazbabkonec\n' % (i, sirka, b['r'] + 1, b['c'] + 1, marka, obs))
            popis.append('{r=%d,c=%d,rs=%d,cs=%d,va="%s",okraj={%s}%s}' % (
                b['r'] + 1, b['c'] + 1, b['rs'], b['cs'], {'middle': 'm', 'bottom': 'b'}.get(v.get('vertical-align'), 't'),
                ','.join('%.2f' % x for x in okraj), ',pozadi="%s"' % poz if poz else ''))
        self.okoli = okoli

        prvni = [mriz[0][c] for c in range(n)] if radky else []
        if not hlav and R > 2 and prvni and not jenad[0]:
            st = [self.S.predci('paragraph', A(p, 'text:style-name')) for b in prvni if b for p in b['e'].iter(N('text:p'))]
            hlav = int(bool(st) and all('Table Heading' in s for s in st))
        if not radky or not n:
            self.vtab -= 1
            return ''
        # nadpis v tabulce drží u dalšího řádku a u dlouhé tabulky zůstanou poslední řádky pohromadě
        drz = [int(r < R - 1 and (jenad[r] or R - 4 < r)) for r in range(R)]
        rv = [self.S('table-row', A(x, 'table:style-name')) for x in radky]
        index = {id(b): i for i, b in enumerate(bunky, 1)}
        mrizka = lambda m, f: ','.join('{%s}' % ','.join(f(x) for x in r) for r in m)
        spec = 'sloupce={%s},lh=%.3f,cela=%s,hlav=%d,pozadi=%s,\nradky={%s},\nbunky={%s},\nmriz={%s},\nsvis={%s},\nvod={[0]=%s}' % (
            ','.join('%.3f' % w for w in cols), lh, 'true' if R <= 8 else 'false', min(hlav, R - 1), '"%s"' % poz_tab if poz_tab else 'nil',
            ','.join('{min=%.2f,drz=%d}' % (max(mm(x.get('min-row-height')), mm(x.get('row-height'))), d) for x, d in zip(rv, drz)),
            ',\n'.join(popis), mrizka(mriz, lambda b: str(index[id(b)]) if b else 'false'), mrizka(svis, self.lua_cara), mrizka(vod, self.lua_cara))
        rezim = 'v' if self.v_boxu or self.vtab > 1 else 'p' if self.v_plov else 'o'
        s = '\n{%s\\setlength\\parskip{0pt}\\setlength\\parindent{0pt}\\sazbatabulka{%s}%%\n%s' % (pism, spec, ''.join(obsahy))
        if rezim == 'o':
            s += '\\setlength\\LTleft{%s}\\setlength\\LTright{%s}' % {
                'left': ('%.2fmm' % zleva, '\\fill'), 'right': ('\\fill', '0pt')}.get(umist, ('\\fill', '\\fill'))
        s += '\\sazbatabkonec{%s}{%s}}\n' % (rezim, {
            'left': '\\raggedright\\noindent\\hspace*{%.2fmm}' % zleva, 'right': '\\raggedleft\\noindent '}.get(umist, '\\centering\\noindent '))
        if jenad[-1]:
            self.pozn('Nadpis na konci tabulky nemá žádný obsah', ''.join(radky[-1].itertext()), tb)
        self.vtab -= 1
        return s

    # ---------- celek
    def obsah_pruhu(self, e, g, druh):
        """Celé záhlaví nebo zápatí: všechny odstavce i tabulky, se vzhledem podle stylů."""
        ulo = self.sirka, self.v_boxu, self.v_krabici, self.hrube, self.pred, self.kod, self.vyska
        self.sirka, self.v_boxu, self.v_krabici, self.hrube, self.kod = g['sirka'] - g[druh + 'l'] - g[druh + 'r'], 1, 1, True, False
        self.vyska, pocet = g['H'] / 2, Counter(self.pocet)
        self.pred, out, mez = ('jine', '', 0), '', None
        prvky = list(e)
        carky = [self.ohraniceni(self.S('paragraph', A(x, 'text:style-name'))) if q(x) in ('text:p', 'text:h') else None for x in prvky]
        for i, x in enumerate(prvky):
            if q(x) in ('text:p', 'text:h'):
                v = dict(self.S('paragraph', A(x, 'text:style-name')))
                if i and carky[i] and carky[i] == carky[i - 1]:       # stejně ohraničené odstavce Writer spojí
                    v['border-top'] = 'none'
                if i + 1 < len(prvky) and carky[i] and carky[i] == carky[i + 1]:
                    v['border-bottom'] = 'none'
                nad, pod = mm(v.get('margin-top')), mm(v.get('margin-bottom'))
                m = nad if mez is None else mez + nad if self.scitat else max(mez, nad)
                out += ('\\vskip%.2fmm\\relax ' % m if m > 0.05 else '') + self.radek_pruhu(x, v) + '\n'
                mez = pod
            else:
                out += self.bloky([x], v_ramci=True)
                mez = 0
        self.sirka, self.v_boxu, self.v_krabici, self.hrube, self.pred, self.kod, self.vyska = ulo
        self.pocet = pocet
        posun = '\\moveright%.2fmm' % g[druh + 'l'] if g[druh + 'l'] else ''
        return '%s\\vbox{\\sazbapruh{%.2fmm}%s}' % (posun, g['sirka'] - g[druh + 'l'] - g[druh + 'r'], out)

    def radek_pruhu(self, p, v):
        """Odstavec záhlaví. Text za tabulátorem stojí přesně na zarážce ze stylu."""
        self.uprav_mezery(p)
        poz = v.get('background-color', '')
        tmave, self.tmave = self.tmave, tmava(poz)
        pred, t, za = self.rozdel_bloky(self.radek(p, v))
        self.tmave = tmave
        L, R = max(mm(v.get('margin-left')), 0), max(mm(v.get('margin-right')), 0)
        cary = [self.cara(v.get('border-' + s)) for s in ('top', 'right', 'bottom', 'left')]
        poz = poz[1:].upper() if re.match(r'#[0-9a-fA-F]{6}$', poz) else ''
        okraj = [mm(v.get('padding-' + s)) if any(cary) or poz else 0 for s in ('top', 'right', 'bottom', 'left')]
        w = self.sirka - L - R - okraj[1] - okraj[3] - sum(c[0] * 0.3515 for c in (cary[1], cary[3]) if c)
        f = (pt(v.get('font-size')) or 11) * self.pomer
        pre = '\\fontsize{%g}{%.4g}\\selectfont ' % (f, self.radkovani(v, f, 1.2))
        fam = self.S.pismo(v)
        if fam and fam != self.S.pismo(self.zaklad) and self.nast['pismo'].lower() == 'dokument':
            pre += self.pismo_prikaz(fam, self.je_mono(v)) + ' '
        if v.get('font-style') in ('italic', 'oblique'):
            pre += '\\itshape '
        if v.get('font-weight') in ('bold', '600', '700', '800', '900'):
            pre += '\\bfseries '
        ba = v.get('color', '')
        if re.match(r'#[0-9a-fA-F]{6}$', ba) and ba != '#000000':
            pre += '\\color[HTML]{%s}' % ba[1:].upper()
        elif tmava(poz) and not ba:
            pre += '\\color[HTML]{FFFFFF}'
        t = ''.join(self.blok_ramu(*b) for b in pred) + t.strip() + ''.join(self.blok_ramu(*b) for b in za)
        cs = [vyrovnej(x) for x in re.split(r'\\quad ?', t)]   # rozdělit na tabulátorech, uzavřít závorky
        if len(cs) == 1:
            zar = {'center': '\\centering ', 'end': '\\RaggedLeft ', 'right': '\\RaggedLeft '}.get(v.get('text-align'), '\\RaggedRight ')
            telo = zar + '\\strut ' + t + '\\strut\\par'
        else:
            za = [(x if self.tab_od_odsazeni else x - L, d) for x, d, _ in self.zarazky(A(p, 'text:style-name'))]
            if not za:                                     # styl bez zarážek: střed a pravý okraj
                za = [(w, 'right')] if len(cs) == 2 else [(w / 2, 'center'), (w, 'right')]
            telo = '\\noindent\\hbox to\\hsize{\\strut\\rlap{%s}' % cs[0]
            while len(cs) - 1 > len(za):                   # víc tabulátorů než zarážek
                cs[-2:] = [cs[-2] + '\\quad ' + cs[-1]]
            for x, (kde, druh) in zip(cs[1:], za):
                telo += '\\rlap{\\hskip%.2fmm\\hbox to0pt{%s%s%s}}' % (
                    min(max(kde, 0), w), '\\hss ' if druh in ('right', 'center') else '', x.strip(), '\\hss' if druh != 'right' else '')
            telo += '\\hss}\\par'
        telo = '\\vbox{\\hsize=%.2fmm\\linewidth\\hsize %s%s}' % (w, pre, telo)
        if any(cary) or poz:
            telo = self.krabice(telo, okraj, cary, poz)
        return '\\nointerlineskip\\hbox{%s%s}' % ('\\hskip%.2fmm' % L if L else '', telo)

    def preved(self):
        telo = self.content.find('.//' + N('office:text'))
        self.citac, self.sez_styl, self.sez_id, self.zacalo = {}, {}, {}, False
        zm = telo.find(N('text:tracked-changes'))
        if zm is not None:
            self.pozn('Dokument obsahuje sledované změny, sází se jako přijaté')
        m = self.S.master.get('Standard', next(iter(self.S.master.values()), None))
        for x in self.S.master.values():             # hlavní styl = ten se záhlavím
            if m is not None and self.pruh(m, 'header') is None and self.pruh(m, 'footer') is None \
                    and self.pruh(x, 'header') is not None:
                m = x
        g = self.zaklad_strany = self.miry(m)
        self.sirka = self.sirka_strany = g['sirka']
        self.vyska, self.okraj_vlevo, self.hlavni = g['vyska'], g['ml'], m
        self.sl_strany, self.sloupce_stran, self.sloupce = None, [], False
        self.strany, self.def_stran, self.mereni, self.def_pruhu = OrderedDict(), '', '', OrderedDict()
        self.oboustranny, self.dalsi_format, self.klice_delit = False, None, set()
        # čísla prvků pro opakovanou sazbu, když se něco nevejde na stranu
        self.cisla_prvku, self.prvky, self.rodice = {}, {}, {}
        for i, x in enumerate(self.content.iter(), 1):
            self.cisla_prvku[x], self.prvky[i] = i, x
            for y in x:
                self.rodice[y] = x
        for x in telo.iter(N('draw:frame')):               # sloupce umí oddíl, strana a rejstřík, rámeček ne
            st = self.S.st.get(('graphic', A(x, 'draw:style-name')))
            if x.find(N('draw:text-box')) is not None and self.sloupce_stylu(st):
                self.pozn('Rámeček s textem ve více sloupcích se vysází v jednom sloupci', '', x)
        zv = pt(self.zaklad.get('font-size'), 11)
        chce = zv if self.nast['velikost'].lower() == 'dokument' else float(self.nast['velikost'].replace(',', '.'))
        self.pomer = chce / zv

        ods = self.nast['odstavce'].lower()
        dol, nah = mm(self.zaklad.get('margin-bottom')), mm(self.zaklad.get('margin-top'))
        mez, ind = (dol + nah if self.scitat else max(dol, nah)), mm(self.zaklad.get('text-indent'))
        if ods == 'odsazeni':
            mez, ind = 0, 5
        elif ods == 'mezera':
            mez, ind = max(mez, 2), 0
        elif mez < 0.5 and ind < 0.5:
            ind = 5
        self.parskip, self.parindent = mez, max(ind, 0)
        self.nas_radku = 1.2 * float(self.nast['radkovani'].replace(',', '.'))
        self.rad_zakl = self.radkovani(self.zaklad, chce, self.nas_radku)
        self.bezne = {'Standard', 'Text body', 'Text_20_body', 'First Paragraph', 'Body Text'}
        self.pred, self.prazdne, self.posl_kod, self.mez_seznamu = None, 0, False, 0
        self.skrt, self.ramcu, self.box, self.barvy = False, 0, False, set()
        self.po_prazdnem = self.posl_ram = self.novy_ram = False
        self.v_rejstriku, self.v_seznamu = None, False
        self.mista_kodu = {}
        self.latexy, self.kody, self.radky_kodu, self.rozdel = {}, [], [], ''
        self.preambule = [self.surovy(p) for p in telo.iter() if self.je_latex('paragraph', p, PREAMBULE)]
        self.videne.update(p for p in telo.iter() if self.je_latex('paragraph', p, PREAMBULE))
        self.najdi_hesla(telo)
        self.najdi_cile(telo)
        self.pripravi_seznamy(telo)
        uvodni = ''                                        # dokument začíná stylem stránky prvního odstavce
        prvni = next((x for x in telo.iter() if q(x) in ('text:p', 'text:h', 'table:table')), None)
        prvni = prvni if prvni is not None else ET.Element(N('text:p'))
        if self.S.master:
            v = self.S('table' if q(prvni) == 'table:table' else 'paragraph', A(prvni, ('table' if q(prvni) == 'table:table' else 'text') + ':style-name'))
            if v.get('master-page-name') not in self.S.master:
                v = {'master-page-name': 'Standard' if 'Standard' in self.S.master else next(iter(self.S.master)), 'page-number': v.get('page-number', '')}
            uvodni = self.strana(v, False)
        elif not self.S.master:                            # dokument bez jediného stylu stránky
            self.S.master['Standard'] = ET.Element(N('style:master-page'), {N('style:name'): 'Standard'})
            uvodni = self.strana({'master-page-name': 'Standard'}, False)
        nadpisy = self.styly_nadpisu(mez)
        obsah = uvodni + self.bloky(list(telo)) + self.konec_obtekani() + self.konec_sloupcu()
        obsah = re.sub('\x17Z(\\d+)\x17([^\x17]*)\x17K\x17', lambda m: self.do_sloupcu(m[2], self.sloupce_stran[int(m[1])], '*'), obsah)
        # odstavec svázaný s následujícím zůstane i u seznamu
        obsah = re.sub(r'(\\nopagebreak\n(?:\\vspace\{[^{}]*\})?\\begin\{itemize\}\[)', r'\1beginpenalty=10000,', obsah)
        if self.urovne.get(0):                             # příliš dlouhá řada odstavců, které mají držet pohromadě
            obsah = obsah.replace('\\nopagebreak', '\\nopagebreak[3]')
        for s, e in self.nevidene(telo):
            self.pozn('Text se nepodařilo převést a v PDF chybí', s, e)
        kpse = najdi_kpse()
        if self.skrt and kpse and not program([kpse, 'ulem.sty'], stdout=subprocess.PIPE).stdout.strip():
            self.pozn('Přeškrtnutí se nezobrazí, chybí balíček: %s' % (MIKTEX + 'ulem' if miktex() else 'sudo apt install texlive-plain-generic'))
        meta = {}
        try:
            r = ET.fromstring(self.zip.read('meta.xml'))
            for k, j in (('pdftitle', 'dc:title'), ('pdfauthor', 'dc:creator'), ('pdfsubject', 'dc:subject')):
                e = r.find('.//' + N(j))
                if e is not None and e.text:
                    meta[k] = tex(e.text)
        except (KeyError, ET.ParseError):
            pass

        hl = self.S.pismo(self.zaklad) if self.nast['pismo'].lower() == 'dokument' else self.nast['pismo']
        tp = Counter(self.S.pismo(self.S('paragraph', A(p, 'text:style-name')))
                     for t in self.content.iter(N('table:table')) for p in t.iter(N('text:p')))
        tab = (tp.most_common(1)[0][0] if tp else hl) if self.nast['pismo_tabulek'].lower() == 'dokument' \
            else self.nast['pismo_tabulek']
        self.pisma = [hl, tab]
        jaz = {'cs': 'czech', 'sk': 'slovak', 'en': 'english', 'de': 'ngerman', 'pl': 'polish'}.get(
            self.jazyk, 'english')
        barva = self.nast['barva_odkazu']
        zahl = self.def_stran + ''.join(self.def_pruhu.values())
        k = self.strany.get(A(m, 'style:name')) if m is not None else None
        if k in self.def_pruhu and any(re.search(r'\\(?:fancy|pagestyle)', x) for x in self.preambule):
            # vlastní záhlaví z preambule má přednost před záhlavím hlavního stylu
            zahl += ''.join('\\fancy%s[L]{\\ifcsname sazbapr@%s%s\\endcsname\\sazba%s{%s%s}\\fi}\n' % (
                f, k, d, h, k, d) for f, d, h in (('head', 'h', 'hlav'), ('foot', 'f', 'pata')))
            obsah = obsah.replace('\\pagestyle{%s}' % k, '\\pagestyle{fancy}')
        ps = (pt(self.S('paragraph', 'Footnote').get('font-size')) if ('paragraph', 'Footnote') in self.S.st else None) or zv * 0.82
        ps *= self.pomer
        psr = self.radkovani(self.S('paragraph', 'Footnote') if ('paragraph', 'Footnote') in self.S.st else {}, ps, 1.2)
        stylove, (obsah, zahl) = self.styly_textu([obsah, zahl])
        # dlouhý popis stejných rámečků stačí jednou
        ramecky = OrderedDict()
        obsah = re.sub(r'\\begin\{tcolorbox\}\[([^\]]{80,})\]', lambda m: '\\begin{tcolorbox}[%s]' % ramecky.setdefault(
            m[1], 'ramecek' + str(len(ramecky) + 1)), obsah)
        stylove += ''.join('\\tcbset{%s/.style={%s}}\n' % (j, o) for o, j in ramecky.items())
        nahr = pisma_libreoffice().get('DejaVu Sans', {}).get(0)
        if nahr:
            shutil.copyfile(str(nahr), str(self.prac / 'DejaVuSans.ttf'))    # v systému se může jmenovat i DejaVuSans_0.ttf
        return self.dosad(SABLONA % {
            'styly': stylove, 'zaklad': ceske_jmeno(self.jmeno_zakladu),
            'hlavni': '' if self.jazyk in ('cs', 'sk', 'en', 'de', 'pl') else '\\sazbahyf{%s}\n' % DELENI.get(self.jazyk, 'nohyphenation'),
            'latex': self.matematika(jaz if self.jazyk not in CARKA else 'carka', hl),
            'verze': VERZE, 'strany': 'twoside' if self.oboustranny else 'oneside', 'jazyk': jaz, 'mereni': self.mereni,
            'obou': 'true' if self.oboustranny else 'false',
            'pismo': self.najdi(hl, '\\setmainfont'), 'tab': self.najdi(tab, '\\sazbatab'), 'vel': chce, 'rad': self.rad_zakl,
            'parskip': mez, 'parindent': ind,
            'nadpisy': nadpisy,
            'zahlavi': zahl,
            'box': ('\\usepackage{multicol}\n' if self.sloupce else '') + ('\\usepackage{tcolorbox}\\tcbuselibrary{breakable,skins}\n' + ''.join(
                '\\definecolor{wx%s}{HTML}{%s}\n' % (c, c) for c in sorted(self.barvy)) if self.box else ''),
            'pisma': self.definice_pisem(),
            'pozn': ps, 'poznr': psr,
            'meta': ','.join('%s={%s}' % kv for kv in meta.items()),
            'odkazy': 'hidelinks' if not re.match(r'[0-9A-Fa-f]{6}$', barva) else
                      'colorlinks=true,allcolors=odkaz',
            'barva': barva.upper() if re.match(r'[0-9A-Fa-f]{6}$', barva) else '000000',
            'telo': obsah})


# pravidla dělení slov podle jazyka ve Writeru, názvy z language.dat
CARKA = ('fr', 'es', 'it', 'pt', 'ru', 'uk', 'hu', 'la', 'nl', 'sv', 'da', 'fi', 'hr', 'sl', 'ro')     # desetinná čárka i se základem english
DELENI = {'cs': 'czech', 'sk': 'slovak', 'en': 'english', 'de': 'ngerman', 'pl': 'polish', 'fr': 'french', 'es': 'spanish', 'it': 'italian',
          'pt': 'portuguese', 'ru': 'russian', 'uk': 'ukrainian', 'hu': 'hungarian', 'la': 'latin', 'nl': 'dutch', 'sv': 'swedish', 'da': 'danish',
          'fi': 'finnish', 'hr': 'croatian', 'sl': 'slovenian', 'ro': 'romanian', 'zxx': 'nohyphenation'}
PREAMBULE = ('latex preambule', 'latex preamble')           # styl s balíky a vlastními příkazy
CELY_ODST = ('text-underline-style', 'text-line-through-style', 'font-variant', 'text-position', 'zvyrazneni', 'letter-spacing')
MALA = re.compile('([a-zß-öø-ÿāăąćĉċčďđēĕėęěĝğġģĥħĩīĭįıĵķĺļľŀłńņňŋōŏőœŕŗřśŝşšţťŧũūŭůűųŵŷźżž]+)')
KLICE = ('velikost', 'pismo', 'tucne', 'kurziva', 'barva', 'deleni', 'jazyk', 'zarovnani', 'predsazeni', 'prvni', 'zleva', 'zprava', 'kokraji', 'mezi')
CESKY = {'Text body': 'Tělo textu', 'Standard': 'Výchozí styl odstavce', 'Preformatted Text': 'Předformátovaný text',
         'Table Contents': 'Obsah tabulky', 'Table Heading': 'Nadpis tabulky', 'Caption': 'Popisek', 'Title': 'Název', 'Subtitle': 'Podtitul',
         'Table': 'Tabulka', 'Figure': 'Obrázek', 'Illustration': 'Ilustrace', 'Heading': 'Nadpis', 'Footnote': 'Poznámka pod čarou',
         'Frame contents': 'Obsah rámce', 'Frame Contents': 'Obsah rámce', 'Quotations': 'Citace', 'Index Heading': 'Nadpis rejstříku',
         'Contents Heading': 'Nadpis obsahu', 'Header': 'Záhlaví', 'Footer': 'Zápatí', 'Signature': 'Podpis', 'Salutation': 'Oslovení',
         'First line indent': 'Odsazení prvního řádku', 'Hanging indent': 'Předsazení', 'List': 'Seznam', 'Marginalia': 'Poznámka na okraji',
         'Index': 'Rejstřík', 'Bibliography Heading': 'Nadpis literatury', 'Horizontal Line': 'Vodorovná čára'}


ANGLICKY = {'Text body': 'Body Text', 'Standard': 'Default Paragraph Style', 'First line indent': 'First Line Indent', 'Hanging indent': 'Hanging Indent',
            'Frame contents': 'Frame Contents'}


def ceske_jmeno(jm):
    """Jméno stylu, jak ho ukazuje Writer; v anglickém prostředí anglické."""
    jm = re.sub(r'_([0-9a-f]{2})_', lambda m: chr(int(m[1], 16)), jm)
    if Jazyk.kod != 'cs':
        return re.sub(r'\s+', ' ', ANGLICKY.get(jm, jm))
    m = re.match(r'(Index|Contents|Bibliography|Heading) (\d+)$', jm)
    if m:
        return {'Index': 'Rejstřík', 'Contents': 'Obsah', 'Bibliography': 'Literatura', 'Heading': 'Nadpis'}[m[1]] + ' ' + m[2]
    return re.sub(r'\s+', ' ', CESKY.get(jm, jm))


def jmeno_prostredi(jm, obsazena):
    """Předformátovaný text -> PredformatovanyText; bez diakritiky, číslic a střetu s jinými příkazy."""
    s = ''.join(c for c in unicodedata.normalize('NFD', ceske_jmeno(jm)) if not unicodedata.combining(c))
    s = re.sub(r'\d', lambda m: ' ' + ('Nula Jedna Dva Tri Ctyri Pet Sest Sedm Osm Devet' if Jazyk.kod == 'cs' else
                                         'Zero One Two Three Four Five Six Seven Eight Nine').split()[int(m[0])] + ' ', s)
    s = ''.join(x[0].upper() + x[1:] for x in re.findall(r'[A-Za-z]+', s))
    if len(s) < 5 or s in ('Alpha', 'Gamma', 'Delta', 'Theta', 'Lambda', 'Sigma', 'Omega', 'Upsilon', 'Roman', 'LaTeX', 'LARGE', 'Large', 'LuaTeX') \
            or re.match(r'(?:Big|Up|Down|Left|Right|Long|Bbb|Ragged|Center|Add|Declare|Use|New|Set|Fancy|Ref|Url|Text)[a-z]*$', s):
        s = _t('Styl') + s
    z, n = s, 0
    while s in obsazena:
        n += 1
        s = z + _t('Styl') + 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'[n % 26] * (n > 1)
    return s


ZNAKY_KODU = {ord(a): b for a, b in zip('＼｛｝＄＿＾％＃＆', '\\{}$_^%#&')}      # čínské a japonské podoby příkazových znaků
ZNAKY_KODU.update({ord(a): b for a, b in (
    ('\ufb00', 'ff'), ('\ufb01', 'fi'), ('\ufb02', 'fl'), ('\ufb03', 'ffi'), ('\ufb04', 'ffl'),      # slitky z PDF: \\inﬁnity
    ('\u02cb', '`'), ('\u2010', '-'), ('\r', '\n'), ('\x0b', '\n'), ('\x0c', '\n'), ('\x85', '\n'), ('\u2028', '\n'), ('\u2029', '\n'),
    ('\ufffc', ''))})


def vycisti_kod(s):
    """Znaky, které se do kódu dostanou kopírováním z webu, PDF nebo chatu. Nejsou vidět, ale příkaz s nimi TeX nepozná."""
    s = unicodedata.normalize('NFC', s.replace('\r\n', '\n')).translate(ZNAKY_KODU)
    # spojovače písmen patří do některých písem (perština, hindština), v příkazech být nesmí
    s = re.sub('(?<![^\x00-\x7f])[\u200c\u200d]|[\u200c\u200d](?![^\x00-\x7f])', '', s)
    s = re.sub('[\x00-\x08\x0e-\x1f\x7f-\x9f\u061c\u180e\u200b\u200e\u200f\u202a-\u202e\u2060-\u2064\u2066-\u206f\ufe0e\ufe0f\ufeff]', '', s)
    return re.sub('[\u1680\u2000-\u200a\u205f\u3000]', ' ', s)


def mezery_kodu(t):
    """V kódu stačí mezi slovy obyčejná mezera; chráněné zůstanou jen vícenásobné a na začátku řádku."""
    def f(m):
        s = m[0]
        if s[1] != ' ':                                    # příkaz a mezera za ním
            return s
        n = len(s) // 2
        return '\\sazbamezery{%d}' % n if n > 2 else s if n > 1 or not m.start() or t[m.start() - 1] == '\x04' else ' '
    return re.sub(r'\\[a-zA-Z@]+\*?(?: |\\ )*|\\[^a-zA-Z@ ]|(?:\\ )+', f, t)


def prostrkani(v):
    """Proložení (kladné) nebo zúžení mezer mezi písmeny v bodech TeXu."""
    x = v.get('letter-spacing', 'normal')
    return 0 if x == 'normal' else max(min(mm(x) / 25.4 * 72.27, 50), -5)


def zvyr(v):
    """Barva zvýraznění textu jako RRGGBB. Bílá se nepočítá, přináší ji text vložený z webu."""
    b = v.get('zvyrazneni', '')
    return b[1:].upper() if re.match(r'#[0-9a-fA-F]{6}$', b) and b.lower() != '#ffffff' else ''


def deklarace(k):
    """Vlastnosti odstavce jako příkazy LaTeXu; stejné vydá v souboru .tex příkaz \\sazbapouzij."""
    r = ''
    if 'velikost' in k:
        r += '\\fontsize{%s}{%s}\\selectfont ' % tuple(k['velikost'].split('/'))
    r += k['pismo'] + ' ' if 'pismo' in k else ''
    r += '\\bfseries ' if 'tucne' in k else ''
    r += '\\itshape ' if 'kurziva' in k else ''
    r += '\\color[HTML]{%s}' % k['barva'] if 'barva' in k else ''
    r += '\\hyphenpenalty=10000\\exhyphenpenalty=10000 ' if 'deleni' in k else ''
    r += '\\sazbahyf{%s}' % k['jazyk'] if 'jazyk' in k else ''
    r += {'stred': '\\centering ', 'vpravo': '\\RaggedLeft ', 'vlevo': '\\RaggedRight '}.get(k.get('zarovnani'), '')
    r += '\\rightskip=0pt plus 1fil ' if 'deleni' in k and k.get('zarovnani') == 'vlevo' else ''
    return r


OBRAZEK_CISLO = re.compile(r'(?:Obrázek|Obrazek|Obrázok|Obr\.?|Graf|Schéma|Diagram|Fotografie|Foto|Ilustrace|Mapa|Figure|Fig\.?|Image|Picture|Chart|'
                           r'Abbildung|Abb\.?|Rysunek|Rys\.?)\s*(?:\d+|[IVX]+|[A-Z])(?:[.\-–]\d+)*[a-z]?\s*(?:[:.–—-]|$)', re.I)
ZLOM_STRANY = re.compile(r'\\clearpage(?:\\sazbastran[ak]a?\{\w+\}|\\setcounter\{page\}\{\d+\}|\\(?:this)?pagestyle\{\w*\}|\\sazbapotom\{\\\w+\{\w+\}\}|\n)*')
FORMATY = ('.gif', '.bmp', '.tif', '.tiff', '.webp')
CISLA_STRAN = {'a': 'alph', 'A': 'Alph', 'i': 'roman', 'I': 'Roman', '1': 'arabic'}
ROVNICE = '(?:equation|align|alignat|flalign|gather|multline|eqnarray|displaymath|math)\\*?'


def zkrat(s, n=300):
    return s if len(s) <= n else s[:n] + ' …'


def zkontroluj_kod(kod):
    """Najde nejčastější překlepy dřív než TeX a popíše je česky."""
    m = re.search(r'\\(?:begin|end)\s*\{document\}|\\(?:stop|endinput|bye|documentclass)(?![a-zA-Z])', re.sub(r'(?<!\\)((?:\\\\)*)%.*', r'\1', kod))
    if m:
        return _t('příkaz %s sem nepatří, ukončil by nebo rozbil celý dokument') % m[0]
    if re.search(r'verbatim|lstlisting|\\verb\b', kod):
        return ''
    s = re.sub(r'(?<!\\)((?:\\\\)*)%.*', r'\1', kod)
    cisty = re.sub(r'\\[^\[\]()a-zA-Z]', '', s)
    h = 0
    for c in cisty:
        h += (c == '{') - (c == '}')
        if h < 0:
            return _t('je tu navíc závorka }')
    if h:
        return _t('chybí uzavírací závorka }')
    if cisty.count('$') % 2:
        return _t('znak $ nemá svůj protějšek')
    for a, b in ((r'\\\[', r'\\\]'), (r'\\\(', r'\\\)'), (r'\\left(?![a-zA-Z])', r'\\right(?![a-zA-Z])')):
        x, y = len(re.findall(a, cisty)), len(re.findall(b, cisty))
        if x != y:
            jm = lambda r: r.split('(?!')[0].replace('\\\\', '\\').replace('\\[', '[').replace('\\]', ']').replace('\\(', '(').replace('\\)', ')')
            return _t('nesouhlasí počet %s a %s') % (jm(a), jm(b))
    for m in re.finditer(r'\\(?:begin|end)\{(%s)\}' % ROVNICE, cisty):
        if cisty.count('\\begin{%s}' % m[1]) != cisty.count('\\end{%s}' % m[1]):
            return _t('nesouhlasí počet \\begin{%s} a \\end{%s}') % (m[1], m[1])
    return ''


def vyrovnane(s):
    return s.count('{') - s.count('\\{') == s.count('}') - s.count('\\}')


def pozna_obrazek(d, pr):
    """Skutečný formát podle obsahu; přípona v dokumentu někdy neodpovídá."""
    if d[:2] == b'\x1f\x8b':                               # SVGZ
        try:
            d = gzip.decompress(d)
        except (OSError, EOFError, zlib.error):
            pass
    for zac, p in ((b'\x89PNG\r\n\x1a\n', '.png'), (b'\xff\xd8\xff', '.jpg'), (b'%PDF-', '.pdf'), (b'GIF8', '.gif'), (b'BM', '.bmp'),
                   (b'II*\0', '.tiff'), (b'MM\0*', '.tiff')):
        if d.startswith(zac):
            return d, p
    if d[:4] == b'RIFF' and d[8:12] == b'WEBP':
        return d, '.webp'
    if re.search(rb'<(?:\w+:)?svg[\s>]', d[:4000]):
        return d, '.svg'
    return d, '.jpg' if pr == '.jpeg' else '.svg' if pr == '.svgz' else pr


def obrazek_cely(d, pr):
    """Useknutý nebo jinak poškozený soubor by ukončil celou sazbu, proto se pozná předem."""
    if pr == '.png':
        i, videl = 8, set()
        while i + 12 <= len(d):
            n, t = int.from_bytes(d[i:i + 4], 'big'), d[i + 4:i + 8]
            if i + 12 + n > len(d) or t in (b'IHDR', b'PLTE', b'IDAT') and zlib.crc32(d[i + 4:i + 8 + n]) != int.from_bytes(d[i + 8 + n:i + 12 + n], 'big'):
                return False
            videl.add(t)
            if t == b'IEND':
                break
            i += 12 + n
        return d[:8] == b'\x89PNG\r\n\x1a\n' and {b'IHDR', b'IDAT', b'IEND'} <= videl
    if pr == '.jpg':
        return d[:3] == b'\xff\xd8\xff' and rozmer_obrazku(d, pr) is not None
    if pr == '.pdf':
        return d[:5] == b'%PDF-' and b'%%EOF' in d[-2048:]
    return bool(d)


def rozbal_orez(d):
    """Skupina <g> uvnitř <clipPath> podle normy být nesmí a rsvg-convert pak skryje celou kresbu. Její tvary se vyjmou
    a převezmou její posun a vlastnosti. Soubor bez takového ořezu se vrátí beze změny."""
    if b'clipPath' not in d:
        return d
    try:
        dok = minidom.parseString(d)
    except (ExpatError, ValueError, LookupError):
        return d
    prvky = lambda e: [x for x in e.childNodes if x.nodeType == x.ELEMENT_NODE]
    vlastnosti = lambda e: OrderedDict((a.strip(), b.strip()) for a, _, b in (x.partition(':') for x in e.getAttribute('style').split(';')) if a.strip())
    zmena = False
    orezy = [e for e in dok.getElementsByTagName('*') if e.tagName.split(':')[-1] == 'clipPath']
    for o in orezy:
        while True:
            g = next((x for x in prvky(o) if x.tagName.split(':')[-1] == 'g'), None)
            if g is None:
                break
            zmena, sg = True, vlastnosti(g)
            for x in [] if 'none' in (sg.get('display'), g.getAttribute('display')) else prvky(g):
                posun = (g.getAttribute('transform') + ' ' + x.getAttribute('transform')).strip()
                sx = vlastnosti(x)
                for a in ('clip-rule', 'visibility', 'font-family', 'font-size', 'font-weight', 'font-style', 'text-anchor'):
                    h = sg.get(a) or g.getAttribute(a)
                    if h and a not in sx and not x.hasAttribute(a):
                        x.setAttribute(a, h)
                if g.getAttribute('clip-path') and not x.getAttribute('clip-path') and not x.getAttribute('transform'):
                    x.setAttribute('clip-path', g.getAttribute('clip-path'))
                if posun:
                    x.setAttribute('transform', posun)
                o.insertBefore(x, g)
            o.removeChild(g)
    return dok.toxml('utf-8') if zmena else d


def prazdne_pdf(d):
    """Nekreslí PDF z převodu SVG vůbec nic? Hledá v proudech příkaz, který něco vykreslí."""
    for m in re.finditer(rb'stream\r?\n', d):
        if d[max(m.start() - 3, 0):m.start()] == b'end':
            continue
        k = d.find(b'endstream', m.end())
        p = d[m.end():k if k > 0 else len(d)]
        try:
            p = zlib.decompressobj().decompress(p)
        except zlib.error:                                 # nekomprimovaný proud
            pass
        if re.search(rb'(?:^|[\s)\]>])(?:S|s|f\*?|F|B\*?|b\*?|Do|Tj|TJ|sh|EI)(?=\s|$)', p):
            return False
    return True


def okraj_svg(d):
    """Kresba z Writeru má v SVG uříznutou polovinu krajních čar a vodorovná čára nulovou výšku; zvětší výřez na skutečný obsah."""
    try:
        k = ET.fromstring(d)
        x, y, w, h = (float(c) for c in k.get('viewBox').split())
        mer = float(re.match(r'[\d.]+', k.get('width'))[0]) / w if w else float(re.match(r'[\d.]+', k.get('height'))[0]) / h
    except (ET.ParseError, AttributeError, TypeError, ValueError, ZeroDivisionError):
        return d if b'viewBox' in d else None
    b = [x, y, x + w, y + h]

    def jdi(e, tl):
        if e.get('transform') or e.tag.endswith(('defs', 'clipPath', 'pattern')):
            return
        tl = float(re.match(r'[\d.]+|', e.get('stroke-width', ''))[0] or tl)
        c = [float(n) for n in re.findall(r'-?\d+(?:\.\d+)?', e.get('d', '') or e.get('points', ''))]
        if c and not re.search(r'[a-zHVA]', re.sub('z', '', e.get('d', ''))):      # jen úseky s dvojicemi souřadnic
            p = tl / 2 if e.get('stroke', 'none') != 'none' else 0
            b[:] = min(b[0], min(c[::2]) - p), min(b[1], min(c[1::2]) - p), max(b[2], max(c[::2]) + p), max(b[3], max(c[1::2]) + p)
        for y in e:
            jdi(y, tl)
    jdi(k, 0)
    w, h = b[2] - b[0], b[3] - b[1]
    if w <= 0 or h <= 0:
        return None
    zac = re.sub(rb'viewBox="[^"]*"', ('viewBox="%g %g %g %g"' % (b[0], b[1], w, h)).encode(), d, count=1)
    zac = re.sub(rb'(<svg[^>]*?\bwidth=")[^"]*"', lambda m: m[1] + b'%.3fmm"' % (w * mer), zac, count=1)
    return re.sub(rb'(<svg[^>]*?\bheight=")[^"]*"', lambda m: m[1] + b'%.3fmm"' % (h * mer), zac, count=1)


def rozmer_obrazku(d, pr):
    """Původní velikost obrázku v mm tak, jak ji počítá Writer: podle rozlišení v souboru, jinak 96 bodů na palec."""
    cis = lambda a, n, poradi='big': int.from_bytes(d[a:a + n], poradi)
    try:
        if pr == '.png':
            w, h, x, y, i = cis(16, 4), cis(20, 4), 0, 0, 8
            while i < len(d) and d[i + 4:i + 8] != b'IDAT':
                if d[i + 4:i + 8] == b'pHYs' and d[i + 16] == 1:
                    x, y = cis(i + 8, 4), cis(i + 12, 4)
                i += 12 + cis(i, 4)
            return (w * 1000 / x, h * 1000 / y) if x and y else (w * 25.4 / 96, h * 25.4 / 96)
        if pr in ('.jpg', '.jpeg'):
            x = y = 96
            i = 2
            while i < len(d):
                if d[i] != 0xff:
                    return None
                z = d[i + 1]
                if z == 0xff:
                    i += 1
                    continue
                if z == 0xe0 and d[i + 4:i + 9] == b'JFIF\0' and d[i + 11] in (1, 2) and cis(i + 12, 2) and cis(i + 14, 2):
                    k = 2.54 if d[i + 11] == 2 else 1
                    x, y = cis(i + 12, 2) * k, cis(i + 14, 2) * k
                if 0xc0 <= z <= 0xcf and z not in (0xc4, 0xc8, 0xcc):
                    return cis(i + 7, 2) * 25.4 / x, cis(i + 5, 2) * 25.4 / y
                i += 2 + cis(i + 2, 2)
        if pr == '.gif':
            return cis(6, 2, 'little') * 25.4 / 96, cis(8, 2, 'little') * 25.4 / 96
        if pr == '.svg':
            k = ET.fromstring(d)
            jed = {'mm': 1, 'cm': 10, 'in': 25.4, 'pt': 25.4 / 72, 'pc': 25.4 / 6, 'px': 25.4 / 96, '': 25.4 / 96}
            r = [re.match(r'\s*([\d.]+)\s*([a-z]*)\s*$', k.get(x, '')) for x in ('width', 'height')]
            if all(r) and all(x[2] in jed for x in r):
                return tuple(float(x[1]) * jed[x[2]] for x in r)
            v = [float(x) for x in re.split(r'[,\s]+', k.get('viewBox', '').strip())]
            return v[2] * 25.4 / 96, v[3] * 25.4 / 96
        if pr == '.pdf':
            m = re.search(rb'/(?:CropBox|MediaBox)\s*\[\s*([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)', d)
            v = [float(x) for x in m.groups()]
            return (v[2] - v[0]) * 25.4 / 72, (v[3] - v[1]) * 25.4 / 72
    except (IndexError, ValueError, TypeError, AttributeError, ET.ParseError):
        pass
    return None


def cisty_text(p):
    """Text odstavce bez obsahu rámečků, poznámek a komentářů."""
    s = [p.text or '']
    for x in p:
        if q(x) == 'text:s':
            s.append(' ')
        elif q(x) not in ('draw:frame', 'text:note', 'office:annotation'):
            s.append(cisty_text(x))
        s.append(x.tail or '')
    return re.sub(r'\s+', ' ', ''.join(s))


def pred_tab(p):
    """Text odstavce před prvním tabulátorem."""
    s = []

    def jdi(e):
        s.append(e.text or '')
        for x in e:
            if q(x) == 'text:tab' or jdi(x):
                return True
            s.append(x.tail or '')
        return False
    jdi(p)
    return ''.join(s)


def vyrovnej(s):
    """Doplní chybějící závorky v úseku mezi tabulátory."""
    h, pred = 0, 0
    for m in re.finditer(r'\\.|[{}]', s):
        if m[0] == '{':
            h += 1
        elif m[0] == '}':
            h -= 1
            if h < 0:
                pred, h = pred + 1, 0
    # přebytečné konce odstranit, chybějící doplnit
    if pred:
        r, h = '', 0
        for m in re.finditer(r'\\.|[{}]|[^\\{}]+', s, re.S):
            if m[0] == '{':
                h += 1
            elif m[0] == '}':
                if h == 0:
                    continue
                h -= 1
            r += m[0]
        s = r
    return s + '}' * h


def cislice(n, f):
    if f in 'aA':
        s = ''
        while n > 0:
            n, z = divmod(n - 1, 26)
            s = chr(65 + z) + s
        return s if f == 'A' else s.lower()
    if f in 'iI':
        r = ''
        for h, z in ((1000, 'M'), (900, 'CM'), (500, 'D'), (400, 'CD'), (100, 'C'), (90, 'XC'), (50, 'L'),
                     (40, 'XL'), (10, 'X'), (9, 'IX'), (5, 'V'), (4, 'IV'), (1, 'I')):
            while n >= h:
                r, n = r + z, n - h
        return r if f == 'I' else r.lower()
    return str(n)


SABLONA = r"""%% Vytvořil WriSet %(verze)s z dokumentu Writeru.
%%
%% Ruční úpravy: vzhled se mění v oddílu STYLY ODSTAVCŮ, text za \begin{document}.
%% Přeložení: v této složce spusťte dvakrát až třikrát   lualatex dokument.tex
%% Další převod z Writeru vytvoří tento soubor znovu. Upravený přitom zůstane zachovaný pod jménem dokument-upraveny.tex.
%% Vedle musí ležet wriset-prikazy.tex, wriset.lua a složka obr, ty není potřeba měnit.
%%
\documentclass[11pt,%(strany)s]{article}
\usepackage{fontspec}
\usepackage[%(jazyk)s]{babel}
\usepackage{graphicx,array,longtable,multirow,hhline,fancyhdr,titlesec,enumitem,ragged2e}
\usepackage[table]{xcolor}
\IfFileExists{ulem.sty}{\usepackage[normalem]{ulem}}{}
\providecommand\uline[1]{\underline{#1}}\providecommand\uuline[1]{\uline{#1}}\providecommand\uwave[1]{\uline{#1}}\providecommand\dotuline[1]{\uline{#1}}\providecommand\dashuline[1]{\uline{#1}}\providecommand\sout[1]{#1}
\usepackage[protrusion=true,expansion=true]{microtype}
\usepackage{xurl,etoolbox}
\definecolor{odkaz}{HTML}{%(barva)s}
\usepackage[unicode,hypertexnames=false,hyperfootnotes=false,%(odkazy)s,%(meta)s]{hyperref}
\urlstyle{same}
\usepackage{refcount}
%(box)s\input{wriset-prikazy.tex}
\directlua{sazba.oboustranny=%(obou)s}

%% ==================== PÍSMA ====================
%% první je písmo textu, druhé písmo tabulek, další mají jména \pismoA, \pismoB…
%(pismo)s%(tab)s%(pisma)s
%% ==================== ZÁKLADNÍ TEXT ====================
%% podle stylu %(zaklad)s: velikost písma a vzdálenost řádků v bodech, mezera mezi odstavci, odsazení prvního řádku
\renewcommand\normalsize{\fontsize{%(vel)g}{%(rad).2f}\selectfont
  \abovedisplayskip 8pt plus 2pt minus 4pt \belowdisplayskip \abovedisplayskip}
\normalsize
\renewcommand\footnotesize{\fontsize{%(pozn)g}{%(poznr)g}\selectfont}%% poznámky pod čarou
\setlength\parskip{%(parskip).2fmm plus 0.6mm minus 0.2mm}
\setlength\parindent{%(parindent).2fmm}
\setlength\emergencystretch{1.2em}
\tolerance=600 \clubpenalty=10000 \widowpenalty=10000 \displaywidowpenalty=10000
\raggedbottom

%% ==================== STYLY NADPISŮ ====================
%% section = 1. úroveň, subsection = 2. úroveň…; \titlespacing: odsazení, mezera nad, mezera pod
%(nadpisy)s\setcounter{secnumdepth}{5}

%% ==================== STYLY ODSTAVCŮ ====================
%% Každý styl z Writeru je jedno prostředí: \begin{Styl} text \end{Styl}. Prázdný řádek uvnitř = další odstavec.
%% Odchylka jednoho odstavce od stylu se píše do závorky: \begin{Styl}[zarovnani=stred, barva=C00000]
%%   jazyk=english (pravidla dělení slov)
%%   velikost=písmo/řádky v bodech   pismo=\pismoA        tucne, kurziva=ano/ne       barva=RRGGBB
%%   zarovnani=stred/vlevo/vpravo    deleni=ne (slov)     prvni=odsazení 1. řádku     predsazeni=předsazení 1. řádku
%%   zleva, zprava=odsazení od okrajů                     mezi=o kolik upravit mezeru mezi odstavci téhož stylu
%%   kokraji=místo pro číslo strany u pravého okraje      hodnota - znamená podle okolního textu
%% Odstavce bez prostředí mají vzhled základního textu.
%(styly)s
%% ==================== STYLY STRÁNEK, ZÁHLAVÍ A ZÁPATÍ ====================
%% W, H = papír, lic, rub = levý okraj, top, bot = horní a dolní okraj, hh, fh = výška záhlaví a zápatí, hs, fs = jejich mezera k textu
%(zahlavi)s
%(latex)s
%% ==================== TEXT ====================
%% \sazbanadpis[cíle odkazů]{úroveň}{číslo}{název}
%% \sazbatabulka{…} popisuje tabulku: sloupce = šířky v mm; bunky: r, c = řádek a sloupec, rs, cs = kolik jich buňka zabírá,
%%   va = t nahoře, m na střed, b dole, okraj = nahoře, vpravo, dole, vlevo v mm; svis, vod = svislé a vodorovné čáry
%%   {tloušťka v bodech, barva, druh}. Obsah buněk je za popisem: \sazbabunka{pořadí}{šířka textu} … \sazbabkonec
\begin{document}
%% čeština v některých verzích babelu mění význam spojovníku a rozbije \cline
\catcode`\-=12 \catcode`\"=12
\makeatletter\@input{\jobname.lof}\immediate\openout\sazbazah=\jobname.lof \makeatother
\hypersetup{pageanchor=false}
%(hlavni)s%(mereni)s%(telo)s
\par\ifnum\sazbastr=0 \ifdim\pagetotal=0pt \null\fi\fi
\sazbakonec
\end{document}
"""


# ------------------------------------------------------------------ sazba

BALIK_JAZYKA = {'ngerman': 'german', 'polish': 'polish', 'french': 'french', 'spanish': 'spanish', 'italian': 'italian', 'portuguese': 'portuguese',
                'russian': 'cyrillic', 'ukrainian': 'cyrillic', 'latin': 'other', 'slovak': 'czechslovak', 'czech': 'czechslovak'}
BALIKY = {'czech.ldf': 'texlive-lang-czechslovak', 'slovak.ldf': 'texlive-lang-czechslovak',
          'unicode-math.sty': 'texlive-latex-recommended texlive-latex-extra'}
BALIKY.update((x + '.sty', p) for p, s in (
    ('texlive-science', 'siunitx mhchem chemformula physics algorithm2e algorithmicx algpseudocode steinmetz'),
    ('texlive-pictures', 'tikz pgfplots circuitikz chemfig tikz-cd'),
    ('texlive-latex-extra', 'cancel cases empheq esdiff esvect units nicefrac bigfoot minted listingsutf8 pdfpages'),
    ('texlive-latex-recommended', 'mathtools listings booktabs')) for x in s.split())


MIKTEX = 'miktex packages install '


def miktex():
    """Je LuaLaTeX z MiKTeXu? Rady k instalaci balíčků jsou pak jiné než pro TeX Live."""
    if miktex.je is None:
        lua = shutil.which('lualatex')
        miktex.je = bool(lua) and b'MiKTeX' in program([lua, '--version'], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                                          stdin=subprocess.DEVNULL).stdout
    return miktex.je


miktex.je = None


def jmeno_miktex(soubor):
    jm, pr = soubor.rsplit('.', 1) if '.' in soubor else (soubor, '')
    if pr == 'ldf':
        return 'babel-%s hyphen-%s' % (jm, jm)
    return {'tikz': 'pgf', 'algpseudocode': 'algorithmicx', 'longtable': 'tools', 'array': 'tools', 'hhline': 'tools',
            'graphicx': 'graphics', 'lmroman10-regular': 'lm'}.get(jm, jm)


def najdi_kpse():
    return shutil.which('kpsewhich') or shutil.which('miktex-kpsewhich')


def chybi_soubor(soubor, kody):
    jm = soubor.rsplit('.', 1)[0]
    muj = any(re.search(r'\\(?:usepackage|RequirePackage)\s*(?:\[[^\]]*\])?\s*\{[^}]*(?<![\w-])%s(?![\w-])' % re.escape(jm), k)
              for _, _, k in kody)
    s = _t('Balík %s z odstavce LaTeX preambule není nainstalovaný. Zkontrolujte, jestli je název správně.\n\n') % jm if muj \
        else _t('V LaTeXu chybí soubor %s.\n\n') % soubor
    if miktex():
        if WINDOWS:
            return s + _t('Nainstalujte ho v programu MiKTeX Console (Packages) nebo v příkazovém řádku:\n%s') % (MIKTEX + jmeno_miktex(soubor))
        return s + (_t('Nainstalujte ho v programu MiKTeX Console (Packages) nebo v terminálu:\n%s\n'
                    '(pokud je MiKTeX nainstalovaný pro všechny uživatele, sudo miktex --admin packages install …)') % (MIKTEX + jmeno_miktex(soubor)))
    kpse = najdi_kpse()
    kde = program([kpse, 'article.cls'], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL).stdout.decode() if kpse else ''
    if WINDOWS or kde.strip() and not kde.startswith('/usr/share/'):  # TeX Live z tug.org má vlastní správce balíků
        if WINDOWS:
            return s + _t('Nainstalujte ho v příkazovém řádku:\n%s') % ('tlmgr install ' + jmeno_miktex(soubor))
        return s + _t('Nainstalujte ho v terminálu:\ntlmgr install %s\n(pokud nemáte práva k zápisu, použijte sudo a celou cestu k tlmgr)') % jm
    if soubor in BALIKY:
        return s + _t('Nainstalujte ho v terminálu:\nsudo apt install ') + BALIKY[soubor]
    if not muj:
        return s + _t('Nainstalujte v terminálu:\nsudo apt install texlive-latex-extra texlive-luatex texlive-lang-czechslovak')
    return s + _t('Balíček, který ho obsahuje, najdete v terminálu:\nsudo apt install apt-file && sudo apt-file update\n' \
        'apt-file search /%s') % soubor


class NevejdeSe(Exception):
    """Něco je vyšší než strana; dokument se vysází znovu a tyto prvky se rozdělí nebo zmenší."""


KLID, NEJDELE = 420 if WINDOWS else 180, 780         # Windows: první sazba sestavuje seznam písem; sekundy: bez známky pokroku, celkem (makro ve Writeru čeká 15 minut)


def ukonci(p):
    """Ukončí LuaLaTeX i s programy, které spustil."""
    if WINDOWS:
        program(['taskkill', '/T', '/F', '/PID', str(p.pid)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if p.poll() is None:
            p.kill()
        return
    try:
        os.killpg(p.pid, signal.SIGKILL)
    except OSError:
        p.kill()


def spust_tex(lua, prac, konec, kody, pruchod=1, stran=0, hlas=None):
    """Spustí LuaLaTeX a hlídá, jestli nezůstal viset v nekonečné smyčce."""
    vypis = Path(prac, 'vypis.txt')
    with open(str(vypis), 'wb') as f:
        p = subprocess.Popen([lua, '-interaction=nonstopmode', '-halt-on-error', '-file-line-error', 'dokument.tex'],
                             cwd=str(prac), stdout=f, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, **({'creationflags': 0x08000000} if WINDOWS else {'start_new_session': True}))
        velikost, zmena, ukazano = -1, time.monotonic(), 0
        while True:
            try:
                p.wait(0.2)
                break
            except subprocess.TimeoutExpired:
                pass
            ted, v = time.monotonic(), vypis.stat().st_size
            if Beh.slozka:                                 # hotové strany vypisuje LuaLaTeX jako [1] [2]…
                hotovo = 0
                if v != velikost:
                    hotovo = len(re.findall(rb'\[\d+(?=[\]\s{<])', vypis.read_bytes()))
                try:
                    cast = min(hotovo / stran, 1) if stran else 0
                    Beh.pokrok(0.1 + 0.88 * (pruchod - 1 + 0.15 + 0.85 * cast if hotovo else pruchod - 1) / max(3, pruchod))
                except Zruseno:
                    ukonci(p)
                    p.wait()
                    raise
                if hotovo > ukazano and hlas:
                    ukazano = hotovo
                    hlas(_t('Sázím dokument, průchod %d, strana %d%s…') % (pruchod, hotovo, _t(' z %d') % stran if stran >= hotovo else ''))
            if v != velikost:
                velikost, zmena = v, ted
            if ted - zmena > KLID or ted > konec:
                ukonci(p)
                p.wait()
                podez = [k for _, _, k in kody if re.search(r'\\(?:loop|repeat|while|def|gdef|newcommand|renewcommand|foreach|input)\b', k)]
                raise Chyba(_t('Sazba se zasekla, proto jsem ji po %d minutách zastavil.') % (KLID // 60 if ted <= konec else NEJDELE // 60) + (
                    _t(' Nejspíš je to nekonečná smyčka v tomto kódu LaTeX:\n\n') + _t('\nnebo\n').join(zkrat(k, 200) for k in podez[:3]) if podez
                    else _t(' Nejčastější příčinou je nekonečná smyčka ve vloženém kódu LaTeX.') if kody else
                    _t(' Zkuste to znovu; pokud se to opakuje, najděte místo v dokumentu, které ji způsobuje.')))
    return p.returncode, vypis.read_bytes().decode('utf8', 'replace')


def precti_kontrolu(prac):
    """Záznam o hotových stranách: (značky odstavců v PDF, místa mimo stranu, zda kontrola běžela)."""
    p = Path(prac, 'dokument.glo')
    zn, mimo, bezela = set(), [], False
    for r in (p.read_text('utf8', 'replace').splitlines() if p.exists() else []):
        if r[:2] == 'Z ':
            zn.add(int(r[2:]))
        elif r[:1] == 'A':
            bezela = True
        else:
            m = re.match(r'([MXDP]) (\d+) (\d+) (.*)', r)
            if m:
                mimo.append((m[1], int(m[2]), int(m[3]), m[4].strip()))
    return zn, mimo, bezela


STAV_SAZBY = ('.aux', '.toc', '.out', '.lof')


def soubor_sazby(prac, pdf):
    """Kde je uložený stav minulé sazby téhož dokumentu. Po změně stylů nebo verze se začíná znovu."""
    d = mezipamet('sazba')
    hl = Path(prac, 'dokument.tex').read_bytes().split(b'\\begin{document}')[0]
    return d and d / (hashlib.sha256(os.path.abspath(str(pdf)).encode('utf8', 'replace') + VERZE.encode() + hl).hexdigest()[:32] + '.zip')


def obnov_sazbu(prac, f):
    """Čísla stran, obsah a odkazy z minula: když se nezmění, stačí jeden průchod místo dvou."""
    try:
        with zipfile.ZipFile(str(f)) as z:
            for x in STAV_SAZBY:
                if 'dokument' + x in z.namelist():
                    Path(prac, 'dokument' + x).write_bytes(z.read('dokument' + x))
        return True
    except (OSError, zipfile.BadZipFile, zlib.error, RuntimeError):
        zahod_sazbu(prac)
        return False


def zahod_sazbu(prac):
    for x in STAV_SAZBY:
        if Path(prac, 'dokument' + x).exists():
            Path(prac, 'dokument' + x).unlink()


def uloz_sazbu(prac, f):
    b = io.BytesIO()
    with zipfile.ZipFile(b, 'w', zipfile.ZIP_DEFLATED) as z:
        for x in STAV_SAZBY:
            if Path(prac, 'dokument' + x).exists():
                z.writestr('dokument' + x, Path(prac, 'dokument' + x).read_bytes())
    uloz_do_mezipameti(f.parent, f.name, b.getvalue())


def stav_sazby(prac):
    return tuple(Path(prac, 'dokument' + x).read_bytes() if Path(prac, 'dokument' + x).exists() else b'' for x in STAV_SAZBY)


def vysazej(prac, hlas, upoz, kody=(), texty=(), smi_znovu=False, konec=None, vyrizene=(), misto=lambda x: '', stran=0, navazuje=False):
    lua = shutil.which('lualatex')
    if not lua:
        raise Chyba(_t('Chybí LuaLaTeX. Nainstalujte ho: ') + prikaz_instalace('texlive-luatex'))
    predtim = stav_sazby(prac) if navazuje else None
    konec = konec or time.monotonic() + NEJDELE
    for i in range(1, 6):
        hlas(_t('Sázím dokument, průchod %d…') % i)
        kod_konce, vystup = spust_tex(lua, prac, konec, kody, i, stran, hlas)
        stran = len(re.findall(r'\[\d+(?=[\]\s{<])', vystup)) or stran
        lp = Path(prac, 'dokument.log')
        log = lp.read_text('utf8', 'replace') if lp.exists() else vystup
        if (kod_konce or not Path(prac, 'dokument.pdf').exists()) and navazuje and i == 1:
            zahod_sazbu(prac)                              # příčinou může být stav z minula
            predtim = None
            continue
        if kod_konce or not Path(prac, 'dokument.pdf').exists():
            m = re.search(r"File `([^']+)' not found", log)
            if m:
                raise Chyba(chybi_soubor(m[1], kody))
            m = re.search(r'^\S*?dokument\.tex:(\d+): (.*)', log, re.M)
            kde = [k for a, b, k in kody if m and a <= int(m[1]) <= b + 1]
            if kde:
                r = re.search(r'^l\.\d+ (.*)$', log[m.end():], re.M)      # místo, kam TeX dočetl
                konec = r[1].strip()[-12:] if r else ''
                presne = [k for k in kde if konec and konec in k] or kde
                co = m[2].strip()
                nezn = re.search(r'(\\[a-zA-Z@]+)\s*$', r[1]) if r and 'Undefined control' in co else None
                raise Chyba(_t('Chyba v kódu LaTeX%s:\n\n%s\n\nTeX hlásí: %s') % (
                    _t(', neznámý příkaz ') + nezn[1] if nezn else '', _t('\nnebo\n').join(
                        zkrat(k) + (_t('\nMísto: ') + misto(k) if misto(k) else '') for k in presne[:3]), co))
            m = re.search(r'^(?:!|\S+?:\d+:) .*(?:\n.*){0,3}', log, re.M)
            raise Chyba(_t('LaTeX skončil chybou:\n') + (m[0] if m else log[-600:]))
        zn, mimo, bezela = precti_kontrolu(prac)
        velke = {n for druh, _, n, _ in mimo if druh in 'MD' and n not in vyrizene}
        if velke and smi_znovu:
            raise NevejdeSe(velke)
        ted = stav_sazby(prac)
        if ted == predtim:
            break
        predtim = ted
    for m in sorted(set(re.findall(r'SAZBA-CHYBI-PISMO: (.*)', log))):
        upoz.setdefault('Písmo není nainstalované, použil jsem náhradní', []).append(m)
    for m in sorted(set(re.findall(r'Missing character: There is no (\S+)', log))):
        upoz.setdefault('Znak chybí v písmu a v PDF nebude vidět', []).append(m)
    for m in sorted(set(re.findall(r'SAZBA-CHYBI-DELENI: (\w+)', log))):
        upoz.setdefault('Chybí pravidla dělení slov pro cizí jazyk, jeho slova se nedělí (doinstalujte balíček)', []).append(
            MIKTEX + 'babel-%s' % m if miktex() else 'sudo apt install texlive-lang-' + BALIK_JAZYKA.get(m, 'european'))
    ploche = log.replace('\n', '')
    for m in OrderedDict.fromkeys(re.findall(r"Reference `([^']+)' on page \S+ undefined", ploche)):
        upoz.setdefault('Odkaz v kódu LaTeX vede na neexistující \\label, v PDF je místo něj ??', []).append(m)
    for m in OrderedDict.fromkeys(re.findall(r"Label `([^']+)' multiply defined", ploche)):
        upoz.setdefault('Stejný \\label je v kódu LaTeX víckrát', []).append(m)
    # pojistka: text, který není na žádné straně, nebo je mimo ni
    chybi = [s for n, s in enumerate(texty) if n not in zn]
    if chybi:
        upoz.setdefault('Text se nepodařilo převést a v PDF chybí', []).extend(chybi)
    for druh, co in (('MX', _t('POZOR, část obsahu je mimo stránku a není vidět')), ('D', _t('Obsah se nevešel na stranu, přesahuje přes její spodní okraj'))):
        for d, st, n, s in mimo:
            if d in druh:
                upoz.setdefault(co, []).append(_t('v PDF strana %d: %s%s') % (st, s.replace('[obrázek]', '[%s]' % _t('obrázek'))[:50] or _t('obrázek'), _t(' – ve Writeru ') + misto(n) if misto(n) else ''))
    vpravo = [_t('v PDF strana %d: %s') % (st, s.replace('[obrázek]', '[%s]' % _t('obrázek'))[:40]) for d, st, _, s in mimo if d == 'P']
    if not bezela:
        for x in re.findall(r'Overfull \\vbox \(([\d.]+)pt too high\)', log):
            if float(x) > 12:
                upoz['Některá strana přetekla přes spodní okraj o %.0f mm, zkontrolujte ji' % (float(x) * 0.3515)] = []
    sir = [float(x) for x in re.findall(r'Overfull \\hbox \(([\d.]+)pt too wide', log)]
    if any(x > 6 for x in sir):
        upoz['Některý řádek nebo tabulka přesahuje okraj o %.0f mm' % (max(sir) * 0.3515)] = vpravo
    m = re.search(r'Output written on .*?\((\d+) pages?', log.replace('\n', ''))
    return int(m[1]) if m else 0


def doplnit_nastaveni(p):
    """Do souboru ze starší verze připíše nové volby i s vysvětlením."""
    try:
        ma = p.read_bytes().decode('utf-8-sig')
        nove, pozn = '', ''
        klic = lambda k: r'(?m)^\s*(?:%s)\s*[=:]' % '|'.join([k] + [a for a, c in VOLBY.items() if a == k or c == k] + [VOLBY.get(k, k)])
        anglicky = re.search(r'(?m)^\s*(?:%s)\s*[=:]' % '|'.join(VOLBY), ma)     # nové volby v jazyce souboru
        for r in (INI_EN if anglicky else INI).split('\n[wriset]\n')[1].splitlines():
            if r.startswith(';'):
                pozn += r + '\n'
                continue
            if '=' in r and not re.search(klic(r.split('=')[0].strip()), ma):
                nove += pozn + r + '\n'
            pozn = ''
        if nove:
            p.write_text(ma.rstrip('\n') + '\n' + nove, 'utf8')
    except (OSError, UnicodeDecodeError):
        pass


def nacti_nastaveni(cesta=None):
    p = Path(cesta) if cesta else soubor_nastaveni()
    if not p.exists() and not cesta:
        try:
            p.parent.mkdir(parents=True, exist_ok=True)
            d = (INI if Jazyk.kod == 'cs' else INI_EN).encode('utf8')
            for stare in (p.parent.parent / 'writex' / 'writex.ini', p.parent.parent / 'sazba' / 'sazba.ini'):     # verze 1.2 až 3.10, 1.0 a 1.1
                if stare.exists():                         # po bajtech, soubor může být v jiném kódování
                    d = re.sub(rb'(?im)^((?:\xef\xbb\xbf)?[ \t]*)\[(?:writex|sazba)\]', rb'\1[wriset]', stare.read_bytes())
                    d = d.replace(b'WriTeX', b'WriSet').replace('nástroje Sazba'.encode('utf8'), 'převodníku WriSet'.encode('utf8'))
                    break
            p.write_bytes(d)
            okno = p.parent.parent / 'writex' / 'okno.txt'
            if okno.exists() and not (p.parent / 'okno.txt').exists():
                shutil.copyfile(str(okno), str(p.parent / 'okno.txt'))
        except OSError:
            pass
    if cesta and not p.exists():
        raise Chyba(_t('Soubor nastavení neexistuje: %s') % p)
    c = configparser.ConfigParser(interpolation=None, strict=False)     # opakovaná volba: platí poslední
    c.read_string(INI)
    zname, vlastni = set(c['wriset']), configparser.ConfigParser(interpolation=None, strict=False)
    try:
        if p.exists():
            d = p.read_bytes()
            try:
                t = d.decode('utf-8-sig')
            except UnicodeDecodeError:                     # uložené editorem v jiném kódování
                t = d.decode('cp1250', 'replace')
            t = re.sub(r'(?m)^(\s*)\[writex\]', r'\1[wriset]', t)        # soubor z verze 3.10 a starší
            vlastni.read_string(t if re.search(r'(?m)^\s*\[', t) else '[wriset]\n' + t, str(p))
    except OSError:
        pass
    except configparser.Error as e:
        raise Chyba(_t('Chyba v souboru nastavení %s: %s') % (p, e))
    n, psano = {k: w.strip() for k, w in c['wriset'].items()}, {}
    for k, w in vlastni['wriset'].items() if vlastni.has_section('wriset') else ():
        cz = VOLBY.get(k, k)                               # anglické volby a hodnoty jsou rovnocenné s českými
        n[cz], psano[cz] = w.strip(), (k, w.strip())
        if cz in zname and n[cz].lower() in HODNOTY:
            n[cz] = HODNOTY[n[cz].lower()]
    n['chyby'] = [_t('%s (neznámá volba)') % k for k in n if k not in zname]
    vychozi = configparser.ConfigParser(interpolation=None)
    vychozi.read_string(INI)

    def spatne(k):                                         # překlep nesmí tiše změnit význam: platí výchozí hodnota
        jm, w = psano.get(k, (k, n[k]))
        n[k] = vychozi['wriset'][k]
        zpet = {v: a for a, v in HODNOTY.items()} if jm in VOLBY else {}
        n['chyby'].append(_t('%s = %s, použil jsem výchozí %s') % (jm, w or _t('(prázdné)'), {'ano': 'yes', 'ne': 'no'}.get(n[k], zpet.get(n[k], n[k]))
                                                                   if jm in VOLBY else n[k]))
    ANO, NE = ('ano', 'yes', 'true', '1'), ('ne', 'no', 'false', '0')
    for k, moz in (('nezlomitelne_mezery', ANO + NE), ('ulozit_tex', ANO + NE), ('obtekani', ANO + NE), ('presouvat_obrazky', ANO + NE + ('popisek', 'popisky')),
                   ('odstavce', ('dokument', 'odsazeni', 'mezera')), ('citace', ('dokument', 'cislo', 'autor')), ('deleni_slov', ANO + ('dokument',))):
        if n[k].lower() not in moz:
            spatne(k)
    ba = re.match(r'#?([0-9a-fA-F]{6})$', n['barva_odkazu'])
    if ba:
        n['barva_odkazu'] = ba[1]
    elif n['barva_odkazu'].lower() not in NE:
        spatne('barva_odkazu')
    for k, od, do in (('velikost', 4, 72), ('radkovani', 0.5, 4)):
        m = re.match(r'(\d+(?:[.,]\d+)?)\s*(?:pt|b\.?|bodů)?$', n[k])
        if m and od <= float(m[1].replace(',', '.')) <= do:
            n[k] = m[1]
        elif k == 'velikost' and n[k].lower() == 'dokument':
            n[k] = 'dokument'
        else:
            spatne(k)
    for k in ('pismo', 'pismo_nadpisu', 'pismo_tabulek'):
        if not n[k]:
            spatne(k)
        if re.search(r'[%#{}\\$&~^\[\]]', n[k]):
            raise Chyba(_t('V nastavení je neplatný název písma: %s = %s') % (k, n[k]))
    ano = lambda k: n[k].lower() in ANO
    n['mezery'], n['ulozit_tex'] = ano('nezlomitelne_mezery'), ano('ulozit_tex')
    n['plovouci'] = 1 if n['presouvat_obrazky'].lower().startswith('popis') else 2 * ano('presouvat_obrazky')
    n['obtekani'], n['deleni'] = ano('obtekani'), ano('deleni_slov')
    if not cesta:
        doplnit_nastaveni(p)
    return n


# hlášení podle závažnosti; co tu není, patří mezi věci ke kontrole
VAZNE = ('Text se nepodařilo', 'Vložený kód nemá', 'POZOR', 'Obrázek je poškozený', 'Obrázek SVG se', 'Obrázek SVG je', 'Obrázky SVG, kresby', 'Obrázek není uložený', 'Formát obrázku', 'Znak chybí', 'Kresbu z Writeru',
         'Vložený objekt', 'Neznámý objekt', 'Křížový odkaz nemá', 'Odkaz uvnitř', 'Odkaz v kódu', 'Přeškrtnutí se nezobrazí')
INFORMACE = ('Skrytý text', 'Koncové poznámky', 'Textový rámeček', 'Dokument obsahuje sledované', 'Popisky měly', 'Odstavec měl skoro', 'Ručně upravený',
             'Obrázek vyšší než strana', 'Dvojité a prostorové', 'Sloupce mají', 'U nadpisu převádím', 'Z kresleného tvaru', 'Vynechal jsem prázdný')


def zprava(pocet, upoz, stran, pdf):
    r = [_t('Hotovo: %s') % pdf, _t('Stran: %d') % stran,
         _t('Převedeno: ') + (', '.join(s_cislem(n, k) for k, n in pocet.items() if n) or _t('text'))]
    skup = OrderedDict((x, []) for x in ('CHYBÍ V PDF NEBO NEFUNGUJE', 'ZKONTROLUJTE', 'JEN PRO INFORMACI'))
    for k, kde in upoz.items():
        skup[list(skup)[0 if k.startswith(VAZNE) else 2 if k.startswith(INFORMACE) else 1]].append((k, list(OrderedDict.fromkeys(kde))))
    if not upoz:
        r += ['', _t('Nic ke kontrole.')]
    for nazev, body in skup.items():
        if body:
            r += ['', '%s (%d)' % (_t(nazev), len(body)), '─' * 40]
        for i, (k, kde) in enumerate(body):
            r += ([''] if i else []) + ['- ' + preloz(k) + (':' if kde else '')]
            r += ['     • ' + x for x in kde[:40]] + ([_t('     • a další (%d)') % (len(kde) - 40)] if len(kde) > 40 else [])
    return '\n'.join(r)


def pro_cteni(s):
    """Soubor k ručním úpravám: bez kontrolních značek a s otiskem, podle kterého se příště poznají úpravy."""
    s = re.sub(r'\\sazba(?:z|id)\{\d+\}', '', s)
    s = re.sub(r'(\\sazbanadpis)\[\]', r'\1', s)
    if Jazyk.kod != 'cs':                                  # vysvětlivky v komentářích
        s = re.sub(r'\A% Vytvořil (WriSet \S+) z dokumentu Writeru\.', r'% Created by \1 from a Writer document.', s)
        s = '\n'.join(Jazyk.komentare.get(re.sub('^%%', '%', x), x) for x in s.split('\n'))
        s = re.sub(r'(?m)^% podle stylu (.*): velikost písma a vzdálenost řádků.*$', r'% from the style \1: font size and line height in points, space between paragraphs, first-line indent', s)
        s = re.sub(r'(?m)^(\\sazbabunka\{\d+\}\{[\d.]+mm\})% řádek (\d+), sloupec (\d+)$', r'\1% row \2, column \3', s)
        s = re.sub(r'(?m)(?<=\})% poznámky pod čarou$', '% footnotes', s).replace('%nadpis\n', '%heading\n')
    return s + '%% otisk: %s\n' % hashlib.md5(s.encode('utf8')).hexdigest()


def zachovej_upravy(f):
    """Soubor, který uživatel od posledního převodu změnil, se nesmí přepsat."""
    if not f.exists():
        return ''
    s = f.read_text('utf8', 'replace')
    m = re.search(r'% otisk: (\w+)\s*$', s)
    if m and hashlib.md5(s[:m.start()].encode('utf8')).hexdigest() == m[1] or not m and s.startswith(('% Vytvořil WriSet ', '% Vytvořil WriTeX ')) and \
            'tento soubor se přepisuje' in s[:200]:
        return ''
    n = 1
    while True:
        j = f.with_name(_t('dokument-upraveny%s.tex') % ('' if n == 1 else '-%d' % n))
        if not j.exists():
            f.rename(j)
            return j.name
        n += 1


class Docasna(tempfile.TemporaryDirectory):
    """Dočasná složka; soubor, který ve Windows ještě drží jiný program, nezmaří hotový převod."""
    def cleanup(self):
        try:
            super().cleanup()
        except OSError:
            if not WINDOWS:
                raise


def over_zapis(pdf):
    """Zjistí před sazbou, jestli půjde PDF uložit. Obsah existujícího souboru se nezmění."""
    try:
        je = pdf.exists()
        with open(str(pdf), 'r+b' if je else 'xb'):
            pass
        if not je:
            pdf.unlink()
    except OSError as e:
        raise Chyba(_t('PDF nejde uložit do %s. Nejspíš je otevřené v jiném programu (Adobe Reader otevřený soubor zamyká), nebo se do složky nesmí zapisovat. Zavřete ho a převod spusťte znovu.') % pdf + '\n\n(%s)' % (e.strerror or e))


def spust(odt, pdf, tex_dir=False, nastaveni=None, hlas=print, kresby=None):
    odt, pdf = Path(odt), Path(pdf)
    if odt.is_dir():
        raise Chyba(_t('%s je složka. Zadejte dokument .odt.') % odt)
    if not odt.exists():
        raise Chyba(_t('Soubor neexistuje: %s') % odt)
    if pdf.is_dir():
        pdf = pdf / (odt.stem + _t('-sazba.pdf'))
    if pdf.exists() and os.path.samefile(str(odt), str(pdf)):
        raise Chyba(_t('Výsledné PDF má stejný název jako dokument %s, přepsalo by ho. Zadejte jiný název.') % odt)
    over_zapis(pdf)
    n = nacti_nastaveni(nastaveni)
    pomoc = [Path(__file__).resolve().with_name(x) for x in ('wriset.lua', 'wriset-prikazy.tex')]
    for f in pomoc:
        if not f.exists():
            raise Chyba(_t('Vedle wriset.py chybí soubor %s. Zkopírujte z WriSet.oxt celou složku python.') % f.name)
    with Docasna(prefix='wriset-', dir=docasna_slozka()) as prac:
        for f in pomoc:
            shutil.copy(str(f), prac)
        hlas(_t('Čtu dokument…'))
        urovne, konec, ulozit = Counter(), time.monotonic() + NEJDELE, tex_dir or n['ulozit_tex']
        try:
            for pokus in range(7):
                p = Prevod(odt, prac, n, hlas, urovne, (os.path.abspath(str(odt)), os.path.abspath(str(pdf))), kresby)
                Path(prac, 'dokument.tex').write_bytes(p.preved().encode('utf8'))
                pamet = soubor_sazby(prac, pdf)
                navazuje = pokus == 0 and bool(pamet) and pamet.exists() and obnov_sazbu(prac, pamet)
                try:
                    stran = vysazej(prac, hlas, p.upoz, p.radky_kodu, [p.s_mistem(*x) for x in p.texty], pokus < 6, konec,
                                    {x for x, k in urovne.items() if k > (0 if x == 0 else 4)},
                                    lambda x: p.mista_kodu.get(x, '') if isinstance(x, str) else p.misto(p.prvky.get(x)) if x else '',
                                    max([m[0] for m in p.mista.values()] or [0]) if p.zna_strany else 0, navazuje)
                    if pamet:
                        uloz_sazbu(prac, pamet)
                    p.dopln_mista()
                    break
                except NevejdeSe as e:
                    hlas(_t('Něco se nevešlo na stranu, upravuji…'))
                    urovne.update({m for x in e.args[0] for m in p.predci_prvku(x)})
            try:
                shutil.copyfile(Path(prac, 'dokument.pdf'), pdf)
            except OSError as e:
                raise Chyba(_t('PDF nejde uložit do %s. Nejspíš je otevřené v jiném programu (Adobe Reader otevřený soubor zamyká), nebo se do složky nesmí zapisovat. Zavřete ho a převod spusťte znovu.') % pdf + '\n\n(%s)' % (e.strerror or e))
        finally:
            if ulozit:
                cil = pdf.with_name(pdf.stem + '-latex')
                (cil / 'obr').mkdir(parents=True, exist_ok=True)
                stary = zachovej_upravy(cil / _t('dokument.tex'))
                if stary:
                    p.pozn('Ručně upravený dokument.tex jsem zachoval pod jiným jménem', stary)
                if Path(prac, 'dokument.tex').exists():
                    (cil / _t('dokument.tex')).write_text(pro_cteni(Path(prac, 'dokument.tex').read_text('utf8')), 'utf8')
                for f in pomoc:
                    shutil.copy(str(f), str(cil))
                for f in Path(prac).glob('*.[to]tf'):
                    shutil.copy(str(f), str(cil))
                for f in Path(prac, 'obr').glob('*') if Path(prac, 'obr').exists() else []:
                    if f.suffix != '.svg':
                        shutil.copy(f, cil / 'obr')
    return zprava(p.pocet, p.upoz, stran, pdf)


SOUBORY = OrderedDict([      # balíček -> co z něj WriSet potřebuje
    ('texlive-latex-base', 'graphicx longtable array hhline fancyhdr hyperref'),
    ('texlive-latex-recommended', 'fontspec microtype xcolor ragged2e'),
    ('texlive-latex-extra', 'titlesec enumitem multirow xurl tcolorbox'),
    ('texlive-luatex', 'luaotfload'),
    ('texlive-plain-generic', 'ulem'),
    ('texlive-lang-czechslovak', 'czech.ldf slovak.ldf'),
    ('fonts-lmodern', 'lmroman10-regular.otf')])


def nalezene(kpse, soubory):
    """Které soubory LaTeX má. Všechny najednou, ve Windows trvá každé spuštění znatelně; zbytek pro jistotu po jednom."""
    def hledej(co):
        try:
            r = program([kpse] + co, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=60).stdout.decode('utf8', 'replace')
        except (OSError, subprocess.TimeoutExpired):
            return set()
        return {re.split(r'[\\/]', x.strip())[-1].lower() for x in r.splitlines() if x.strip()}
    if not kpse:
        return set()
    je = hledej(soubory)
    with ThreadPoolExecutor(4) as e:
        for x in e.map(lambda f: hledej([f]), [f for f in soubory if f.lower() not in je]):
            je |= x
    return je


def kontrola(hlas=lambda kolik, co: None):
    """Zjistí, co v systému chybí. Vrací (v pořádku, text)."""
    r, chybi = [], []

    def stav(ok, co, balik):
        r.append('%s  %s' % (_t('v pořádku') if ok else _t('CHYBÍ      '), co))
        if not ok and balik and balik not in chybi:
            chybi.append(balik)
    r.append('WriSet %s, Python %d.%d' % ((VERZE,) + sys.version_info[:2]))
    hlas(10, _t('Kontroluji LaTeX…'))
    lua, kpse, mik = shutil.which('lualatex'), najdi_kpse(), []
    stav(lua, _t('LuaLaTeX (sazba do PDF)') + (', MiKTeX' if miktex() else ''), 'texlive-luatex')
    svg = shutil.which('rsvg-convert') or shutil.which('inkscape')
    if WINDOWS and svg:
        hlas(25, _t('Kontroluji převod obrázků SVG…'))
        svg = svg if jde_spustit(svg) else None
    stav(svg, _t('převod obrázků SVG') if svg else _t('převod obrázků SVG, kreseb a grafů; ostatní se vysází i bez něj'), None if registr_windows.store else 'librsvg2-bin')
    if not svg and registr_windows.store:
        r.append('            ' + rada_svg())
    hlas(35, _t('Kontroluji balíčky LaTeXu…'))
    maji = nalezene(kpse, [f if '.' in f else f + '.sty' for s in SOUBORY.values() for f in s.split()] + ['unicode-math.sty'])
    for balik, soub in SOUBORY.items():
        nen, navic = [], Jazyk.kod != 'cs' and 'czech' in balik     # české dělení slov jinde potřeba není
        for f in soub.split():
            f = f if '.' in f else f + '.sty'
            if f.lower() not in maji:
                nen.append(f)
        if navic:
            if nen:
                r.append(_t('volitelné  české a slovenské dělení slov (%s) není nainstalované, je potřeba jen pro texty v těchto jazycích') % balik)
        elif miktex() and balik != 'fonts-lmodern':
            mik = list(OrderedDict.fromkeys(mik + ' '.join(map(jmeno_miktex, nen)).split()))
            stav(not nen, _t('balíčky ') + (', '.join(nen) if nen else soub.replace(' ', ', ')), None)
        else:
            stav(not nen, balik + (' (%s)' % ', '.join(nen) if nen else ''), balik)
    hlas(80, _t('Kontroluji písma…'))
    fc = not WINDOWS and shutil.which('fc-list')
    pis = program([fc, ':', 'family'], stdout=subprocess.PIPE).stdout.decode('utf8', 'replace') if fc else ''
    if WINDOWS:                                            # DejaVu instaluje LibreOffice
        pis = ' '.join(pisma_libreoffice())
        if any(any(d.glob('LibertinusSerif-Regular.*')) for d in slozky_pisem()):
            pis += ' Libertinus Serif'
    if WINDOWS and 'DejaVu Sans' not in pis:
        r.append(_t('volitelné  písmo DejaVu Sans (náhradní znaky) není nainstalované, stáhnete ho z dejavu-fonts.github.io'))
    else:
        stav('DejaVu Sans' in pis, _t('písmo DejaVu Sans (náhradní znaky)'), 'fonts-dejavu-core')
    if 'Libertinus Serif' not in pis:
        r.append(_t('volitelné  písmo Libertinus Serif není nainstalované, místo něj se použije Latin Modern'))
    if 'unicode-math.sty' not in maji:
        r.append(_t('volitelné  balíček unicode-math chybí, je potřeba jen pro vzorce ve stylu LaTeX'))
    if mik:
        r += ['', _t('Doinstalujte v MiKTeX Console (Packages) nebo v terminálu:'), MIKTEX + ' '.join(mik)]
    if chybi and WINDOWS:
        baliky = [jmeno_miktex(f if '.' in f else f + '.sty') for b in chybi if b in SOUBORY for f in SOUBORY[b].split()] if lua else []
        r += ['', _t('Doinstalujte v příkazovém řádku a potom restartujte LibreOffice:')] + list(OrderedDict.fromkeys(
            prikaz_instalace(b) for b in chybi if prikaz_instalace(b).startswith('winget') and (b != 'texlive-luatex' or not lua)))
        if baliky:
            r.append((MIKTEX if miktex() else 'tlmgr install ') + ' '.join(OrderedDict.fromkeys(baliky)))
        if not lua:
            r.append(_t('Balíčky LaTeXu zkontrolujte znovu, až bude LaTeX nainstalovaný.'))
    elif chybi:
        r += ['', _t('Doinstalujte v terminálu:'), 'sudo apt install ' + ' '.join(chybi)]
    if svg and not chybi and not mik:
        r += ['', _t('Vše potřebné je nainstalované.')]
    return bool(svg) and not chybi and not mik, '\n'.join(r)


def z_writeru(slozka):
    """Spuštění tlačítkem: úloha i výsledek se předávají v souborech."""
    d = Path(slozka)
    os.chmod(str(d), 0o700)                                # kopii dokumentu v /tmp nemají číst ostatní uživatelé
    odt, pdf = d.joinpath('uloha.txt').read_text('utf8').splitlines()[:2]

    def zapis(jm, s):
        t = d / (jm + '.tmp')
        t.write_text(s, 'utf8')
        nahrad_soubor(t, d / jm)

    def stav(s):                                           # na prvním řádku hotová část v procentech
        zapis('stav.txt', '%d\n%s' % (round(Beh.podil * 100), s))
    Beh.slozka, Beh.podil = d, 0.02
    try:
        zapis('vysledek.txt', 'OK\n' + spust(odt, pdf, hlas=stav, kresby=d))
    except Zruseno:
        zapis('vysledek.txt', 'ZRUSENO\n')
    except Chyba as e:
        zapis('vysledek.txt', 'CHYBA\n%s' % e)
    except Exception as e:
        import traceback
        zapis('vysledek.txt', _t('CHYBA\nNeočekávaná chyba nástroje: %r\n%s') % (e, traceback.format_exc()[-700:]))


def soubor_nastaveni():
    return slozka_nastaveni() / 'wriset' / 'wriset.ini'


def uloz_nastaveni(nove):
    """Změněné volby zapíše do souboru, poznámky a jazyk názvů zůstanou. Při chybě se soubor nezmění, vrátí se její popis."""
    p = soubor_nastaveni()
    puvodni = p.read_bytes()
    n = nacti_nastaveni()
    ted = hodnoty_nastaveni(n)
    vadne = {VOLBY.get(x.split(' = ')[0], x.split(' = ')[0]) for x in n['chyby']}
    try:
        t = puvodni.decode('utf-8-sig')
    except UnicodeDecodeError:
        t = puvodni.decode('cp1250', 'replace')
    anglicky = {c: a for a, c in VOLBY.items()}
    hodnota = {c: a for a, c in HODNOTY.items()}
    hodnota.update(ano='yes', ne='no')
    for k, v in nove.items():
        if k in ('velikost', 'radkovani'):
            v = v.replace(',', '.')
        if k not in ted or v == ted[k] and k not in vadne:
            continue
        cizi = lambda jm: hodnota.get(v, v) if jm in VOLBY else v
        t, pocet = re.subn(r'(?m)^([ \t]*)(%s|%s)([ \t]*[=:][ \t]*).*$' % (k, anglicky[k]), lambda m: m[1] + m[2] + m[3] + cizi(m[2]), t)
        if not pocet:
            jm = anglicky[k] if re.search(r'(?m)^\s*(?:%s)\s*[=:]' % '|'.join(VOLBY), t) else k
            t = t.rstrip('\n') + '\n%s = %s\n' % (jm, cizi(jm))
    zkus = p.with_name('wriset.novy')
    zkus.write_text(t, 'utf8')
    try:
        chyby = []
        for x in nacti_nastaveni(str(zkus))['chyby']:      # neznámá volba navíc uložení nebrání
            k = VOLBY.get(x.split(' = ')[0], x.split(' = ')[0])
            if k in nove:
                chyby.append({'velikost': _t('Velikost textu: „%s“ (zadejte číslo od 4 do 72)'), 'radkovani': _t('Řádkování: „%s“ (zadejte číslo od 0,5 do 4)'),
                              'barva_odkazu': _t('Barva odkazů: „%s“ (zadejte šest znaků, například 1F3A93)')}.get(k, k + ': %s') % nove[k])
        if not chyby:
            zkus.replace(p)
        return chyby
    except Chyba as e:
        return [str(e)]
    finally:
        if zkus.exists():
            zkus.unlink()


def hodnoty_nastaveni(n):
    """Volby v jednotném zápisu pro formulář: ano/ne, dokument, …"""
    r = OrderedDict()
    for k in VOLBY.values():
        v = {True: 'ano', False: 'ne'}.get(n[k], n[k]) if isinstance(n[k], bool) else n[k]
        m = v.lower()
        r[k] = 'ano' if m in ('ano', 'yes', 'true', '1') and k not in ('radkovani', 'velikost') else 'ne' if m in ('ne', 'no', 'false', '0') and k != 'radkovani' else \
            'popisek' if m.startswith('popis') and k == 'presouvat_obrazky' else m if m in HODNOTY.values() else v
    return r


def okno_nastaveni(co, soubor):
    """Spojení s formulářem ve Writeru: cti, uloz, obnov, vychozi. Data i výsledek jsou v souboru."""
    f, p = Path(soubor), soubor_nastaveni()
    try:
        if co == 'uloz':
            chyby = uloz_nastaveni(dict(r.split('=', 1) for r in f.read_text('utf8').splitlines() if '=' in r))
            f.write_text('CHYBA\n' + '\n'.join(chyby) if chyby else 'OK\n', 'utf8')
            return
        if co == 'obnov' and p.exists():
            p.replace(p.with_name('wriset.zaloha'))
        if co == 'vychozi':
            c = configparser.ConfigParser(interpolation=None)
            c.read_string(INI)
            n = dict(c['wriset'])
        else:
            n = nacti_nastaveni()
        h = hodnoty_nastaveni(n)
        if Jazyk.kod == 'cs':
            h.update((k, h[k].replace('.', ',')) for k in ('velikost', 'radkovani'))
        f.write_text('OK\n' + '\n'.join('%s=%s' % x for x in h.items()), 'utf8')
    except Chyba as e:
        f.write_text('CHYBA\n%s' % e, 'utf8')
    except OSError as e:
        f.write_text('CHYBA\n%s' % e, 'utf8')


def citace_pro_makro(co, soubor):
    """Spojení s formulářem citací; zadání i výsledek jsou v souboru, první řádek výsledku je OK nebo CHYBA."""
    f = Path(soubor)
    try:
        r = 'OK\n' + wriset_citace.prikaz(co, f.read_text('utf8'), Jazyk.kod)
    except OSError as e:
        r = 'CHYBA\n%s' % e
    except Exception as e:
        r = _t('CHYBA\nNeočekávaná chyba nástroje: %r\n%s') % (e, '')
    f.write_bytes(r.encode('utf8', 'replace'))


def kontrola_pro_makro(cil):
    """Kontrola s průběhem pro okno ve Writeru: CÍL.stav průběh, CÍL.zrus pokyn skončit, CÍL hotový výsledek."""
    stav, zrus, nove = (Path(str(cil) + x) for x in ('.stav', '.zrus', '.nove'))

    def hlas(kolik, co):
        if zrus.exists():
            raise KeyboardInterrupt
        nove.write_text('%d\n%s' % (kolik, co), 'utf8')
        nahrad_soubor(nove, stav)
    ok = False
    try:
        try:
            ok, t = kontrola(hlas)
        except Exception as e:
            t = _t('CHYBA\nNeočekávaná chyba nástroje: %r\n%s') % (e, '')
            t = t.split('\n', 1)[1]
        if not zrus.exists():
            nove.write_text(('OK\n' if ok else 'CHYBA\n') + t, 'utf8')
            nahrad_soubor(nove, cil)
    except KeyboardInterrupt:
        pass
    for f in (stav, zrus, nove):
        for _ in range(20):                                # makro ho může právě číst
            try:
                if f.exists():
                    f.unlink()
                break
            except OSError:
                time.sleep(0.1)
    return ok


def main():
    if WINDOWS:
        priprav_windows()
        for v in (sys.stdout, sys.stderr):                 # konzole nemusí umět všechny znaky
            if v is not None:
                v.reconfigure(errors='replace')
    volba = [y for x, y in zip(sys.argv, sys.argv[1:]) if x in ('--jazyk', '--lang')] + [x.split('=', 1)[1] for x in sys.argv if x.startswith(('--jazyk=', '--lang='))]
    Jazyk.nastav(volba[-1] if volba else None)
    a = argparse.ArgumentParser(description=_t('Vysází dokument Writeru (.odt) LuaLaTeXem do PDF.'))
    a.add_argument('odt', nargs='?')
    a.add_argument('-o', '--vystup', '--output', dest='vystup', help=_t('výsledné PDF (jinak <název>-sazba.pdf vedle dokumentu)'))
    a.add_argument('--tex', action='store_true', help=_t('uložit i zdrojový kód LaTeXu a obrázky'))
    a.add_argument('--nastaveni', '--settings', dest='nastaveni', metavar='FILE.ini', help=_t('jiný soubor nastavení'))
    a.add_argument('--otevrit', '--open', dest='otevrit', action='store_true', help=_t('po dokončení PDF otevřít'))
    a.add_argument('--z-writeru', help=argparse.SUPPRESS)
    a.add_argument('--okno-nastaveni', nargs=2, help=argparse.SUPPRESS)
    a.add_argument('--citace', nargs=2, help=argparse.SUPPRESS)
    a.add_argument('--jazyk', '--lang', dest='jazyk', metavar='cs|en', help=_t('jazyk hlášení: cs nebo en (jinak podle systému)'))
    a.add_argument('--kontrola', '--check', dest='kontrola', nargs='?', const='-', metavar='FILE', help=_t('zkontrolovat, zda je nainstalováno vše potřebné'))
    n = a.parse_args()
    if n.kontrola:
        if n.kontrola == '-':
            ok, t = kontrola()
            print(t)
        else:
            ok = kontrola_pro_makro(Path(n.kontrola))
        return None if ok else sys.exit(1)
    if n.okno_nastaveni:
        return okno_nastaveni(*n.okno_nastaveni)
    if n.citace:
        return citace_pro_makro(*n.citace)
    if n.z_writeru:
        return z_writeru(n.z_writeru)
    if not n.odt:
        a.error(_t('zadejte dokument .odt'))
    pdf = n.vystup or str(Path(n.odt).with_name(Path(n.odt).stem + _t('-sazba.pdf')))
    try:
        print(spust(n.odt, pdf, n.tex, n.nastaveni))
    except Chyba as e:
        sys.exit(_t('CHYBA: %s') % e)
    if n.otevrit and WINDOWS:
        os.startfile(pdf)
    elif n.otevrit and shutil.which('xdg-open'):
        subprocess.Popen(['xdg-open', pdf])


if __name__ == '__main__':
    main()
