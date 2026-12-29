-- WriSet: tabulky, rámečky a kontrola hotových stran. Načítá se z dokument.tex.
-- Copyright (C) 2026 mirajh
-- SPDX-License-Identifier: GPL-3.0-or-later
sazba = {}
local S = sazba
local HL, VL, RULE, GLUE, KERN, GLYPH, DISC, PEN, MATH =
  node.id('hlist'), node.id('vlist'), node.id('rule'), node.id('glue'), node.id('kern'),
  node.id('glyph'), node.id('disc'), node.id('penalty'), node.id('math')
local MM, BP = 186467.98, 65781.76            -- velikost milimetru a bodu PDF v jednotkách TeXu

-- ---------------------------------------------------------------- kreslení
local function rgb(c)
  return string.format('%.3f %.3f %.3f', tonumber(c:sub(1, 2), 16) / 255, tonumber(c:sub(3, 4), 16) / 255,
    tonumber(c:sub(5, 6), 16) / 255)
end

local function plocha(o, x, y, w, h, c)       -- levý dolní roh, rozměry
  if c and w > 0 and h > 0 then
    o[#o + 1] = string.format('%s rg %.3f %.3f %.3f %.3f re f', rgb(c), x / BP, y / BP, w / BP, h / BP)
  end
end

local cara
function cara(o, x1, y1, x2, y2, l)     -- l = {tloušťka v bodech, barva, druh}
  local w, c, d = l[1] * 65536, l[2], l[3]
  local svisla = x1 == x2
  if l[4] then                                -- dvě různé čáry sousedních buněk vedle sebe
    local b = (w + l[4][1] * 65536) / 2     -- první je na hranici, druhá těsně za ní
    local jedna = {l[1], l[2], l[3]}
    if svisla then cara(o, x1, y1, x2, y2, jedna); cara(o, x1 + b, y1, x2 + b, y2, l[4])
    else cara(o, x1, y1, x2, y2, jedna); cara(o, x1, y1 - b, x2, y2 - b, l[4]) end
    return
  end
  if d == 'dashed' or d == 'dotted' then
    local b = w / BP
    o[#o + 1] = string.format('q %s RG %.3f w %s %.3f %.3f m %.3f %.3f l S Q', rgb(c), b,
      d == 'dashed' and string.format('[%.2f %.2f] 0 d', math.max(3 * b, 2), math.max(2 * b, 1.5))
        or string.format('1 J [0 %.2f] 0 d', math.max(2 * b, 1.2)), x1 / BP, y1 / BP, x2 / BP, y2 / BP)
    return
  end
  local kusy = d == 'double' and w >= 65536 and {{-w / 2, w / 3}, {w / 6, w / 3}} or {{-w / 2, w}}
  for _, k in ipairs(kusy) do
    if svisla then plocha(o, x1 + k[1], math.min(y1, y2), k[2], math.abs(y2 - y1), c)
    else plocha(o, math.min(x1, x2), y1 + k[1], math.abs(x2 - x1), k[2], c) end
  end
end

local function literal(o)
  if #o == 0 then return nil end
  local n = node.new('whatsit', node.subtype('pdf_literal'))
  n.mode, n.data = 0, 'q ' .. table.concat(o, ' ') .. ' Q'
  return n
end

local function krabicka(druh, hlava, w, h, d)
  local b = node.new(druh)
  b.head, b.width, b.height, b.depth = hlava, w, h, d
  b.dir = 'TLT'
  return b
end

local function pripoj(zac, kon, n)
  if not n then return zac, kon end
  if not zac then return n, n end
  kon.next, n.prev = n, kon
  return zac, n
end

-- rámeček kolem hotového obsahu: okraje a čáry v pořadí nahoře, vpravo, dole, vlevo
function S.krabice(z)
  local b = node.copy(tex.box[S.b])
  local t = function(i) return z.cary[i] and z.cary[i][1] * 65536 or 0 end
  local p = {}
  for i = 1, 4 do p[i] = z.okraj[i] * MM + t(i) end
  local w, h, d = b.width + p[2] + p[4], b.height + p[1], b.depth + p[3]
  local o = {}
  plocha(o, 0, -d, w, h + d, z.pozadi)
  if z.cary[1] then cara(o, 0, h - t(1) / 2, w, h - t(1) / 2, z.cary[1]) end
  if z.cary[3] then cara(o, 0, -d + t(3) / 2, w, -d + t(3) / 2, z.cary[3]) end
  if z.cary[4] then cara(o, t(4) / 2, -d, t(4) / 2, h, z.cary[4]) end
  if z.cary[2] then cara(o, w - t(2) / 2, -d, w - t(2) / 2, h, z.cary[2]) end
  local zac, kon = pripoj(nil, nil, literal(o))
  local k = node.new(KERN); k.kern = p[4]
  zac, kon = pripoj(zac, kon, k)
  zac, kon = pripoj(zac, kon, b)
  tex.box[S.b] = krabicka(HL, zac, w, h, d)
end

-- ---------------------------------------------------------------- poznámky pod čarou z míst, kde by se ztratily
S.sber = {{}}
function S.poznamka(n) table.insert(S.sber[#S.sber], n) end
local function vypis(s)
  for _, n in ipairs(s) do tex.sprint('\\sazbavypis{' .. n .. '}') end
end
function S.vypis_poznamky()
  vypis(S.sber[#S.sber]); S.sber[#S.sber] = {}
end

-- ---------------------------------------------------------------- tabulky
S.tab = {}
function S.tabulka(t)
  t.x = {[0] = 0}
  for i, w in ipairs(t.sloupce) do t.x[i] = t.x[i - 1] + w * MM end
  t.lh = t.lh * 65536
  t.asc, t.des = t.lh * 0.7, t.lh * 0.3
  t.pozn = {}
  table.insert(S.tab, t)
end
function S.bunka_zac() table.insert(S.sber, {}) end
function S.bunka_kon(i)
  local t = S.tab[#S.tab]
  local b, s = t.bunky[i], table.remove(S.sber)
  b.box = node.copy(tex.box[S.b])
  t.pozn[b.r] = t.pozn[b.r] or {}
  for _, n in ipairs(s) do table.insert(t.pozn[b.r], n) end
end

local function rozmery(t, box)                -- horní a dolní doplněk, aby řádky sousedních buněk seděly
  local n, nah = box.head, 0
  while n and n.id ~= HL and n.id ~= VL and n.id ~= RULE do n = n.next end
  if not n then return t.asc, t.des, true end
  if n.id == HL and n.height < t.asc then nah = t.asc - n.height end
  return nah, math.max(t.des - box.depth, 0), false
end

local function vyska(t, c)                    -- potřebná výška části buňky
  local nah, dol = rozmery(t, c.box)
  return c.pt + c.pb + nah + dol + c.box.height + c.box.depth
end

local function sila(l) return l and (l[1] + (l[4] and l[4][1] or 0)) * 65536 or 0 end
local function klic(l) return l and l[1] .. l[2] .. l[3] .. (l[4] and l[4][1] .. l[4][2] .. l[4][3] or '') or '' end

-- jeden řádek nebo jeho část jako hotový obdélník; casti = obsah buněk, V = výška
local function kresli(t, r, casti, V, zacatek, konec, pod)
  local n, o = #t.sloupce, {}
  local W = t.x[n]
  for c = 1, n do                             -- pozadí
    local b = t.mriz[r][c]
    local cb = b and t.bunky[b]
    local barva = cb and cb.pozadi or t.pozadi
    if barva and not (cb and cb.rs > 1 and not t.deleni and cb.r ~= r) then
      local v = V
      if cb and cb.rs > 1 and not t.deleni then
        v = 0
        for k = r, r + cb.rs - 1 do v = v + t.H[k] end
      end
      local dal = t.mriz[r + 1] and t.mriz[r + 1][c]
      dal = dal and (t.bunky[dal].pozadi or t.pozadi)
      local pr = (not konec or dal == barva) and 0.2 * BP or 0      -- bez světlé škvíry mezi řádky
      local vedle = c < n and t.mriz[r][c + 1]
      vedle = vedle and (t.bunky[vedle].pozadi or t.pozadi)
      plocha(o, t.x[c - 1], V - v - pr, t.x[c] - t.x[c - 1] + (vedle == barva and 0.2 * BP or 0), v + pr, barva)
    end
  end
  local function vodorovne(i, y)
    local c = 1
    while c <= n do
      local l, k = t.vod[i][c], c
      if l then
        while k < n and t.vod[i][k + 1] and klic(t.vod[i][k + 1]) == klic(l) do k = k + 1 end
        local sv = function(j)
          return math.max(sila(t.svis[i] and t.svis[i][j + 1]), sila(t.svis[i + 1] and t.svis[i + 1][j + 1])) / 2
        end
        cara(o, t.x[c - 1] - sv(c - 1), y, t.x[k] + sv(k), y, l)
      end
      c = k + 1
    end
  end
  for j = 0, n do
    local l = t.svis[r][j + 1]
    if l then cara(o, t.x[j], 0, t.x[j], V, l) end
  end
  if zacatek then vodorovne(r - 1, V) end
  if konec then vodorovne(r, 0) end
  local zac, kon = pripoj(nil, nil, literal(o))
  local x = 0
  for _, c in ipairs(casti) do
    local cil = t.x[c.c - 1] + c.pl
    local k = node.new(KERN); k.kern = math.floor(cil - x)
    zac, kon = pripoj(zac, kon, k)
    local nah = rozmery(t, c.box)
    local misto = c.V or V
    local volno = misto - vyska(t, c)
    local posun = (c.va == 'm' and volno / 2 or c.va == 'b' and volno or 0)
    if posun < 0 then posun = 0 end
    c.box.shift = -math.floor(V - c.pt - nah - posun - c.box.height)
    zac, kon = pripoj(zac, kon, c.box)
    x = cil + c.box.width
  end
  local b = krabicka(HL, zac, math.floor(W), math.floor(V), 0)
  return b
end

local function odkroj(c, v)                   -- odřízne z obsahu buňky tolik řádků, kolik se vejde do výšky v
  local w = c.box.width
  tex.box[S.b] = c.box
  local h = tex.splitbox(S.b, math.max(math.floor(v), 1), 'exactly')
  local zb = tex.box[S.b]
  c.box = zb and node.copy(zb) or nil
  tex.box[S.b] = nil
  if h then
    local hl = h.head
    h.head = nil
    node.free(h)
    h = node.vpack(hl)
    h.width = w
  end
  if c.box then c.box.width = w end
  return h
end

-- spočítá výšky; vrátí hotové řádky {box, drzet, poznámky, hlavička}
function S.hotovo(rezim, sloupcu)
  local t = table.remove(S.tab)
  local R, n = #t.radky, #t.sloupce
  local pul = function(r, c, cs)              -- poloviny vodorovných čar patří do výšky řádku
    local m = 0
    for k = c, c + cs - 1 do m = math.max(m, sila(t.vod[r][k])) end
    return m / 2
  end
  t.H = {}
  for r = 1, R do t.H[r] = math.max(t.radky[r].min * MM, t.lh) end
  for _, b in ipairs(t.bunky) do
    b.pt = b.okraj[1] * MM + pul(b.r - 1, b.c, b.cs)
    b.pb = b.okraj[3] * MM + pul(b.r + b.rs - 1, b.c, b.cs)
    b.pl = b.okraj[4] * MM
  end
  for rs = 1, R do
    for _, b in ipairs(t.bunky) do
      if b.rs == rs then
        local s = 0
        for r = b.r, b.r + rs - 1 do s = s + t.H[r] end
        local v = vyska(t, b)
        if v > s then t.H[b.r + rs - 1] = t.H[b.r + rs - 1] + v - s end
      end
    end
  end
  local celk = 0
  for r = 1, R do celk = celk + t.H[r] end
  local strana = tex.dimen['textheight']
  local dlouha = rezim == 'o' and sloupcu < 2 and (not t.cela or celk > strana * 0.97)
  local volne = not dlouha and (rezim == "v" and celk > strana * 0.25 or sloupcu > 1 and celk > strana * 0.5)

  -- hlavička vyšší než třetina strany se neopakuje
  local hl = 0
  for r = 1, t.hlav do hl = hl + t.H[r] end
  if hl > strana / 3 then t.hlav, hl = 0, 0 end
  local mez = strana - hl - 2 * t.lh

  -- skupiny řádků, které patří k sobě; když se nevejdou na stranu, smí se rozdělit
  local drz = {}
  for r = 1, R do drz[r] = t.radky[r].drz end
  for _, b in ipairs(t.bunky) do
    for r = b.r, b.r + b.rs - 2 do drz[r] = 2 end
  end
  t.deleni = false
  if dlouha or volne then
    local a = t.hlav + 1
    while a <= R do
      local e, s = a, t.H[a]
      while e < R and drz[e] > 0 do e = e + 1; s = s + t.H[e] end
      if s > mez * 0.8 then
        for r = a, e do
          if drz[r] == 2 then t.deleni = true end
          drz[r] = 0
        end
      end
      a = e + 1
    end
  end

  local casti = {}
  for r = 1, R do casti[r] = {} end
  tex.splitmaxdepth = math.floor(t.des)
  local sts = node.new(node.id('glue_spec') or 'glue'); sts.width = math.floor(t.asc)
  tex.splittopskip = sts
  local nove = {}
  for _, b in ipairs(t.bunky) do
    local c = {box = b.box, c = b.c, cs = b.cs, r = b.r, pt = b.pt, pb = b.pb, pl = b.pl, va = b.va}
    if b.rs > 1 and not t.deleni then
      c.V = 0
      for r = b.r, b.r + b.rs - 1 do c.V = c.V + t.H[r] end
    end
    if b.rs > 1 and t.deleni then nove[#nove + 1] = {b, c} else table.insert(casti[b.r], c) end
  end
  if t.deleni then                            -- obsah sloučené buňky rozdělit do jejích řádků
    for r = 1, R do
      t.H[r] = math.max(t.radky[r].min * MM, t.lh)
      for _, c in ipairs(casti[r]) do t.H[r] = math.max(t.H[r], vyska(t, c)) end
    end
    for _, x in ipairs(nove) do
      local b, c = x[1], x[2]
      for r = b.r, b.r + b.rs - 1 do
        if not c.box then break end
        local posl = r == b.r + b.rs - 1
        local d = {c = c.c, cs = c.cs, pt = r == b.r and c.pt or 0, pb = posl and c.pb or 0, pl = c.pl, va = 't'}
        if posl then d.box = c.box; c.box = nil
        else d.box = odkroj(c, t.H[r] - d.pt - t.des) end
        if d.box then
          table.insert(casti[r], d)
          t.H[r] = math.max(t.H[r], vyska(t, d))
        end
      end
    end
  end

  local rady = {}
  for r = 1, R do
    table.sort(casti[r], function(a, b) return a.c < b.c end)
    if (dlouha or volne) and t.H[r] > mez * 0.6 and r > t.hlav then
      -- řádek vyšší než strana: vysází se po částech, mezi kterými se smí zalomit
      local kus, prvni = 4 * t.lh, true
      while true do
        local ted, V, zbyva = {}, 0, false
        for _, c in ipairs(casti[r]) do
          if c.box then
            local d = {c = c.c, cs = c.cs, pt = prvni and c.pt or 0, pb = 0, pl = c.pl, va = 't'}
            if c.box.height + c.box.depth <= kus then d.box = c.box; c.box = nil
            else d.box = odkroj(c, kus - t.lh + t.asc + 6554) end
            if c.box then zbyva = true else d.pb = c.pb end
            if d.box then ted[#ted + 1] = d; V = math.max(V, vyska(t, d)) end
          end
        end
        rady[#rady + 1] = {box = kresli(t, r, ted, V, prvni, not zbyva), drz = zbyva and 0 or drz[r],
          pozn = not zbyva and t.pozn[r] or {}}
        prvni = false
        if not zbyva then break end
      end
      if #rady > 1 then rady[#rady - 1].drz = 1 end
    else
      rady[#rady + 1] = {box = kresli(t, r, casti[r], t.H[r], true, true), drz = drz[r], pozn = t.pozn[r] or {}, hlav = r <= t.hlav}
    end
  end
  if dlouha then
    S.rady = rady
    tex.count['sazbarezim'] = 1
    return
  end
  -- celá tabulka jako jeden sloupec řádků
  local zac, kon, vys = nil, nil, 0
  for i, x in ipairs(rady) do
    zac, kon = pripoj(zac, kon, x.box)
    vys = vys + x.box.height
    if i < #rady then
      local p = node.new(PEN); p.penalty = x.drz > 0 and 10000 or 0
      zac, kon = pripoj(zac, kon, p)
    end
    for _, m in ipairs(x.pozn) do S.poznamka(m) end
  end
  tex.box[S.b] = krabicka(VL, zac, math.floor(t.x[n]), math.floor(vys), 0)
  tex.count['sazbarezim'] = volne and 2 or 0
end

function S.radky()                            -- řádky pro longtable
  local cek, hl = {}, false
  for i, x in ipairs(S.rady) do
    if hl and not x.hlav then tex.sprint('\\endhead '); hl = false end
    tex.sprint('\\sazbaradek{' .. i .. '}\\\\' .. ((x.drz > 0 or x.hlav) and '*' or ''))
    for _, m in ipairs(x.pozn) do cek[#cek + 1] = m end
    if x.hlav then hl = true
    elseif #cek > 0 then
      tex.sprint('\\noalign{'); vypis(cek); tex.sprint('}')
      cek = {}
    end
  end
  if hl then tex.sprint('\\endhead ') end
end
function S.radek(i)
  tex.box[S.b] = S.rady[i].box
  S.rady[i].box = nil
end

-- ---------------------------------------------------------------- prostrkané písmo
function S.prostrkej(hlava)                   -- za každé písmeno mezera z atributu, mezera mezi slovy se rozšíří také
  local n = hlava
  while n do
    local dalsi = n.next
    if n.id == GLYPH or n.id == GLUE or n.id == DISC then
      local m = node.has_attribute(n, S.a_pro)
      if m and m ~= 0 then
        node.unset_attribute(n, S.a_pro)      -- podruhé (v krabičce) už ne
        if n.id == GLUE then
          if n.subtype < 100 and n.subtype ~= 15 and n.width > 0 then n.width = n.width + m end
        elseif n.id == DISC then
          for _, k in ipairs{'pre', 'post', 'replace'} do
            if n[k] then n[k] = S.prostrkej(n[k]) end
          end
        else
          local k = node.new(KERN, 1); k.kern, k.attr = m, n.attr
          hlava = node.insert_after(hlava, n, k)
        end
      end
    end
    n = dalsi
  end
  return hlava
end

-- ---------------------------------------------------------------- kapitálky a příliš dlouhá slova
function S.kapitalky()                        -- má zapnuté písmo pravé kapitálky?
  local f = font.getfont(font.current())
  local v = f and f.specification and f.specification.features
  tex.sprint(v and v.normal and v.normal.smcp and '1' or '0')
end

-- slovo širší než řádek nebo buňka se smí zalomit mezi kterýmikoli písmeny, raději ale na místě dělení slov
function S.lom(hlava)
  local dost = math.min(tex.hsize, tex.dimen['linewidth']) - tex.leftskip.width - tex.rightskip.width - math.abs(tex.hangindent)
  local rada, sir, zmena, cast, nejv = {}, 0, false, 0, 0      -- nejv = nejširší část slova mezi místy dělení
  local deli = tex.hyphenpenalty < 10000
  local function konec()
    nejv = math.max(nejv, cast)
    if sir > dost and nejv > 0.85 * dost and #rada > 4 then
      for i = 3, #rada - 1 do
        local g = rada[i]
        if g.id == GLYPH and g.width > 0 and rada[i - 1].id ~= DISC then
          for k = 1, 4 do                     -- zákaz zlomu, pružná mezera, zlom, táž mezera záporně
            local n = node.new(k % 2 == 1 and PEN or GLUE)
            if k % 2 == 1 then n.penalty = k == 1 and 10000 or 3000 else n.stretch = (k == 2 and 1 or -1) * 30 * 65536 end
            n.attr = g.attr
            hlava = node.insert_before(hlava, g, n)
          end
        end
      end
      zmena = true
    end
    rada, sir, cast, nejv = {}, 0, 0, 0
  end
  for n in node.traverse(hlava) do
    local id = n.id
    if id == GLYPH then rada[#rada + 1] = n; sir = sir + n.width; cast = cast + n.width
    elseif id == KERN then sir = sir + n.kern; cast = cast + n.kern
    elseif id == DISC then
      rada[#rada + 1] = n
      if deli then nejv, cast = math.max(nejv, cast), 0 end
      if n.replace then sir = sir + node.dimensions(n.replace) end
    elseif id == GLUE or id == PEN or id == MATH or id == HL or id == VL or id == RULE then konec() end
  end
  konec()
  if zmena then tex.pretolerance = -1 end     -- zlom bez dělení slov až jako poslední možnost
  return hlava
end

-- ---------------------------------------------------------------- zvýraznění textu
local function meze_pisma(n, konec, posun)    -- jak vysoko a hluboko sahá písmo v úseku, i uvnitř krabiček
  local nah, dol = nil, nil
  local function pridej(a, b)
    if a then nah, dol = math.max(nah or a, a), math.min(dol or b, b) end
  end
  while n and n ~= konec do
    if n.id == GLYPH then
      local f = font.getfont(n.font)
      local v = f and f.size or 0
      pridej(0.9 * v - posun, -0.23 * v - posun)
    elseif n.id == HL then pridej(meze_pisma(n.head, nil, posun + n.shift)) end
    n = n.next
  end
  return nah, dol
end

function S.zvyrazni(b)                        -- pod každý souvislý úsek jedné barvy položí obdélník
  local n = b.head
  while n do
    local c = node.has_attribute(n, S.a_zv)
    if c and b.id == HL then
      local kon, posl = n.next, n
      while kon do                            -- mezera na konci řádku se nepodbarvuje
        local d = node.has_attribute(kon, S.a_zv)
        if d ~= c then break end
        if kon.id ~= GLUE and kon.id ~= PEN then posl = kon end
        kon = kon.next
      end
      kon = kon and kon.id ~= GLUE and kon or posl.next
      local w = node.dimensions(b.glue_set, b.glue_sign, b.glue_order, n, kon)
      local nah, dol = meze_pisma(n, kon, 0)
      if nah and w > 0 then
        local o = {}
        plocha(o, 0, dol, w, nah - dol, string.format('%06X', c))
        b.head = node.insert_before(b.head, n, literal(o))
      end
      n = kon
    else
      if (n.id == HL or n.id == VL) then S.zvyrazni(n) end
      n = n.next
    end
  end
end

-- ---------------------------------------------------------------- tabulátory uvnitř řádku
S.zar, S.taby = {}, {}
function S.zarazky(s, krok, zac)
  local r = {krok = krok * MM, zac = zac * MM}
  for x, d, v in s:gmatch('(%-?[%d.]+)([lcrd])([._%-]?)') do r[#r + 1] = {tonumber(x) * MM, d, v} end
  table.sort(r, function(a, b) return a[1] < b[1] end)
  S.ted = r
end
function S.tabulator(cara)                    -- číslo tabulátoru do atributu
  S.taby[#S.taby + 1] = {S.ted or {krok = 12.5 * MM, zac = 0}, cara == 1}
  tex.sprint(#S.taby)
end

local function vypln(g, z, vzor)              -- mezeru vyplní tečkami nebo čarou
  local f = vzor and font.getfont(vzor.font)
  local kod = z == '-' and 45 or 46
  if f and z == '_' then                      -- souvislá čára pod řádkem
    local r = node.new(RULE)
    r.height, r.depth, r.attr = math.floor(-0.1 * f.size), math.floor(0.145 * f.size), vzor.attr
    g.subtype, g.leader = 100, r
    return
  end
  if not f or not f.characters[kod] then return end
  local c = node.new(GLYPH)
  c.char, c.font, c.attr = kod, vzor.font, vzor.attr
  local b = node.hpack(c)
  if z == '.' then                            -- tečky s mezerou, stejně jako v obsahu
    local s = node.new(GLUE); s.width = f.size * 0.22
    c.next = s; s.prev = c
    b = node.hpack(c)
  end
  g.subtype, g.leader = z == '.' and 103 or 101, b
end

function S.tabuluj(hlava)
  local je = false
  for n in node.traverse_id(GLUE, hlava) do if node.has_attribute(n, S.a_tab) then je = true; break end end
  if not je then return hlava end
  local sirka = math.min(tex.hsize, tex.dimen['linewidth']) - tex.leftskip.width - tex.rightskip.width
  local pred, x, prvni = hlava, nil, true
  local function dalsi(n)                     -- konec úseku: tabulátor, konec řádku nebo odstavce
    while n do
      if n.id == GLUE and node.has_attribute(n, S.a_tab) or n.id == PEN and n.penalty <= -10000 then return n end
      n = n.next
    end
  end
  local function pevne(a, b)                  -- mezery před tabulátorem se nesmějí roztahovat
    while a and a ~= b do
      if a.id == GLUE and a.stretch_order == 0 then a.stretch, a.shrink = 0, 0 end
      a = a.next
    end
  end
  local n = hlava
  local g = dalsi(n)
  local vzor
  for q in node.traverse_id(GLYPH, hlava) do vzor = q; break end
  while g do
    if g.id == PEN then n, g, x, prvni = g.next, dalsi(g.next), nil, false
    else
      local t = S.taby[node.has_attribute(g, S.a_tab)]
      local z = t[1]
      x = (x or prvni and z.zac or 0) + node.dimensions(n, g)
      local po = dalsi(g.next)
      if x >= sirka then return hlava end     -- text se zalomil dřív, tabulátor zůstane mezerou
      local cil = z.zac < 0 and x < -6554 and {0, 'l', ''} or nil
      for _, m in ipairs(z) do
        if not cil and m[1] > x + 6554 then cil = m end
      end
      if not cil then
        local posl = #z > 0 and math.max(z[#z][1], 0) or 0
        cil = {(math.floor(math.max(x + 6554, posl) / z.krok) + 1) * z.krok, 'l', ''}
      end
      local seg = cil[2] == 'l' and 0 or node.dimensions(g.next, po or node.tail(hlava))
      if cil[2] == 'd' then                   -- desetinná zarážka: na místě stojí čárka
        local m = g.next
        while m and m ~= po do
          if m.id == GLYPH and (m.char == 44 or m.char == 46) then seg = node.dimensions(g.next, m); break end
          m = m.next
        end
      end
      local kam = math.min(cil[1], sirka) - (cil[2] == 'c' and seg / 2 or seg)
      if cil[2] == 'l' and cil[1] > sirka then
        if t[2] or cil[3] ~= '' then kam = sirka else return hlava end
      end
      pevne(n, g)
      g.stretch, g.shrink, g.width = 0, 0, math.floor(math.max(kam - x, 0))
      if t[2] or cil[3] ~= '' then vypln(g, t[2] and '_' or cil[3], vzor) end
      x = x + g.width
      n, g = g.next, po
    end
  end
  return hlava
end

-- ---------------------------------------------------------------- obtékané objekty, které čekají na místo
S.fronta = {}
function S.do_fronty(kde, mez)
  table.insert(S.fronta, {node.copy(tex.box[S.b]), kde, mez})
end
function S.z_fronty()
  local x = table.remove(S.fronta, 1)
  if x then
    tex.box[S.b] = x[1]
    tex.sprint('\\sazbaobdalsi{' .. x[2] .. '}{' .. x[3] .. '}')
  end
end

-- ---------------------------------------------------------------- kontrola stran
local soubor = io.open(tex.jobname .. '.glo', 'w')
function S.je(n) soubor:write('Z ' .. n .. '\n') end      -- volá se až při uložení strany do PDF

local function znak(g)
  local c = g.char
  if c < 32 or c >= 0xE000 and c < 0xF900 or c >= 0xF0000 then
    local f = font.getfont(g.font)
    local u = f and f.characters and f.characters[c] and f.characters[c].tounicode
    if type(u) == 'table' then u = u[1] end
    local s = ''
    for x in (type(u) == 'string' and u or ''):gmatch('%x%x%x%x') do s = s .. utf8.char(tonumber(x, 16)) end
    return s
  end
  return utf8.char(c)
end

local function sirka(g)                       -- microtype písmena nepatrně roztahuje a zužuje
  return g.width * (1 + (g.expansion_factor or 0) / 1000000)
end

function S.strana(hlava)
  local paW, paH = tex.pagewidth, tex.pageheight
  local pal = 4736286                                     -- 1 palec
  local d = tex.dimen
  local sudaS = S.oboustranny and tex.count['c@page'] % 2 == 0
  local lev = pal + tex.hoffset + (sudaS and d['evensidemargin'] or d['oddsidemargin'])
  local dol = pal + tex.voffset + d['topmargin'] + d['headheight'] + d['headsep'] + d['textheight']
  local pra = lev + d['textwidth']
  local nal, por = {}, {}
  local function zapis(kde, g, s)
    local id = node.has_attribute(g, S.a_id) or 0
    local k = kde .. ' ' .. id
    if not nal[k] then nal[k] = {}; por[#por + 1] = k end
    if #nal[k] < 90 then table.insert(nal[k], s) end
  end
  local posl
  local function proved(g, x, y, w, h, s)
    local kde
    if y > paH + BP or y - h < -3 * BP then kde = 'M'
    elseif x > paW - BP or x + w < BP then kde = 'X'
    elseif not node.has_attribute(g, S.a_hf) then
      if y > dol + 8 * BP then kde = 'D'
      elseif x + w > pra + 5.5 * BP then kde = 'P' end
    end
    if kde then zapis(kde, g, s and s() or '[obrázek]'); posl = {kde, g} end
  end
  local vlist
  local function hlist(b, x, y)
    for n in node.traverse(b.head) do
      local id = n.id
      if id == GLYPH then
        local w = sirka(n)
        proved(n, x, y, w, n.height, function() return znak(n) end)
        x = x + w
      elseif id == GLUE then
        if posl then zapis(posl[1], posl[2], " "); posl = nil end
        x = x + node.effective_glue(n, b)
      elseif id == KERN then x = x + n.kern
      elseif id == HL then hlist(n, x, y + n.shift); x = x + n.width
      elseif id == VL then vlist(n, x, y + n.shift - n.height); x = x + n.width
      elseif id == RULE then
        if n.subtype == 2 or n.subtype == 1 then proved(n, x, y + n.depth, n.width, 0) end
        if n.width > -1073741824 then x = x + n.width end
      elseif id == DISC then
        local z = n.replace
        while z do
          if z.id == GLYPH then
            local zz = z
            proved(z, x, y, sirka(z), z.height, function() return znak(zz) end)
            x = x + sirka(z)
          elseif z.id == KERN then x = x + z.kern end
          z = z.next
        end
      elseif id == MATH then x = x + (n.surround or 0) end
    end
  end
  function vlist(b, x, y)
    for n in node.traverse(b.head) do
      local id = n.id
      if id == HL then y = y + n.height; hlist(n, x + n.shift, y); y = y + n.depth
      elseif id == VL then vlist(n, x + n.shift, y); y = y + n.height + n.depth
      elseif id == GLUE then y = y + node.effective_glue(n, b)
      elseif id == KERN then y = y + n.kern
      elseif id == RULE and n.height > -1073741824 then
        y = y + n.height + (n.depth > -1073741824 and n.depth or 0)
      end
    end
  end
  for b in node.traverse(hlava) do
    if b.id == HL then hlist(b, pal + tex.hoffset, pal + tex.voffset + b.height)
    elseif b.id == VL then vlist(b, pal + tex.hoffset, pal + tex.voffset) end
  end
  for _, k in ipairs(por) do
    soubor:write(string.sub(k, 1, 1) .. ' ' .. tex.count['c@page'] .. ' ' .. string.sub(k, 3) .. ' ' ..
      table.concat(nal[k]):gsub('%s+', ' ') .. '\n')
  end
  return true
end

function S.zapni()
  if luatexbase.callbacktypes and luatexbase.callbacktypes['pre_shipout_filter'] then
    luatexbase.add_to_callback('pre_shipout_filter', function(h)
      local ok, e = pcall(S.strana, h)
      if not ok then soubor:write('E ' .. tostring(e) .. '\n') end
      for b in node.traverse(h) do
        if b.id == HL or b.id == VL then
          ok, e = pcall(S.zvyrazni, b)
          if not ok then soubor:write('E ' .. tostring(e) .. '\n') end
        end
      end
      return true
    end, 'wriset')
    soubor:write('A\n')
  end
  luatexbase.add_to_callback('pre_linebreak_filter', function(h)
    for _, f in ipairs{S.prostrkej, S.tabuluj, S.lom} do
      local ok, r = pcall(f, h)
      if ok and r then h = r else soubor:write('E ' .. tostring(r) .. '\n') end
    end
    return h
  end, 'wriset.lom')
  luatexbase.add_to_callback('hpack_filter', function(h)
    local ok, r = pcall(S.prostrkej, h)
    return ok and r or h
  end, 'wriset.prostrkej')
end
function S.konec() soubor:write('K\n'); soubor:flush() end
