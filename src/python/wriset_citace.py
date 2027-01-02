# WriSet: citace a seznam literatury podle ČSN ISO 690. Používá ho wriset.py, musí ležet vedle něj.
# Copyright (C) 2026 mirajh
# SPDX-License-Identifier: GPL-3.0-or-later
"""Zdroje jsou v dokumentu uložené jako běžné citace Writeru (text:bibliography-mark), zdroj je tu slovník s názvy polí z ODF.
Seznam literatury je oddíl ODDIL s hotovým textem; při převodu do PDF se sestaví znovu, takže vždy odpovídá citacím."""
import re, unicodedata, zipfile
import xml.etree.ElementTree as ET
from collections import OrderedDict

TEXT = '{urn:oasis:names:tc:opendocument:xmlns:text:1.0}'
STYLE = '{urn:oasis:names:tc:opendocument:xmlns:style:1.0}'
FO = '{urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0}'
XLINK = '{http://www.w3.org/1999/xlink}'
ODDIL = 'WriSet-literatura'

# pořadí odpovídá konstantám com.sun.star.text.BibliographyDataType
TYPY = ('article', 'book', 'booklet', 'conference', 'inbook', 'incollection', 'inproceedings', 'journal', 'manual', 'mastersthesis', 'misc',
        'phdthesis', 'proceedings', 'techreport', 'unpublished', 'email', 'www', 'custom1', 'custom2', 'custom3', 'custom4', 'custom5')
POLE = ('identifier', 'bibliography-type', 'author', 'title', 'year', 'publisher', 'address', 'booktitle', 'chapter', 'edition', 'editor', 'howpublished',
        'institution', 'journal', 'month', 'note', 'annote', 'number', 'organizations', 'pages', 'school', 'series', 'report-type', 'volume', 'url',
        'custom1', 'custom2', 'custom3', 'custom4', 'custom5', 'isbn')

SLOVA = {
    'cs': {'a': 'a', 'bezroku': 'b. r.', 's': 's.', 'ss': 's.', 'vyd': '%s. vyd.', 'z': 'Dostupné z: ', 'cit': '[cit. %s]', 'c': 'č. %s', 'kap': 'kap. %s',
           'mastersthesis': 'Diplomová práce', 'phdthesis': 'Disertační práce'},
    'sk': {'a': 'a', 'bezroku': 'b. r.', 's': 's.', 'ss': 's.', 'vyd': '%s. vyd.', 'z': 'Dostupné z: ', 'cit': '[cit. %s]', 'c': 'č. %s', 'kap': 'kap. %s',
           'mastersthesis': 'Diplomová práca', 'phdthesis': 'Dizertačná práca'},
    'en': {'a': 'and', 'bezroku': 'n.d.', 's': 'p.', 'ss': 'pp.', 'vyd': '%s ed.', 'z': 'Available from: ', 'cit': '[viewed %s]', 'c': 'no. %s', 'kap': 'chap. %s',
           'mastersthesis': 'Master’s thesis', 'phdthesis': 'Doctoral thesis'}}


# ------------------------------------------------------------------ jména a řazení

def mala(x):
    """Jméno osoby opsané celé verzálkami (NOVÁK, JAN) na obvyklý zápis; iniciály J. R. R. a JK zůstanou."""
    return re.sub(r'[^\W\d_]{3,}', lambda m: m[0].capitalize(), x) if x.isupper() else x


def jmena(s):
    """„Novák, Jan; Malá, Eva“ -> [(příjmení, jméno)]; bez čárky je to organizace a zůstane celá."""
    r = []
    s = (s or '').strip()                                  # „and“ bývá i v názvu organizace
    for x in re.split(r'\s*;\s*' if ';' in s or s.count(',') < 2 else r'\s+and\s+', s):
        x = x.strip()
        if x:
            p, _, j = x.partition(',')
            r.append((mala(p.strip()), mala(j.strip())) if j.strip() else (p.strip(), ''))
    return r


def vycet(j, a, velka=True):
    """NOVÁK, Jan; MALÁ, Eva a DVOŘÁK, Petr; od čtyř autorů první a et al."""
    dalsi = len(j) > 3 or any(p.lower() in ('et al.', 'et al', 'others') for p, _ in j)
    j = [x for x in j if x[0].lower() not in ('et al.', 'et al', 'others')]
    if not j:
        return ''
    t = [(p.upper() if velka else p) + (', ' + k if k and velka else '') for p, k in (j[:1] if dalsi else j)]
    if dalsi:
        return t[0] + ' et al.'
    return ('; ' if velka else ', ').join(t[:-1]) + ' %s ' % a + t[-1] if len(t) > 1 else t[0]


def klic_razeni(s):
    """České řazení: č, ř, š, ž a ch jsou samostatná písmena, ostatní diakritika rozhoduje až při shodě."""
    s = unicodedata.normalize('NFC', re.sub(r'[^\w\s]', '', s.casefold()))
    hlavni = []
    for x in re.findall('ch|.', s, re.S):
        if x in ('č', 'ř', 'š', 'ž', 'ch'):
            hlavni.append(({'č': 'c', 'ř': 'r', 'š': 's', 'ž': 'z', 'ch': 'h'}[x], 1))
        else:
            hlavni.append((unicodedata.normalize('NFD', x)[0], 0))
    return hlavni, s


# ------------------------------------------------------------------ ISO 690

def veta(s):
    s = s.strip()
    return s if not s or s[-1] in '.?!…' else s + '.'


def strany(s):
    return re.sub(r'(?<=\d)\s*(?:--?|–)\s*(?=\d)', '–', s.strip())


def poradi_en(n):
    return '%d%s' % (n, 'th' if n % 100 in (11, 12, 13) else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th'))


class Seznam:
    """Citované zdroje v pořadí prvního výskytu. rezim: cislo = [1], autor = (Novák, 2020)."""

    def __init__(self, zdroje, rezim, jazyk):
        self.rezim, self.jazyk = rezim, jazyk if jazyk in SLOVA else 'en'
        self.w = SLOVA[self.jazyk]
        self.zdroje = OrderedDict()
        for z in zdroje:
            self.zdroje.setdefault(z.get('identifier', ''), z)
        self.znacka, self.pismeno, zaklad = {}, {}, OrderedDict()
        abeceda = sorted(self.zdroje, key=lambda k: self._klic(self.zdroje[k]))
        for k in abeceda:                                  # Novák, 2020a a Novák, 2020b
            zaklad.setdefault(self._autor_rok(self.zdroje[k]).casefold(), []).append(k)
        for sk in zaklad.values():
            for i, k in enumerate(sk):
                self.pismeno[k] = self._pismena(i) if len(sk) > 1 else ''
        self.autor_rok = {k: self._autor_rok(z) + self.pismeno[k] for k, z in self.zdroje.items()}
        self.poradi = list(self.zdroje) if rezim == 'cislo' else abeceda
        self.znacka = {k: str(i) for i, k in enumerate(self.poradi, 1)} if rezim == 'cislo' else self.autor_rok

    @staticmethod
    def _pismena(i):
        return ('' if i < 26 else chr(96 + i // 26)) + chr(97 + i % 26)

    @staticmethod
    def _tvurce(z):
        """(jména, jsou to editoři); když chybí i organizace, je první název."""
        if jmena(z.get('author')):
            return jmena(z['author']), False
        if jmena(z.get('editor')) and not z.get('booktitle'):
            return jmena(z['editor']), True
        return ([(z['organizations'].strip(), '')] if z.get('organizations', '').strip() else []), False

    def _rok(self, z):
        return z.get('year', '').strip() or self.w['bezroku']

    def _autor_rok(self, z):
        j = self._tvurce(z)[0]
        kdo = vycet(j if len(j) < 3 else j[:1] + [('et al.', '')], self.w['a'], False) if j else \
            re.split(r'[:.?!]', z.get('title', ''))[0].strip() or z.get('identifier', '')
        return '%s, %s' % (kdo, self._rok(z))

    def _klic(self, z):
        j = self._tvurce(z)[0]
        return klic_razeni(' '.join(p + ' ' + k for p, k in j) or z.get('title', '')), self._rok(z), klic_razeni(z.get('title', ''))

    def polozka(self, k):
        """Úseky textu [(text, kurzíva)]."""
        z = {a: re.sub(r'\s+', ' ', b).strip() for a, b in self.zdroje[k].items()}
        w, g, typ, r = self.w, z.get, z.get('bibliography-type', 'misc'), []
        rok = self._rok(z) + self.pismeno[k] * (self.rezim != 'cislo')
        vzadu = rok if self.rezim == 'cislo' else ''       # rok je buď za nakladatelem, nebo za jménem
        j, edit = self._tvurce(z)
        clanek = typ in ('article', 'journal') and bool(g('journal'))
        cast = typ in ('inbook', 'incollection', 'inproceedings', 'conference') and bool(g('booktitle'))

        def pridej(s, kurz=False):
            if s:
                if r:
                    r.append((' ', False))
                tecka = kurz and s.endswith('.') and not s.endswith('..')
                r.append((s[:-1] if tecka else s, kurz))
                if tecka:                                  # tečka za názvem už kurzívou není
                    r.append(('.', False))
        kdo = vycet(j, w['a']) + (' (ed.)' if len(j) == 1 else ' (eds.)') * edit if j else ''
        nazev = g('title') or g('booktitle') or g('identifier', '')
        if kdo:
            pridej(veta(kdo + (', ' + rok if not vzadu else '')))
        if clanek or cast:                                 # kurzívou je časopis nebo sborník, ne článek
            pridej(veta(nazev + (', ' + rok if not vzadu and not kdo else '')))
            if cast:
                ed = jmena(g('editor'))
                pridej('In:')
                if ed:
                    pridej(vycet(ed, w['a']) + (' (ed.).' if len(ed) == 1 else ' (eds.).'))
            pridej(veta(g('journal') if clanek else g('booktitle')), True)
        elif vzadu or kdo:
            pridej(veta(nazev), True)
        else:
            pridej(nazev, True)
            r.append((', ' + veta(rok), False))
        if g('url'):
            pridej('Online.')
        if g('edition'):
            v = g('edition')
            pridej(veta(w['vyd'] % (poradi_en(int(v)) if self.jazyk == 'en' else v) if re.match(r'\d+$', v) else v))
        if clanek:
            cislo = g('volume', '') + ('(%s)' % g('number') if g('volume') and g('number') else w['c'] % g('number') if g('number') else '')
            pridej(veta(', '.join(x for x in (vzadu, cislo, self._strany(g('pages'))) if x)))
        else:
            if typ in ('mastersthesis', 'phdthesis'):
                skola = g('school') or g('institution') or g('publisher') or ''
                pridej(veta(', '.join(x for x in (g('address'), vzadu) if x)))
                pridej(veta(g('report-type') or w[typ]))
                pridej(veta(skola))
            else:
                if g('report-type') or typ == 'techreport' and g('number'):
                    pridej(veta(' '.join(x for x in (g('report-type'), w['c'] % g('number') if g('number') else '') if x)))
                kde = ': '.join(x for x in (g('address'), g('publisher') or g('institution') or g('howpublished') or
                                            (g('organizations') if kdo.casefold() != g('organizations', '').casefold() else '')) if x)
                kap = w['kap'] % g('chapter') if g('chapter') else ''
                pridej(veta(', '.join(x for x in (kde, vzadu, kap, self._strany(g('pages')) if cast or kap or typ == 'inbook' else '') if x)))
            if g('series') or g('volume'):
                pridej(veta(', '.join(x for x in (g('series'), g('volume')) if x)))
        if g('note'):
            pridej(veta(g('note')))
        if g('isbn'):
            c = g('isbn')
            pridej(veta(c if re.match('IS[BS]N', c, re.I) else ('ISSN ' if re.match(r'\d{4}-?\d{3}[\dxX]$', c) else 'ISBN ') + c))
        if g('url'):
            dat = re.match(r'\d{4}-\d\d-\d\d$|\d{1,2}\.\s?\d{1,2}\.\s?\d{4}$', g('custom1', ''))
            pridej(w['z'] + g('url') + (' ' + w['cit'] % dat[0] if dat else '') + '.')
        return r

    def _strany(self, s):
        s = strany(s or '')
        return '%s\u00a0%s' % (self.w['ss' if re.search(r'[–,]', s) else 's'], s) if re.match(r'\d', s) else s

    def popis(self, k):
        """Řádek do nabídky ve formuláři."""
        n = self.zdroje[k].get('title', '')
        return self.autor_rok[k] + (' – ' + n if n and not self.autor_rok[k].startswith(n) else '')


# ------------------------------------------------------------------ BibTeX

AKCENTY = {"'": '\u0301', '`': '\u0300', '^': '\u0302', '"': '\u0308', '~': '\u0303', 'v': '\u030c', 'r': '\u030a', 'c': '\u0327', 'k': '\u0328',
           'H': '\u030b', 'u': '\u0306', '.': '\u0307', '=': '\u0304'}
ZNAKY = {'ss': 'ß', 'o': 'ø', 'O': 'Ø', 'l': 'ł', 'L': 'Ł', 'ae': 'æ', 'AE': 'Æ', 'oe': 'œ', 'OE': 'Œ', 'aa': 'å', 'AA': 'Å', 'i': 'i', 'j': 'j',
         'textendash': '–', 'textemdash': '—', 'ldots': '…', 'dots': '…', 'textquoteright': '’', 'textbackslash': '\\', 'textasciitilde': '\x01', 'LaTeX': 'LaTeX', 'TeX': 'TeX', 'BibTeX': 'BibTeX', 'LaTeXe': 'LaTeX 2e'}


def z_latexu(s):
    """Text pole .bib bez značek LaTeXu: \\v{c} -> č, {NATO} -> NATO."""
    s = re.sub(r'\\url\s*\{([^{}]*)\}', r'\1', s)

    def akcent(m):
        p = m[2] or m[3]
        return unicodedata.normalize('NFC', p.replace('\\', '')[0] + AKCENTY[m[1]] + p.replace('\\', '')[1:]) if p else ''
    s = re.sub(r'''\\(['`^"~.=])\s*(?:\{\s*(\\?[^\W\d_]+)\s*\}|(\\[ij](?![a-zA-Z])|[^\W\d_]))''', akcent, s)
    s = re.sub(r'\\([vrckHu])(?:\s*\{\s*(\\?[^\W\d_]+)\s*\}|\s+(\\[ij](?![a-zA-Z])|[^\W\d_]))', akcent, s)
    s = re.sub(r'\\([a-zA-Z]+)(?:\{\}|\s+|(?![a-zA-Z]))', lambda m: ZNAKY.get(m[1], ''), s)
    s = re.sub(r'\\([&%$#_{}])', lambda m: {'{': '\x02', '}': '\x03'}.get(m[1], m[1]), s)
    s = s.replace('---', '—').replace('--', '–').replace('``', '“').replace("''", '”').replace('~', '\u00a0').replace('$', '')
    s = re.sub(r'[{}]', '', s).replace('\x02', '{').replace('\x03', '}').replace('\x01', '~').replace('\\', '')
    return re.sub(r'[ \t\r\n]+', ' ', s).strip()


def mimo_zavorky(s, vzor):
    """Rozdělí text podle vzoru, ale ne uvnitř složených závorek."""
    r, h, od, i = [], 0, 0, 0
    while i < len(s):
        h += (s[i] == '{') - (s[i] == '}')
        m = vzor.match(s, i) if h == 0 else None
        if m and m.end() > i:
            r.append(s[od:i])
            i = od = m.end()
            continue
        i += 1
    return r + [s[od:]]


def jmena_bib(s):
    """Jméno Příjmení i Příjmení, Jméno -> Příjmení, Jméno; {Organizace} zůstane celá."""
    r = []
    for x in mimo_zavorky(re.sub(r'\s+', ' ', s).strip(), re.compile(r' and ', re.I)):
        x = x.strip()
        if x.lower() == 'others':
            r.append('et al.')
        elif re.match(r'\{[^{}]*\}$', x) and not re.match(r'\{\\', x):
            r.append(z_latexu(x).replace(';', ',').replace(',', ''))
        else:
            c = [z_latexu(y) for y in mimo_zavorky(x, re.compile(','))]
            if len(c) > 1:
                r.append('%s, %s' % (c[0] + (' ' + c[1] if len(c) > 2 else ''), c[-1]))
            else:
                sl = [z_latexu(y) for y in mimo_zavorky(x, re.compile(' +')) if y]
                n = next((i for i, y in enumerate(sl[1:-1], 1) if y[:1].islower()), len(sl) - 1)     # van, von, de
                r.append('%s, %s' % (' '.join(sl[n:]), ' '.join(sl[:n])) if len(sl) > 1 else ''.join(sl))
    return '; '.join(x for x in r if x)


TYPY_BIB = {'online': 'www', 'electronic': 'www', 'webpage': 'www', 'thesis': 'mastersthesis', 'report': 'techreport', 'collection': 'proceedings',
            'mvbook': 'book', 'mvcollection': 'proceedings', 'inreference': 'incollection', 'reference': 'book', 'periodical': 'journal',
            'bookinbook': 'inbook', 'suppbook': 'inbook', 'mvproceedings': 'proceedings', 'standard': 'misc'}
POLE_BIB = (('title', ('title',)), ('publisher', ('publisher',)), ('address', ('address', 'location')), ('booktitle', ('booktitle', 'maintitle')),
            ('chapter', ('chapter',)), ('edition', ('edition',)), ('howpublished', ('howpublished',)), ('institution', ('institution',)),
            ('journal', ('journaltitle', 'journal')), ('month', ('month',)), ('note', ('note',)), ('number', ('number', 'issue')),
            ('organizations', ('organization',)), ('pages', ('pages',)), ('school', ('school', 'institution')), ('series', ('series',)),
            ('report-type', ('type',)), ('volume', ('volume',)), ('isbn', ('isbn', 'issn')), ('custom1', ('urldate',)))
MESICE = {m: str(i) for i, m in enumerate('jan feb mar apr may jun jul aug sep oct nov dec'.split(), 1)}


def nacti_bib(t):
    """Obsah souboru .bib -> zdroje. Záznam, který nejde přečíst, se přeskočí."""
    zkratky, r, i = dict(MESICE), [], 0
    while True:
        m = re.compile(r'@\s*(\w+)\s*([{(])').search(t, i)
        if not m:
            return r
        druh, j, h = m[1].lower(), m.end(), 1
        while j < len(t) and h:                            # konec záznamu
            if t[j] == '\\':
                j += 1
            elif t[j] in '{':
                h += 1
            elif t[j] == '}' or m[2] == '(' and t[j] == ')' and h == 1:
                h -= 1
            j += 1
        telo, i = t[m.end():j - 1], j
        if h:                                              # neuzavřený záznam nesmí spolknout další
            dalsi = re.compile(r'\n\s*@\s*\w+\s*[{(]').search(t, m.end())
            if not dalsi:
                return r
            i = dalsi.start()
            continue
        if druh in ('comment', 'preamble'):
            continue
        klic = ''
        if druh != 'string':
            klic, _, telo = telo.partition(',')
        pole, p = {}, 0
        while True:
            n = re.compile(r'[\s,]*([\w-]+)\s*=\s*').match(telo, p)
            if not n:
                break
            p, hodn = n.end(), ''
            while p < len(telo):
                if telo[p] in '{"':
                    konec, k, h = telo[p], p + 1, 0
                    while k < len(telo):
                        if telo[k] == '\\':
                            k += 2
                            continue
                        if h == 0 and telo[k] == ('}' if konec == '{' else '"'):
                            break
                        h += (telo[k] == '{') - (telo[k] == '}')
                        k += 1
                    hodn += telo[p + 1:k]
                    p = k + 1
                else:
                    s = re.compile(r'[^\s,#]+').match(telo, p)
                    if not s:
                        break
                    hodn += s[0] if s[0].isdigit() else zkratky.get(s[0].lower(), s[0])
                    p = s.end()
                s = re.compile(r'\s*#\s*').match(telo, p)
                if not s:
                    break
                p = s.end()
            pole.setdefault(n[1].lower(), hodn)
        if druh == 'string':
            zkratky.update(pole)
            continue
        z = {'identifier': klic.strip(), 'bibliography-type': TYPY_BIB.get(druh, druh if druh in TYPY else 'misc')}
        for co in ('author', 'editor'):
            if pole.get(co, '').strip():
                z[co] = jmena_bib(pole[co])
        for co, odkud in POLE_BIB:
            h = next((z_latexu(pole[x]) for x in odkud if pole.get(x, '').strip()), '')
            if h:
                z[co] = h
        if pole.get('subtitle', '').strip():
            z['title'] = z.get('title', '') + ': ' + z_latexu(pole['subtitle'])
        rok = re.search(r'\d{4}', pole.get('year', '') or pole.get('date', ''))
        if rok or pole.get('year'):
            z['year'] = rok[0] if rok else z_latexu(pole['year'])
        if druh == 'thesis' and re.search('ph|dis|dok|doc', z.get('report-type', ''), re.I):
            z['bibliography-type'] = 'phdthesis'
        if z.get('report-type', '').lower() in ('phdthesis', 'mathesis', 'mastersthesis', 'techreport', 'resreport', 'candthesis'):
            del z['report-type']                           # klíčová slova biblatexu, ne název
        url, doi = pole.get('url', ''), re.sub(r'^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)', '', z_latexu(pole.get('doi', '')), flags=re.I)
        url = z_latexu(re.sub(r'~', r'\\textasciitilde{}', url))
        if doi or url:
            z['url'] = 'https://doi.org/' + doi if doi else url
        if 'pages' in z:
            z['pages'] = strany(z['pages'])
        if z['identifier'] or z.get('title'):
            r.append(z)


def soubor_bib(cesta):
    with open(str(cesta), 'rb') as f:
        d = f.read()
    try:
        return nacti_bib(d.decode('utf-8-sig'))
    except UnicodeDecodeError:
        return nacti_bib(d.decode('cp1250', 'replace'))


# ------------------------------------------------------------------ dokument

def zdroj_ze_znacky(e):
    return {p: e.get(TEXT + p) for p in POLE if e.get(TEXT + p)}


def citace_v_textu(telo):
    """Značky citací v pořadí, v jakém je Writer čísluje; smazaný text ve sledovaných změnách se nepočítá."""
    r = []

    def jdi(e):
        for x in e:
            if x.tag == TEXT + 'bibliography-mark':
                r.append(x)
            elif x.tag != TEXT + 'tracked-changes':
                jdi(x)
    jdi(telo)
    return r


def oddil(telo):
    return next((x for x in telo.iter(TEXT + 'section') if (x.get(TEXT + 'name') or '').startswith(ODDIL)), None)


def nastaveni_dokumentu(styles):
    """Jak Writer citace ukazuje: 'cislo', nebo 'autor'."""
    k = next(styles.iter(TEXT + 'bibliography-configuration'), None)
    return 'cislo' if k is not None and k.get(TEXT + 'numbered-entries') == 'true' else 'autor'


STRANA = re.compile(r',[ \u00a0](s|str|p|pp)\.[ \u00a0]?(\d+(?:[–-]\d+)?)(?![\w])')


def prepis(content, styles, volba, jazyk):
    """Před převodem do PDF nahradí citace odkazy a sestaví seznam literatury. Zbytek převodu o citacích neví.
    volba: dokument, cislo, autor. Vrátí (počet citací, je v dokumentu seznam), nebo None, když se nic neměnilo."""
    telo = content.find('.//{urn:oasis:names:tc:opendocument:xmlns:office:1.0}text')
    zn = citace_v_textu(telo)
    if not zn:
        return None
    sez, vlastni = oddil(telo), next(telo.iter(TEXT + 'bibliography'), None)
    rezim = nastaveni_dokumentu(styles) if volba == 'dokument' else volba
    if volba == 'dokument' and sez is None and (vlastni is not None or rezim != 'cislo'):
        return None                                        # citace a seznam Writeru zůstanou, jak jsou
    S = Seznam([zdroj_ze_znacky(x) for x in zn], rezim, jazyk)
    cil = sez if sez is not None else vlastni
    kotvy = {k: 'wriset-cit-%d' % i for i, k in enumerate(S.zdroje, 1)}
    zac, kon, odd = ('[', ']', ', ') if rezim == 'cislo' else ('(', ')', '; ')
    rodice = {}
    for p in telo.iter():
        if any(x.tag == TEXT + 'bibliography-mark' for x in p):
            rodice[p] = True
    platne = set(zn)
    for p in rodice:
        deti, i = list(p), 0
        while i < len(deti):
            if deti[i] not in platne:
                i += 1
                continue
            sk = [deti[i]]                                 # citace těsně za sebou patří do jedné závorky
            while not sk[-1].tail and i + len(sk) < len(deti) and deti[i + len(sk)] in platne:
                sk.append(deti[i + len(sk)])
            za = sk[-1].tail or ''
            m = STRANA.match(za)
            strana = ', %s.\u00a0%s' % (m[1], strany(m[2])) if m else ''
            kde = list(p).index(sk[0])
            if kde:
                p[kde - 1].tail = (p[kde - 1].tail or '') + zac
            else:
                p.text = (p.text or '') + zac
            for n, x in enumerate(sk):
                k = x.get(TEXT + 'identifier', '')
                a = ET.Element(TEXT + 'a', {XLINK + 'href': '#' + kotvy[k]}) if cil is not None else ET.Element(TEXT + 'span')
                a.text = S.znacka[k]
                a.tail = odd if n + 1 < len(sk) else strana + kon + za[m.end() if m else 0:]
                p.remove(x)
                p.insert(kde + n, a)
            i += len(sk)
    if cil is not None:
        sestav(content, cil, S, kotvy)
    return len(zn), cil is not None


def sestav(content, cil, S, kotvy):
    """Nahradí odstavce seznamu novými ve stejném stylu."""
    telo = cil if cil.tag == TEXT + 'section' else cil.find(TEXT + 'index-body')
    if telo is None:
        telo = ET.SubElement(cil, TEXT + 'index-body')
    stare = [x for x in telo if x.tag == TEXT + 'p']
    styl = next((x.get(TEXT + 'style-name') for x in stare if x.get(TEXT + 'style-name')), 'Standard')
    for x in stare:
        telo.remove(x)
    auto = content.find('{urn:oasis:names:tc:opendocument:xmlns:office:1.0}automatic-styles')
    if auto is None:
        auto = ET.Element('{urn:oasis:names:tc:opendocument:xmlns:office:1.0}automatic-styles')
        content.insert(0, auto)
    kurz = ET.SubElement(auto, STYLE + 'style', {STYLE + 'name': 'WriSetKurziva', STYLE + 'family': 'text'})
    ET.SubElement(kurz, STYLE + 'text-properties', {FO + 'font-style': 'italic'})
    for k in S.poradi:
        p = ET.SubElement(telo, TEXT + 'p', {TEXT + 'style-name': styl})
        posl = ET.SubElement(p, TEXT + 'bookmark', {TEXT + 'name': kotvy[k]})
        if S.rezim == 'cislo':
            posl.tail = '[%s]' % S.znacka[k]
            posl = ET.SubElement(p, TEXT + 'tab')
        for t, kurziva in S.polozka(k):
            if kurziva:
                posl = ET.SubElement(p, TEXT + 'span', {TEXT + 'style-name': 'WriSetKurziva'})
                posl.text = t
                continue
            for cast in re.split(r'(https?://\S+?(?=\.?(?:\s|$)))', t):
                if cast.startswith('http'):
                    posl = ET.SubElement(p, TEXT + 'a', {XLINK + 'href': cast})
                    posl.text = cast
                else:
                    posl.tail = (posl.tail or '') + re.sub(r'(?<=\d)-(?=\d)', '\u2011', cast)     # ISBN a datum se nedělí


def jazyk_dokumentu(styles):
    for x in styles.iter(STYLE + 'default-style'):
        if x.get(STYLE + 'family') == 'paragraph':
            for v in x.iter(STYLE + 'text-properties'):
                return v.get(FO + 'language') or ''
    return ''


# ------------------------------------------------------------------ spojení s makrem

def zapis_zaznam(z):
    return '\n'.join('%s=%s' % (k, re.sub(r'\s+', ' ', h)) for k, h in z.items() if h) + '\n'


def nacti_zaznam(t):
    return {k: h for k, _, h in (r.partition('=') for r in t.splitlines()) if h.strip()}


def prikaz(co, vstup, vychozi):
    """dokument: zdroje v dokumentu; bib: zdroje ze souboru; seznam: hotové položky. Záznamy odděluje prázdný řádek."""
    r = vstup.splitlines()
    if co == 'bib':
        zdroje = soubor_bib(r[0])
        S = Seznam(zdroje, 'autor', vychozi)
        return '\n'.join(zapis_zaznam(dict(z, popis=S.popis(z['identifier']))) for z in S.zdroje.values())
    with zipfile.ZipFile(r[0]) as f:
        content, styles = (ET.fromstring(f.read(x)) for x in ('content.xml', 'styles.xml'))
    zn = [zdroj_ze_znacky(x) for x in citace_v_textu(content)]
    jaz = jazyk_dokumentu(styles)
    S = Seznam(zn, r[1] if len(r) > 1 and r[1] in ('cislo', 'autor') else 'cislo', vychozi if jaz in ('', 'none', 'zxx') else jaz)
    if co == 'dokument':
        return '\n'.join(zapis_zaznam(dict(z, popis=S.popis(k))) for k, z in S.zdroje.items())
    return '\n'.join(zapis_zaznam({'identifier': k, 'novy': S.autor_rok[k], 'cislo': S.znacka[k] if S.rezim == 'cislo' else '', 'polozka': ''.join(
        '{i}%s{/i}' % t if kurz else t for t, kurz in S.polozka(k))}) for k in S.poradi)
