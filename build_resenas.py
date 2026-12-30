# -*- coding: utf-8 -*-
"""Genera la pestaña Reseñas de dosparaduo: galería + página por juego.
Lee reviews_jack_raw.json (extraído de Steam) y escribe resenas/*.html, sitemap.xml.
Re-ejecutable: cuando existan reseñas de Anahí se agregan al JSON y se regenera todo."""
import json, re, unicodedata, html as htmlmod
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent   # raíz del repo; portable (PC de Jack y CI de GitHub)
OUT = ROOT / 'resenas'
OUT.mkdir(exist_ok=True)
BASE = 'https://dosparaduo.com'

CSP = ('<meta http-equiv="Content-Security-Policy" content="default-src \'self\'; '
       "script-src 'self' 'unsafe-inline' https://www.googletagmanager.com; "
       "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
       "font-src 'self' https://fonts.gstatic.com; "
       "img-src 'self' data: https:; "
       "frame-src https://www.youtube-nocookie.com https://www.youtube.com; "
       "connect-src 'self' https://www.google-analytics.com https://*.google-analytics.com https://*.analytics.google.com https://www.googletagmanager.com; "
       "form-action 'self' https://formsubmit.co; "
       'base-uri \'self\'; object-src \'none\'">')

GTAG = CSP + """
<!-- Google tag (gtag.js) + Consent Mode v2 -->
<script async src="https://www.googletagmanager.com/gtag/js?id=G-NXJ8PNJZFP"></script>
<script>
  window.dataLayer = window.dataLayer || [];
  function gtag(){dataLayer.push(arguments);}
  gtag('consent','default',{'ad_storage':'denied','ad_user_data':'denied','ad_personalization':'denied','analytics_storage':'denied','wait_for_update':500});
  gtag('js', new Date());
  gtag('config','G-NXJ8PNJZFP',{'anonymize_ip':true});
</script>
<script src="../assets/consent.js" defer></script>
<script src="../assets/analytics-events.js" defer></script>"""

SELECCION = ["Radical Rabbit Stew","Split Fiction","Borderlands 2","Blanc","We Were Here Too","We Were Here Expeditions: The FriendShip","SUPER CRAZY RHYTHM CASTLE","Stumble Guys","Screencheat","Sagrada","Pummel Party","Move or Die","Portal 2","Overcooked! All You Can Eat","METAL SLUG 3","METAL SLUG","Keep Talking and Nobody Explodes","Exploding Kittens 2","Disney Epic Mickey 2: The Power of Two","Biped","Bloons TD 6","It Takes Two","Cuphead","The Typing of The Dead: Overkill","VVVVVV","Resident Evil Requiem","The Stanley Parable: Ultra Deluxe","A Game About Digging A Hole","Bongo Cat","FUCK HITLER","Tiny Pasture","A Park Full of Cats","A Shelter Full of Cats","The Room Two","Resident Evil 3","Resident Evil 2","Ori and the Blind Forest: Definitive Edition","The Last Campfire","Ghost of Tsushima DIRECTOR'S CUT","Dofamine","Spirit City: Lofi Sessions","God of War Ragnarok","Florence","A Castle Full of Cats","A Building Full of Cats","Cats in Time","Bendy and the Dark Revival","Resident Evil Village","Sekiro: Shadows Die Twice - GOTY Edition","God of War","Marvel's Spider-Man Remastered","Resident Evil 4","Castle Crashers"]

EXTRAS = ["OBS Studio","3DMark","Banana","My Name is Mayo","My Name is Mayo 2","My Name is Mayo 3","Achievement Clicker 2018","Cookie Clicker","Duck Simulator 2","A Story About Farting"]

# ---------- patitas: la calificacion de cada uno, 1 a 5 (fuente unica: patitas.json) ----------
# Se llena desde el CSV que Jack y Anahi completan. Si un juego no tiene calificacion,
# simplemente no se muestra: nunca se inventa un numero.
try:
    PATITAS = json.loads((ROOT / 'patitas.json').read_text(encoding='utf-8'))
except FileNotFoundError:
    PATITAS = {}

def patitas_html(s):
    d = PATITAS.get(s) or {}
    filas = []
    for quien, etiqueta, clase in (('jack', 'Patitas de Jack', 'p1'), ('anahi', 'Patitas de Anah&iacute;', 'p2')):
        n = d.get(quien)
        if not isinstance(n, int) or not 1 <= n <= 5:
            continue
        huellas = ''.join(f'<span class="paw{"" if i < n else " off"}">&#128062;</span>' for i in range(5))
        filas.append(f'<div class="paw-row {clase}"><span class="paw-name">{etiqueta}</span>'
                     f'<span class="paws" role="img" aria-label="{n} de 5 patitas">{huellas}</span>'
                     f'<span class="paw-num">{n}/5</span></div>')
    if not filas:
        return ''
    return '<section class="patitas">' + ''.join(filas) + '</section>'

VIDEOS = {"move or die":"Ra5H1bkkEj4","god of war ragnarok":"PnrH_GSsT8k","resident evil 4":"EU0jZirCx6k"}
# Fechas REALES de subida a YouTube (verificadas contra la página de cada video, 8 jul 2026).
# Necesarias para el uploadDate del VideoObject (campo requerido por Google). NO inventar:
# al agregar un video a VIDEOS, agrega aquí su fecha real o el uploadDate se omite.
VIDEO_DATES = {"Ra5H1bkkEj4":"2026-02-03T03:00:44-08:00","PnrH_GSsT8k":"2026-01-18T13:07:00-08:00","EU0jZirCx6k":"2026-01-10T19:05:19-08:00"}
# Titulo + descripcion del VideoObject del HOME (@graph de index.html). Fuente UNICA: aqui.
# El home NO se edita a mano; el bloque entre <!-- AUTO:VIDEOSCHEMA --> se regenera aqui abajo.
# Al agregar un video: sumarlo a VIDEOS + VIDEO_DATES + VIDEO_META (sin las 3 piezas se omite
# del @graph, para no inventar). uploadDate va con zona horaria (date-only disparo el aviso GSC
# WNC-10030322 el 9 jul 2026: "falta zona horaria" + "valor no valido").
VIDEO_META = {
 "Ra5H1bkkEj4":{"name":"Move or Die con mi pareja: ¿Quién gana cuando todo es azar?","description":"Jugamos Move or Die en pareja: rondas de 20 segundos, caos total y la eterna pregunta de quién es el peor del equipo."},
 "PnrH_GSsT8k":{"name":"¿Juego o película? God of War Ragnarok desde la perspectiva correcta","description":"God of War Ragnarok visto desde dos perspectivas: el que juega y la que acompaña. ¿Jugarlo o verlo?"},
 "EU0jZirCx6k":{"name":"Mi pareja jugó Resident Evil 4 Remake sin experiencia: esto pasó","description":"De no saber que existía Resident Evil a enfrentarse al RE4 Remake sin experiencia previa. Esto fue lo que pasó."},
}


MESES = {'January':'ene','February':'feb','March':'mar','April':'abr','May':'may','June':'jun','July':'jul','August':'ago','September':'sep','October':'oct','November':'nov','December':'dic'}
MES_NUM = {'January':'01','February':'02','March':'03','April':'04','May':'05','June':'06','July':'07','August':'08','September':'09','October':'10','November':'11','December':'12'}

def norm(s):
    s = s.replace('™','').replace('®','').replace('’',"'")
    s = unicodedata.normalize('NFKD', s).encode('ascii','ignore').decode()
    s = s.replace("'", '')
    return re.sub(r'\s+',' ', s.lower()).strip()

def slug(s):
    s = s.replace('™','').replace('®','').replace('’',"'")
    s = unicodedata.normalize('NFKD', s).encode('ascii','ignore').decode().lower()
    return re.sub(r'-+','-', re.sub(r'[^a-z0-9]+','-', s)).strip('-')

def fecha_partes(f):
    # Steam da la fecha con el día primero ("22 December, 2025") o con el mes primero
    # ("December 22, 2025."), según desde dónde se lea (GitHub Actions recibe la segunda).
    # Solo cuenta la fecha de publicación: "Last edited ..." se ignora.
    m = re.match(r'(\d{1,2})\s+([A-Za-z]+)(?:,\s*(\d{4}))?', f or '')
    if m: d, mes, a = m.groups()
    else:
        m = re.match(r'([A-Za-z]+)\s+(\d{1,2})(?:,\s*(\d{4}))?', f or '')
        if not m: return None
        mes, d, a = m.groups()
    return (int(d), mes, a) if mes in MESES else None

def fecha_es(f):
    p = fecha_partes(f)
    if not p: return f or ''
    d, mes, a = p
    if not a:
        # Steam omite el año solo en los últimos meses: es la fecha más reciente que no
        # quede en el futuro (con un día de margen por zona horaria).
        tope = date.today() + timedelta(days=1)
        a = tope.year if (int(MES_NUM[mes]), d) <= (tope.month, tope.day) else tope.year - 1
    return f"{d} {MESES[mes]} {a}"

def fecha_orden(f):
    """(año, mes, día) para ordenar; el año que Steam omite sale igual que en fecha_es."""
    p = fecha_partes(f)
    if not p: return (0, 0, 0)
    return (int(fecha_es(f).rsplit(' ', 1)[1]), int(MES_NUM[p[1]]), p[0])

def fecha_iso(f):
    # ISO 8601 para datePublished. Si la reseña de Steam no trae año, se OMITE en vez
    # de inventarlo.
    p = fecha_partes(f)
    if not p or not p[2]: return ''
    return f"{p[2]}-{MES_NUM[p[1]]}-{p[0]:02d}"

def excerpt(h, n=155):
    t = re.sub(r'<[^>]+>',' ', h)
    t = htmlmod.unescape(re.sub(r'\s+',' ', t)).strip()
    t = des_guionar(t)
    return (t[:n].rsplit(' ',1)[0] + '…') if len(t) > n else t

# ---------- saneador de HTML (anti-XSS) ----------
# El cuerpo de las reseñas viene de Steam (HTML ya renderizado). Aunque la fuente
# son reseñas propias, NUNCA se inyecta crudo: se pasa por una allowlist de tags
# y atributos. Sin dependencias externas, solo la stdlib.
from html.parser import HTMLParser

_ALLOWED_TAGS = {
    'b','strong','i','em','u','s','strike','del','br','p','hr',
    'ul','ol','li','blockquote','pre','code','h1','h2','h3','h4',
    'span','div','a','img','table','thead','tbody','tr','td','th',
}
_ALLOWED_ATTRS = {
    'a':   {'href','title'},
    'img': {'src','alt','title'},
    'span':{'class'}, 'div':{'class'},
    'td':  {'colspan','rowspan'}, 'th':{'colspan','rowspan'},
}
_VOID = {'br','hr','img'}
_SAFE_URL = re.compile(r'^(https?:|/|\.\.?/|#|mailto:)', re.I)

class _Sanitizer(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out = []
    def _clean_attrs(self, tag, attrs):
        allowed = _ALLOWED_ATTRS.get(tag, set())
        res = []
        for k, v in attrs:
            k = (k or '').lower()
            if k not in allowed:
                continue
            v = v or ''
            # bloquea javascript:, data:text/html, vbscript:, etc.
            if k in ('href','src') and not _SAFE_URL.match(v.strip()):
                continue
            res.append((k, v))
        return res
    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if tag not in _ALLOWED_TAGS:
            return
        a = self._clean_attrs(tag, attrs)
        if tag == 'a':
            a += [('rel','nofollow noopener noreferrer'), ('target','_blank')]
        attr_str = ''.join(f' {k}="{htmlmod.escape(v, quote=True)}"' for k, v in a)
        self.out.append(f'<{tag}{attr_str}>')
    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag in _ALLOWED_TAGS and tag not in _VOID:
            self.out.append(f'</{tag}>')
    def handle_data(self, data):
        self.out.append(htmlmod.escape(data, quote=False))


# ---------- limpiador de guiones largos (regla de estilo del sitio) ----------
# El contenido crudo de Steam puede traer em/en dashes; aqui se convierten a
# puntuacion natural para que cada rebuild salga limpio sin tocar el JSON crudo.
def des_guionar(t):
    if not t:
        return t
    t = re.sub(r'(\d)\s?[\u2014\u2013]\s?(\d)', r'\1-\2', t)              # rangos: 6-7 horas
    t = re.sub(r'\s[\u2014\u2013]\s?([^\u2014\u2013<>]{2,120}?)\s?[\u2014\u2013](?=[\s,.;:!?)])',
               r' (\1)', t)                                                   # pares -> parentesis
    t = re.sub(r'(<br\s*/?>|^)\s*[\u2014\u2013]\s*', r'\1&#8226; ', t)     # dialogo/vinetas
    t = t.replace(' \u2013 ', ': ')                                           # subtitulo con en dash
    t = re.sub(r'\s*\u2014\s*', ', ', t)                                     # em dash restante
    t = t.replace('\u2013', '-')                                              # en dash restante
    return t

def sanitize_html(s):
    if not s:
        return ''
    p = _Sanitizer()
    p.feed(s)
    p.close()
    return des_guionar(''.join(p.out))

reviews = json.loads((ROOT/'reviews_jack_raw.json').read_text(encoding='utf-8'))
# Reseñas de Jack que NO se pueden publicar en Steam (juego de la biblioteca familiar): viven en
# reviews_jack_manual.json, que actualizar_resenas_steam.py no toca. Si el juego ya tiene reseña en
# Steam (mismo appid), manda la de Steam. Campo extra: "manual": true.
# Juegos que NO están en Steam (p. ej. The Legend of Zelda: Ocarina of Time, de Switch 2): entrada
# manual SIN "appid", con su "portada" (ruta dentro del sitio, proporción 460x215), su "plataforma"
# (etiqueta del buscador del índice, en lugar de STEAM) y, opcional, "sameAs" (página oficial del
# juego, verificada en vivo). Sin appid no hay enlace ni sameAs a Steam.
_man = ROOT / 'reviews_jack_manual.json'
if _man.exists():
    _have = {str(x['appid']) for x in reviews}
    for _m in json.loads(_man.read_text(encoding='utf-8')):
        if not _m.get('appid') or str(_m['appid']) not in _have:
            reviews.append(_m)
# Erratas de las reseñas (la fuente es Steam y no se toca): correcciones.json trae "de" y "a". Si Jack
# corrige el texto en Steam, el "de" ya no aparece y la corrección se salta sola.
def corrige(lista, quien):
    for c in CORRECCIONES:
        if c['quien'] != quien: continue
        for x in lista:
            if x['nombre'] == c['juego']: x['html'] = x['html'].replace(c['de'], c['a'])
_cor = ROOT / 'correcciones.json'
CORRECCIONES = json.loads(_cor.read_text(encoding='utf-8')) if _cor.exists() else []
corrige(reviews, 'jack')
for _r in reviews:
    _r['nombre'] = _r['nombre'].replace('\u2014','-').replace('\u2013','-')
idx = {norm(r['nombre']): r for r in reviews}

def portada(r, absoluta=False):
    """Carátula 460x215 de una reseña. Las de Steam salen del CDN de Steam (por appid); las de
    juegos fuera de Steam traen "portada", una ruta dentro del sitio: relativa para las páginas
    de /resenas/ y absoluta para og:image."""
    if r.get('portada'):
        ruta = r['portada'].lstrip('/')
        return f"{BASE}/{ruta}" if absoluta else f"../{ruta}"
    # portada_steam: la pone actualizar_resenas_steam.py cuando la dirección clásica da 404 (juegos nuevos)
    return r.get('portada_steam') or f"https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/{r['appid']}/header.jpg"

def buscar(nombres):
    out = []
    for n in nombres:
        r = idx.get(norm(n))
        if r: out.append(r)
        else: print('NO ENCONTRADO:', n)
    return out

# Si la propia reseña de Jack cuenta que lo jugó con Anahí, el juego es de "juntos" aunque nadie lo
# haya sumado a SELECCION: las reseñas nuevas llegan solas de Steam y salían con "Run en solitario".
NO_JUNTOS = []   # excepciones: nombres de juegos donde la menciona pero no lo jugaron juntos
_ya = {norm(n) for n in SELECCION + EXTRAS + NO_JUNTOS}
SELECCION = [r['nombre'] for r in reviews if norm(r['nombre']) not in _ya
             and re.search(r'\bmi novia\b|\banah[ií]\b', r['html'], re.I)] + SELECCION
juntos = buscar(SELECCION)
extras = buscar(EXTRAS)
_sel = {norm(n) for n in SELECCION} | {norm(n) for n in EXTRAS}
solo = [r for r in reviews if norm(r['nombre']) not in _sel]

# Cada reseña enlaza a las 4 siguientes de su mismo grupo (en círculo): así toda página recibe
# exactamente 4 enlaces internos de otras reseñas y no solo del índice y el sitemap. Antes del
# 27 oct 2026 las reseñas no se enlazaban entre sí y 140 de 168 páginas seguían sin indexar.
RELACIONADOS = {}
for _grupo, _titulo in ((juntos, 'Más juegos que jugamos <span>juntos</span>'),
                        (extras, 'Más cosas que <span>reseñamos</span>'),
                        (solo, 'Más <span>reseñas</span>')):
    for _i, _r in enumerate(_grupo):
        _otros = [_grupo[(_i + k) % len(_grupo)] for k in range(1, min(5, len(_grupo)))]
        RELACIONADOS[slug(_r['nombre'])] = (_titulo, _otros)

# Orden canónico de TODAS las páginas de reseña (juntos + extras + solo).
# Coincide con el orden en que render_page genera los slugs más abajo, y alimenta
# el ItemList (schema de colección) + el índice de búsqueda completo del index.
allpages = [(r['nombre'], slug(r['nombre'])) for r in juntos + extras + solo]

# Reseñas manuales de Anahí (Player 2). Formato de cada entrada en reviews_anahi.json:
# {"nombre": "It Takes Two", "voto": "up"|"down", "horas": "15", "fecha": "jun 2026", "html": "<p>texto...</p>"}
# horas y fecha son opcionales. El match es por nombre normalizado contra el juego de la página.
ANAHI = {}
_anahi_path = ROOT / 'reviews_anahi.json'
if _anahi_path.exists():
    _anahi = json.loads(_anahi_path.read_text(encoding='utf-8'))
    corrige(_anahi, 'anahi')
    for a in _anahi:
        ANAHI[norm(a['nombre'])] = a
print(f'Reseñas de Anahí cargadas: {len(ANAHI)}')

# ---------- descubrimiento de blogs y listas (fuente única: se leen del disco) ----------
# Así el sitemap y llms.txt nunca se desincronizan: al agregar un blog o una lista,
# el próximo rebuild los detecta solo. Antes estaban hardcodeados y ya habían driftado
# (llms.txt decía 52 juegos con 146 reales y apuntaba a /resenas/solo.html inexistente).
def _titulo_html(p):
    t = p.read_text(encoding='utf-8')
    m = re.search(r'<title>(.*?)</title>', t, re.I | re.S)
    if not m:
        return p.stem.replace('-', ' ')
    titulo = re.split(r'\s*[|·]\s*Dos para Duo', htmlmod.unescape(m.group(1)).strip())[0].strip()
    return des_guionar(titulo)

def _descubrir(carpeta):
    d = ROOT / carpeta
    if not d.exists():
        return []
    out = []
    for p in sorted(d.glob('*.html')):
        if p.name == 'index.html':
            continue
        out.append({'url': f'{BASE}/{carpeta}/{p.name}', 'titulo': _titulo_html(p)})
    return out

BLOGS = _descubrir('blog')
LISTAS = _descubrir('listas')
print(f'Blogs detectados: {len(BLOGS)} · Listas detectadas: {len(LISTAS)}')

# Qué reseñas aparecen en el ranking de alguna lista (se lee de la lista publicada, no se duplica
# el ranking aquí). Cada una lleva un enlace de vuelta a la lista: más enlaces internos = Google
# rastrea antes esas páginas (27 oct 2026).
EN_LISTA = {}
for l in LISTAS:
    _t = (ROOT / 'listas' / l['url'].rsplit('/', 1)[1]).read_text(encoding='utf-8')
    for _s, _n in re.findall(r'<article class="rank-card[^"]*" id="([^"]+)">\s*<div class="rank-num">(\d+)</div>', _t):
        EN_LISTA.setdefault(_s, (int(_n), l))
print(f'Reseñas enlazadas desde listas: {len(EN_LISTA)}')

CSS = """
@media (prefers-reduced-motion: reduce){*,*::before,*::after{animation-duration:.001ms !important;animation-iteration-count:1 !important;transition-duration:.001ms !important;scroll-behavior:auto !important}}
*{margin:0;padding:0;box-sizing:border-box}html{scroll-behavior:smooth}
body{background:var(--bg);color:var(--text);font-family:var(--body);line-height:1.6;overflow-x:hidden}
::selection{background:var(--p1);color:#fff}
.atmos{position:fixed;inset:0;pointer-events:none;z-index:0}
.atmos::before{content:"";position:absolute;inset:0;background-image:linear-gradient(rgba(var(--p2-rgb),.04) 1px,transparent 1px),linear-gradient(90deg,rgba(var(--p2-rgb),.04) 1px,transparent 1px);background-size:48px 48px;mask-image:radial-gradient(ellipse 90% 70% at 50% 0%,#000 30%,transparent 75%)}
nav{position:fixed;top:0;left:0;right:0;z-index:50;display:flex;align-items:center;justify-content:space-between;padding:14px 28px;background:rgba(11,14,26,.78);backdrop-filter:blur(12px);border-bottom:1px solid var(--line)}
.logo{display:flex;align-items:center;gap:12px;text-decoration:none}
.logo img{width:36px;height:36px;border-radius:50%;border:2px solid var(--p2)}
.logo span{font-family:var(--display);font-size:.95rem;color:var(--text)}
.nav-links{display:flex;align-items:center;gap:26px}
.nav-links a{color:var(--muted);text-decoration:none;font-family:var(--mono);font-size:.78rem;text-transform:uppercase;letter-spacing:1.5px;transition:color .2s}
.nav-links a:hover{color:var(--p2)}
.btn-yt{display:inline-flex;align-items:center;gap:8px;background:var(--p2);color:#fff !important;padding:9px 18px;border-radius:8px;font-weight:700;letter-spacing:1px;box-shadow:0 0 18px rgba(var(--p2-rgb),.45)}
main{position:relative;z-index:1;max-width:1100px;margin:0 auto;padding:120px 24px 80px}
.crumb{font-family:var(--mono);font-size:.72rem;letter-spacing:2px;text-transform:uppercase;color:var(--muted)}
.crumb a{color:var(--p2);text-decoration:none}
.ascii-wrap{position:relative;margin:10px 0 8px}
.vh{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
h1.sec{font-family:var(--display);font-size:clamp(1.8rem,5vw,3rem);text-transform:uppercase;margin:10px 0 8px}
.sub{color:var(--muted);max-width:640px;font-weight:300;margin-bottom:40px}
.sub-center{max-width:none;text-align:center}
footer{position:relative;z-index:1;border-top:1px solid var(--line);padding:40px 24px;text-align:center;background:var(--bg-2)}
footer .f-logo{font-family:var(--display);font-size:1rem;text-transform:uppercase}
footer p{color:var(--muted);font-size:.78rem;margin-top:8px;font-family:var(--mono)}
footer a{color:var(--p2);text-decoration:none}
@media(max-width:760px){.nav-links a:not(.btn-yt){display:none}}
"""

NAV = """<nav>
  <a class="logo" href="/">
    <img src="../assets/icon-512.png" width="36" height="36" alt="Logo Dos para Duo">
    <span>Dos <em style="color:var(--gold);font-style:normal">para</em> <b style="color:var(--p2)">Duo</b></span>
  </a>
  <button class="burger" type="button" aria-label="Abrir menú" aria-expanded="false">☰</button>
  <div class="nav-links">
    <a href="/#inicio">Inicio</a>
    <a href="/#videos">Videos</a>
    <a href="__HOME__resenas/">Reseñas</a>
    <a href="__HOME__listas/">Juegos para dos</a>
    <a href="__HOME__blog/">Blog</a>
    <a href="__HOME__merch.html">Merch</a>
    <a href="__HOME__apoyo.html">Apóyanos</a>
    <a href="__HOME__nosotros.html">Nosotros</a>
    <a href="__HOME__contacto.html">Contacto</a>
    <a class="btn-yt fx-btn" href="https://www.youtube.com/channel/UCgb9fFANiLW5zgiPVXBRBdw?sub_confirmation=1" target="_blank" rel="noopener"><svg class="ico" aria-hidden="true"><use href="../assets/icons.svg#youtube-logo"/></svg> Suscríbete</a>
  </div>
</nav>"""

FOOTER = """<footer>
  <div class="f-logo">Dos <em style="font-style:normal;color:var(--p1)">para</em> <b style="color:var(--p2)">Duo</b></div>
  <p>© 2026 Dos para Duo · <a href="https://www.youtube.com/channel/UCgb9fFANiLW5zgiPVXBRBdw" target="_blank" rel="noopener">YouTube</a> · <a href="__HOME__resenas/">Reseñas</a> · <a href="__HOME__apoyo.html">Apóyanos</a> · <a href="__HOME__contacto.html">Contacto</a></p>
  <div class="f-social">
    <a href="https://www.youtube.com/@DosparaDuo" target="_blank" rel="noopener" aria-label="YouTube de Dos para Duo"><svg class="ico" aria-hidden="true"><use href="../assets/icons.svg#youtube-logo"/></svg></a>
    <a href="https://www.tiktok.com/@dosparaduo" target="_blank" rel="noopener" aria-label="TikTok de Dos para Duo"><svg class="ico" aria-hidden="true"><use href="../assets/icons.svg#tiktok-logo"/></svg></a>
    <a href="https://www.reddit.com/user/Dosparaduo/" target="_blank" rel="noopener" aria-label="Reddit de Dos para Duo"><svg class="ico" aria-hidden="true"><use href="../assets/icons.svg#reddit-logo"/></svg></a>
  </div>
</footer>"""

# ---------- página individual ----------
PAGE = """<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>__TITULO__</title>
<meta name="description" content="__METADESC__">
<link rel="icon" href="../assets/favicon.svg" type="image/svg+xml">
<link rel="alternate icon" href="../assets/icon-512.png">
<link rel="apple-touch-icon" href="../assets/icon-512.png">
<link rel="manifest" href="../site.webmanifest">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:image" content="https://dosparaduo.com/assets/icon-512.png">
<link rel="preconnect" href="https://i.ytimg.com" crossorigin>
<meta property="og:title" content="Reseña: __NOMBRE__ | Dos para Duo">
<meta property="og:description" content="__METADESC__">
<meta property="og:type" content="article">
<meta property="og:image" content="__OGIMAGE__">
<link rel="canonical" href="__URL__">
<script type="application/ld+json">__SCHEMA__</script>
<script type="application/ld+json">__BREADCRUMB__</script>
__VIDEOSCHEMA__
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Bungee&family=Outfit:wght@300;400;600;800&family=Space+Mono:wght@400;700&display=swap" rel="stylesheet">
<link rel="stylesheet" href="../assets/tokens.css">
<link rel="stylesheet" href="../assets/menu.css?v=5">
<link rel="stylesheet" href="../assets/fx.css?v=8">
<script src="../assets/menu.js?v=5" defer></script>
<script src="../assets/fx.js?v=7" defer data-fx-base="../"></script>
<script src="../assets/ascii-title.js?v=1" defer></script>
<style>__CSS__
.game-head{text-align:center;margin-bottom:46px}
.game-head img{max-width:min(460px,100%);height:auto;border-radius:14px;border:1px solid var(--line);box-shadow:0 18px 50px rgba(0,0,0,.5)}
.meta-row{display:flex;gap:14px;justify-content:center;flex-wrap:wrap;margin-top:18px;font-family:var(--mono);font-size:.72rem;letter-spacing:1.5px;text-transform:uppercase;color:var(--muted)}
.meta-row .chip{border:1px solid var(--line);border-radius:6px;padding:5px 12px}
.chip.rec{color:#6cf2a8;border-color:rgba(108,242,168,.4)}
.chip.norec{color:#ff7a7a;border-color:rgba(255,122,122,.4)}
.dedos{max-width:760px;margin:-14px auto 40px;text-align:center;background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:20px 26px}
.dedos h2{font-family:var(--display);font-size:1.05rem;text-transform:uppercase;color:var(--gold);margin-bottom:8px}
.dedos p{color:#c8cdea;font-weight:300;line-height:1.6}
.dedos b{color:var(--text);font-weight:600}
.duo-cols{display:grid;grid-template-columns:1fr 1fr;gap:24px;align-items:start}
.rcard{background:var(--panel);border:1px solid var(--line);border-radius:16px;padding:30px 28px;position:relative}
.rcard::before{content:"";position:absolute;top:0;left:0;right:0;height:3px;border-radius:16px 16px 0 0}
.rcard.p1::before{background:linear-gradient(90deg,var(--p1),transparent)}
.rcard.p2::before{background:linear-gradient(90deg,var(--p2),transparent)}
.rcard .ptag{font-family:var(--mono);font-size:.65rem;letter-spacing:2.5px}
.rcard.p1 .ptag{color:var(--p1)}
.rcard.p2 .ptag{color:var(--p2)}
.rcard h2{font-family:var(--display);font-size:1.25rem;margin:8px 0 16px;text-transform:uppercase}
.rbody{color:#c8cdea;font-weight:300;font-size:.95rem}
.rbody .bb_h2{font-family:var(--display);font-size:1rem;color:var(--text);margin:14px 0 8px;text-transform:uppercase}
.rbody b{color:var(--text);font-weight:600}
.rbody u{text-decoration:none;color:var(--gold)}
.rbody img{max-width:100%}
.steam-link{display:inline-block;margin-top:18px;font-family:var(--mono);font-size:.7rem;letter-spacing:1.5px;text-transform:uppercase;color:var(--p2);text-decoration:none;border:1px solid var(--line);border-radius:6px;padding:7px 13px}
.steam-link:hover{border-color:var(--p2)}
.pending{display:flex;flex-direction:column;align-items:center;justify-content:center;min-height:220px;text-align:center;color:var(--muted);border:1.5px dashed rgba(var(--p2-rgb),.35);border-radius:12px;padding:30px;font-weight:300}
.pending .q{font-family:var(--display);font-size:2.2rem;color:rgba(var(--p2-rgb),.5);margin-bottom:10px}
.patitas{display:flex;gap:18px;justify-content:center;flex-wrap:wrap;margin-top:34px}
.paw-row{display:flex;align-items:center;gap:10px;background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:12px 18px}
.paw-row.p1{border-color:rgba(var(--p1-rgb),.45)}
.paw-row.p2{border-color:rgba(var(--p2-rgb),.45)}
.paw-name{font-family:var(--mono);font-size:.68rem;letter-spacing:1.6px;text-transform:uppercase}
.paw-row.p1 .paw-name{color:var(--p1)}
.paw-row.p2 .paw-name{color:var(--p2)}
.paws{font-size:1.05rem;letter-spacing:2px}
.paw.off{opacity:.22;filter:grayscale(1)}
.paw-num{font-family:var(--mono);font-size:.72rem;color:var(--muted)}
.video-sec{margin-top:46px;text-align:center}
.video-sec h2{font-family:var(--display);font-size:1.3rem;text-transform:uppercase;margin-bottom:18px}
.video-sec h2 span{color:var(--p1)}
.vframe{position:relative;max-width:760px;margin:0 auto;aspect-ratio:16/9;border-radius:14px;overflow:hidden;border:1px solid var(--line)}
.vframe iframe{position:absolute;inset:0;width:100%;height:100%;border:0}
.backrow{margin-top:50px;text-align:center}
.back{font-family:var(--mono);font-size:.78rem;letter-spacing:2px;text-transform:uppercase;color:var(--text);text-decoration:none;border:1px solid var(--line);border-radius:8px;padding:12px 24px}
.back:hover{border-color:var(--p1);color:var(--p1)}
.enlista{display:block;margin:28px 0 0;padding:16px 20px;border:1px solid var(--line);border-radius:12px;background:var(--panel);color:var(--text);text-decoration:none;font-weight:300}
.enlista b{color:var(--gold);font-family:var(--display);font-weight:400}
.enlista:hover{border-color:var(--gold)}
.rel-sec{margin-top:48px}
.rel-sec h2{font-family:var(--display);font-size:1.2rem;text-transform:uppercase;margin-bottom:16px}
.rel-sec h2 span{color:var(--p2)}
.rel-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:14px}
.rel-card{display:block;background:var(--panel);border:1px solid var(--line);border-radius:12px;overflow:hidden;color:var(--text);text-decoration:none;transition:border-color .2s}
.rel-card:hover{border-color:var(--p2)}
.rel-card img{width:100%;aspect-ratio:460/215;object-fit:cover;display:block}
.rel-card span{display:block;padding:10px 12px;font-size:.9rem}
@media(max-width:820px){.duo-cols{grid-template-columns:1fr}}
</style>
</head>
<body>
<div class="atmos"></div>
__NAV__
<main>
  <p class="crumb"><a href="./">← Reseñas</a> / __NOMBRE_ESC__</p>
  <div class="game-head">
    <h1 class="sec" data-scramble>__NOMBRE_ESC__</h1>
    <img src="__CAPSULE__" width="460" height="215" alt="Carátula de __NOMBRE_ESC__" onerror="this.style.display='none'">
    <div class="meta-row">
      <span class="chip __RECCLASS__">__RECTXT__</span>
      __HORASCHIP__
      <span class="chip">__FECHA__</span>
    </div>
  </div>
  __DEDOS__
  <div class="duo-cols">
    <article class="rcard p1 fx-spot" style="--spot-rgb:var(--p1-rgb)">
      <span class="ptag">▮ PLAYER 1 · ÉL</span>
      <h2>Su reseña</h2>
      <div class="rbody">__CONTENIDO__</div>
      __STEAMLINK__
    </article>
    <aside class="rcard p2 fx-spot" style="--spot-rgb:var(--p2-rgb)">
      <span class="ptag">▮ PLAYER 2 · ELLA</span>
      <h2>Su reseña</h2>
      __P2BODY__
    </aside>
  </div>
  __ENLISTA__
  __PATITAS__
  __VIDEO__
  __RELACIONADOS__
  <div class="backrow"><a class="back fx-btn" href="./">◂ Todas las reseñas</a></div>
</main>
__FOOTER__
</body>
</html>"""

VIDEO_BLOCK = """<section class="video-sec">
    <h2>Lo jugamos <span>en el canal</span></h2>
    <div class="vframe"><iframe loading="lazy" src="https://www.youtube-nocookie.com/embed/__VID__?rel=0" allow="encrypted-media; picture-in-picture" allowfullscreen title="Video de __NOMBRE_ESC__ en Dos para Duo"></iframe></div>
  </section>"""

# ---------- "¿Se juega de dos?" y título de cada ficha (22 dic 2026) ----------
# En un mes las fichas salieron 332 veces en Google con 0 clics: el título decía "Reseña en español" y la
# gente pregunta si el juego es de dos, si vale la pena y si está en español. Los datos salen de la tienda de
# Steam ("modos" en la fuente). Lo que Steam no dice NO se imprime: calla modos que sí existen.
# Steam los marca multijugador, pero ellos los jugaron de a uno (misma lista en build_listas.py)
DE_A_UNO = {norm(n) for n in ("Resident Evil 3", "Ghost of Tsushima DIRECTOR'S CUT", "The Typing of The Dead: Overkill")}
JUNTOS_N = {norm(r['nombre']) for r in juntos}
EXTRAS_N = {norm(n) for n in EXTRAS}
def _como(r):
    """(jugado juntos, misma pantalla, en línea, cooperativo) para esta ficha."""
    m, n = r.get('modos') or {}, norm(r['nombre'])
    uno = n in DE_A_UNO
    return n in JUNTOS_N, bool(m.get('local')) and not uno, bool(m.get('linea')) and not uno, bool(m.get('coop'))
def de_dos_html(r):
    m = r.get('modos') or {}
    jun, loc, lin, coop = _como(r)
    if norm(r['nombre']) in EXTRAS_N or not (jun or ((loc or lin) and m.get('coopx'))): return ''
    f = []
    if jun and (loc or lin):
        f.append('<b>Sí</b>: en la misma PC, con pantalla compartida, y también en línea.' if loc and lin else
                 '<b>Sí</b>, en la misma PC, con pantalla compartida.' if loc else '<b>Sí</b>, en línea: cada quien en su PC.')
        if not coop: f.append('Es uno contra el otro, no en equipo.')
    elif jun:
        f.append('Es de un jugador, pero <b>lo jugamos entre dos</b>: uno lleva el control y el otro ayuda.')
    else:
        f.append('Jack lo jugó solo, pero <b>tiene cooperativo</b>' + (' en la misma PC.' if loc else ' en línea.'))
    if loc and m.get('rpt'): f.append('Con Remote Play Together basta una copia, aunque estén en casas distintas.')
    if m.get('mando') == 'total': f.append('Se juega con control (mando).')
    if m.get('es'): f.append('Está en español, con textos y voces.' if m['es'] == 'voz' else 'Está en español, solo en textos.')
    return '<section class="dedos"><h2>¿Se juega de dos?</h2><p>' + ' '.join(f) + '</p></section>'
def _horas_txt(r):
    try: h = int(float(r.get('horas') or 0))
    except ValueError: h = 0
    return f'{h} hora' + ('s' if h != 1 else '') if h else ''
def titulo_ficha(r):
    n = re.sub(r'\s+', ' ', r['nombre'].replace('®', '').replace('™', '')).strip()
    jun, loc, lin, coop = _como(r); dos = norm(r['nombre']) in ANAHI; h = _horas_txt(r)
    if norm(r['nombre']) in EXTRAS_N: t = f'{n}: Reseña en español'
    elif jun and (loc or lin):
        t = f"{n}: {'cooperativo' if coop else 'multijugador'} {'local en PC' if loc else 'en línea'}, " + ('reseña en pareja' if dos else '¿vale la pena?')
    elif jun: t = f'{n}: ¿vale la pena? ' + ('Reseña en pareja' if dos else 'Reseña en español')
    else: t = f'{n}: ¿vale la pena? ' + (f'Reseña tras {h}' if h else 'Reseña en español')
    if len(t) > 65: t = re.sub(r' Reseña .*$|, (?:reseña en pareja|¿vale la pena\?)$', '', t)   # nombres largos: se queda lo que contesta
    if len(t) > 65: t = re.sub(r' Reseña .*$|, (?:reseña en pareja|¿vale la pena\?)$', '', t)   # nombres largos: se queda lo que contesta
    if len(t) > 65: t = re.sub(r' Reseña .*$|, (?:reseña en pareja|¿vale la pena\?)$', '', t)   # nombres largos: se queda lo que contesta
    return t + ' | Dos para Duo' if len(t) <= 47 else t
def descripcion_ficha(r):
    n = re.sub(r'\s+', ' ', r['nombre'].replace('®', '').replace('™', '')).strip()
    jun, loc, lin, coop = _como(r); h = _horas_txt(r)
    if norm(r['nombre']) in EXTRAS_N or not jun: return excerpt(r['html'])
    fin = ('Esto opinamos Jack y Anahí.' if norm(r['nombre']) in ANAHI else 'Esto nos pareció.')
    lle = f'Le llevamos {h}. ' if h else ''
    if loc or lin:
        return f"¿{n} se puede jugar de dos? Sí, " + ('en la misma PC y en línea. ' if loc and lin else 'en la misma PC. ' if loc else 'en línea. ') + lle + fin
    return f'¿Vale la pena {n}? Es de un jugador y lo jugamos entre dos. ' + lle + fin

def render_page(r, solo=False):
    nombre = r['nombre']; s = slug(nombre); app = r.get('appid')
    cap = portada(r)
    rec = r['voto'] == 'up'
    desc = excerpt(r['html'])
    url = f"{BASE}/resenas/{s}.html"
    breadcrumb = json.dumps({
        "@context":"https://schema.org","@type":"BreadcrumbList",
        "itemListElement":[
            {"@type":"ListItem","position":1,"name":"Inicio","item":f"{BASE}/"},
            {"@type":"ListItem","position":2,"name":"Reseñas","item":f"{BASE}/resenas/"},
            {"@type":"ListItem","position":3,"name":nombre}
        ]
    }, ensure_ascii=False)
    p2txt = ('Run en solitario de Player 1.<br>Si Player 2 lo juega algún día, su reseña aparecerá aquí.'
             if solo else
             'La reseña de Player 2 está en camino.<br>Mientras tanto, ya saben quién escribe más rápido.')
    a2 = ANAHI.get(norm(nombre))
    if a2:
        chips = [('<svg class="ico" aria-hidden="true"><use href="../assets/icons.svg#thumbs-up"/></svg> Recomendado' if a2.get('voto','up')=='up' else '<svg class="ico" aria-hidden="true"><use href="../assets/icons.svg#thumbs-down"/></svg> No recomendado')]
        if a2.get('horas'): chips.append(f"{a2['horas']} hrs jugadas")
        if a2.get('fecha'): chips.append(a2['fecha'])
        chips_html = ''.join(f'<span class="chip{" rec" if i==0 and a2.get("voto","up")=="up" else (" norec" if i==0 else "")}">{c}</span>' for i,c in enumerate(chips))
        p2body = f'<div class="meta-row" style="justify-content:flex-start;margin:0 0 16px">{chips_html}</div><div class="rbody">{sanitize_html(a2["html"])}</div>'
    else:
        p2body = f'<div class="pending"><span class="q">?</span>{p2txt}</div>'
    # Schema Review: P1 siempre; P2 (Anahí) como segundo nodo cuando ella también reseñó
    # (es el diferencial del sitio: dos perspectivas). itemReviewed con sameAs a Steam y
    # datePublished real (se omite si la reseña no trae año, para no inventar).
    _pub = {"@type":"Organization","name":"Dos para Duo","sameAs":"https://www.youtube.com/channel/UCgb9fFANiLW5zgiPVXBRBdw"}
    _item = {"@type":"SoftwareApplication" if (r.get('modos') or {}).get('app') else "VideoGame","name":nombre}
    if app:
        _item["sameAs"] = f"https://store.steampowered.com/app/{app}/"
    elif r.get('sameAs'):
        _item["sameAs"] = r['sameAs']
    p1_review = {"@context":"https://schema.org","@type":"Review","itemReviewed":_item,
                 "author":{"@type":"Person","name":"Jack de Dos para Duo"},"publisher":_pub,
                 "inLanguage":"es","reviewBody":desc}
    _dp = fecha_iso(r['fecha'])
    if _dp: p1_review["datePublished"] = _dp
    reviews_ld = [p1_review]
    if a2:
        reviews_ld.append({"@context":"https://schema.org","@type":"Review","itemReviewed":_item,
                           "author":{"@type":"Person","name":"Anahí de Dos para Duo"},"publisher":_pub,
                           "inLanguage":"es","reviewBody":excerpt(a2["html"])})
    schema = json.dumps(reviews_ld[0] if len(reviews_ld) == 1 else reviews_ld, ensure_ascii=False)
    if s in EN_LISTA:
        _pos, _l = EN_LISTA[s]
        enlista = (f'<a class="enlista fx-btn" href="../listas/{_l["url"].rsplit("/", 1)[1]}#{s}">'
                   f'<b>#{_pos}</b> en nuestro top: {htmlmod.escape(_l["titulo"])} ▸</a>')
    else:
        enlista = ''
    _rel_titulo, _rel = RELACIONADOS.get(s, ('', []))
    relacionados = ('<section class="rel-sec">\n    <h2>' + _rel_titulo + '</h2>\n    <div class="rel-grid">' + ''.join(
        f'<a class="rel-card fx-spot" href="{slug(o["nombre"])}.html">'
        f'<img src="{portada(o)}" '
        f'width="460" height="215" alt="" loading="lazy" onerror="this.style.display=\'none\'">'
        f'<span>{htmlmod.escape(o["nombre"])}</span></a>' for o in _rel) + '</div>\n  </section>') if _rel else ''
    vid = VIDEOS.get(norm(nombre))
    video_html = VIDEO_BLOCK.replace('__VID__', vid).replace('__NOMBRE_ESC__', htmlmod.escape(nombre)) if vid else ''
    # VideoObject solo cuando de verdad hay video del canal (evita inventar). uploadDate
    # es fecha real verificada (VIDEO_DATES); si faltara, se omite en vez de fabricarla.
    if vid:
        _vo = {"@context":"https://schema.org","@type":"VideoObject",
            "name":f"{nombre} en Dos para Duo",
            "description":f"Player 1 y Player 2 juegan {nombre} en el canal Dos para Duo.",
            "thumbnailUrl":[f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"],
            "embedUrl":f"https://www.youtube.com/embed/{vid}",
            "contentUrl":f"https://www.youtube.com/watch?v={vid}",
            "inLanguage":"es",
            "publisher":{"@type":"Organization","name":"Dos para Duo","sameAs":"https://www.youtube.com/channel/UCgb9fFANiLW5zgiPVXBRBdw"}}
        if VIDEO_DATES.get(vid): _vo["uploadDate"] = VIDEO_DATES[vid]
        videoschema = '<script type="application/ld+json">' + json.dumps(_vo, ensure_ascii=False) + '</script>'
    else:
        videoschema = ''
    page = (PAGE
        .replace('<head>', '<head>\n' + GTAG, 1)
        .replace('__BREADCRUMB__', breadcrumb)
        .replace('__P2BODY__', p2body)
        .replace('__ENLISTA__', enlista)
        .replace('__RELACIONADOS__', relacionados)
        .replace('__CSS__', CSS)
        .replace('__NAV__', NAV.replace('__HOME__','../'))
        .replace('__FOOTER__', FOOTER.replace('__HOME__','../'))
        .replace('__NOMBRE_ESC__', htmlmod.escape(nombre))
        .replace('__NOMBRE__', htmlmod.escape(nombre))
        .replace('__TITULO__', htmlmod.escape(titulo_ficha(r)))
        .replace('__METADESC__', htmlmod.escape(descripcion_ficha(r)))
        .replace('__DEDOS__', de_dos_html(r))
        .replace('__OGIMAGE__', portada(r, absoluta=True))
        .replace('__CAPSULE__', cap)
        .replace('__URL__', url)
        .replace('__SCHEMA__', schema)
        .replace('__RECCLASS__', 'rec' if rec else 'norec')
        .replace('__RECTXT__', '<svg class="ico" aria-hidden="true"><use href="../assets/icons.svg#thumbs-up"/></svg> Recomendado' if rec else '<svg class="ico" aria-hidden="true"><use href="../assets/icons.svg#thumbs-down"/></svg> No recomendado')
        .replace('__HORASCHIP__', '' if r.get('manual') else f'<span class="chip">{r["horas"] or "?"} hrs jugadas</span>')
        .replace('__FECHA__', fecha_es(r['fecha']))
        .replace('__CONTENIDO__', sanitize_html(r['html']))
        .replace('__STEAMLINK__', '' if r.get('manual') else f'<a class="steam-link fx-btn" href="https://steamcommunity.com/id/Onlyjackdaniel/recommended/{app}/" target="_blank" rel="noopener">Leer la reseña de Jack en Steam ↗</a>')
        .replace('__PATITAS__', patitas_html(s))
            .replace('__VIDEO__', video_html)
        .replace('__VIDEOSCHEMA__', videoschema))
    (OUT / f'{s}.html').write_text(page, encoding='utf-8')
    return s

# ---------- galería ----------
def card(r, mini=False):
    nombre = r['nombre']; s = slug(nombre)
    cap = portada(r)
    vid = ' data-video="1"' if VIDEOS.get(norm(nombre)) else ''
    badge = '<span class="vbadge"><svg class="ico" aria-hidden="true"><use href="../assets/icons.svg#play"/></svg> EN EL CANAL</span>' if VIDEOS.get(norm(nombre)) else ''
    cls = 'gcard mini reveal fx-spot' if mini else 'gcard reveal fx-spot'
    return f"""<a class="{cls}" href="{s}.html" data-nombre="{htmlmod.escape(norm(nombre))}"{vid}>
      <div class="gimg"><img src="{cap}" width="460" height="215" alt="Carátula de {htmlmod.escape(nombre)}" loading="lazy" onerror="this.parentElement.classList.add('noimg')">{badge}</div>
      <div class="ginfo"><h3>{htmlmod.escape(nombre)}</h3>
      <p><svg class="ico" aria-hidden="true"><use href="../assets/icons.svg#{'thumbs-up' if r['voto']=='up' else 'thumbs-down'}"/></svg> · {'' if r.get('manual') else str(r['horas']) + ' hrs · '}{fecha_es(r['fecha'])}</p></div>
    </a>"""

oficiales = [r for r in reviews if norm(r['nombre']) in ANAHI]
cards_juntos = '\n'.join(card(r) for r in oficiales)
cards_extras = '\n'.join(card(r, mini=True) for r in extras)

# ---------- lo más nuevo y el índice completo ----------
# Antes solo 42 de las 163 fichas tenían un enlace desde aquí; las demás se encadenaban de 4 en 4 y
# algunas quedaban a 19 clics de la portada (127 seguían sin que Google las visitara, 22 dic 2026).
_njuntos = {norm(r['nombre']) for r in juntos}
_extras_n = {norm(r['nombre']) for r in extras}
ultimas = sorted((r for r in reviews if norm(r['nombre']) not in _extras_n), key=lambda r: fecha_orden(r['fecha']), reverse=True)
cards_ultimas = '\n'.join(card(r) for r in ultimas[:4])
def _letra(n):
    c = unicodedata.normalize('NFKD', re.sub(r'^[^0-9A-Za-zÀ-ÿ]+', '', n)).encode('ascii', 'ignore').decode()[:1].upper()
    return c if c.isalpha() else '0-9'
_az = {}
for r in sorted(reviews, key=lambda r: norm(r['nombre'])):
    _az.setdefault(_letra(r['nombre']), []).append(r)
az_html = '\n'.join(f'<div class="azg"><h3>{l}</h3><ul>' + ''.join(
    f'<li><a href="{slug(r["nombre"])}.html">{htmlmod.escape(r["nombre"])}</a>' + (' <small>en pareja</small>' if norm(r['nombre']) in _njuntos else '') + '</li>' for r in rs)
    + '</ul></div>' for l, rs in _az.items())

INDEX = """<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Reseñas de juegos en español | Dos para Duo</title>
<meta name="description" content="Los juegos que jugamos juntos, reseñados de verdad: co-op, terror, plataformas y joyitas raras. Las reseñas de Steam del dúo, con video del canal cuando existe.">
<link rel="icon" href="../assets/favicon.svg" type="image/svg+xml">
<link rel="alternate icon" href="../assets/icon-512.png">
<link rel="apple-touch-icon" href="../assets/icon-512.png">
<link rel="manifest" href="../site.webmanifest">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:image" content="https://dosparaduo.com/assets/icon-512.png">
<link rel="preconnect" href="https://i.ytimg.com" crossorigin>
<meta property="og:title" content="Reseñas | Dos para Duo">
<meta property="og:description" content="Los juegos que jugamos juntos, reseñados de verdad.">
<meta property="og:image" content="https://dosparaduo.com/assets/icon-512.png">
<meta property="og:type" content="website">
<link rel="canonical" href="__BASE__/resenas/">
<script type="application/ld+json">{"@context":"https://schema.org","@type":"CollectionPage","name":"Reseñas | Dos para Duo","description":"Reseñas en español de los juegos que jugamos juntos.","isPartOf":{"@type":"WebSite","name":"Dos para Duo","url":"__BASE__/"}}</script>
<script type="application/ld+json">__ITEMLIST__</script>
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Bungee&family=Outfit:wght@300;400;600;800&family=Space+Mono:wght@400;700&display=swap" rel="stylesheet">
<link rel="stylesheet" href="../assets/tokens.css">
<link rel="stylesheet" href="../assets/menu.css?v=5">
<link rel="stylesheet" href="../assets/fx.css?v=8">
<script src="../assets/menu.js?v=5" defer></script>
<script src="../assets/fx.js?v=7" defer data-fx-base="../"></script>
<script src="../assets/ascii-title.js?v=1" defer></script>
<script src="../assets/particles-bg.js?v=2" defer></script>
<style>__CSS__
.particles-container{position:fixed;top:0;left:0;width:100vw;height:100vh;z-index:0;pointer-events:none}
.particles-container canvas{width:100%;height:100%;display:block}
.guide-band{display:block;font-family:var(--mono);font-size:.72rem;letter-spacing:1.5px;text-transform:uppercase;color:var(--gold);text-decoration:none;border:1px solid rgba(255,209,102,.4);border-radius:10px;padding:14px 18px;margin-bottom:22px;transition:border-color .2s,background .2s}
.guide-band:hover{border-color:var(--gold);background:rgba(255,209,102,.06)}
.guide-band b{color:var(--text)}
.tools{display:flex;gap:14px;flex-wrap:wrap;margin-bottom:30px}
.wave-list{display:none;flex-direction:column;gap:4px;margin:-12px 0 26px;padding:18px 20px;background:rgba(20,36,64,.5);border:1px solid var(--line);border-radius:12px;backdrop-filter:blur(8px)}
.wave-list.on{display:flex}
.wave-list a{font-family:var(--display);font-size:clamp(1rem,2.6vw,1.5rem);text-transform:uppercase;color:var(--text);text-decoration:none;opacity:0;transform:translateX(var(--wx,-40px));transition:opacity .4s ease var(--wd,0ms),transform .5s cubic-bezier(.2,.8,.2,1) var(--wd,0ms),color .2s}
.wave-list.on a{opacity:1;transform:none}
.wave-list a:hover{color:var(--p2)}
.wave-list a b{font-weight:400;color:var(--gold)}
.wave-list a small{font-family:var(--mono);font-size:.6rem;letter-spacing:2px;color:var(--muted);margin-left:12px}
.wave-list .nada{font-family:var(--mono);font-size:.7rem;letter-spacing:2px;color:var(--muted)}
#buscar{flex:1;min-width:220px;padding:12px 16px;border:1px solid var(--line);border-radius:10px;background:var(--panel);color:var(--text);font-family:var(--body);font-size:.95rem}
#buscar:focus{outline:none;border-color:var(--p2)}
.fbtn{font-family:var(--mono);font-size:.7rem;letter-spacing:1.5px;text-transform:uppercase;background:transparent;border:1px solid var(--line);color:var(--muted);border-radius:8px;padding:10px 16px;cursor:pointer}
.fbtn.on{border-color:var(--p1);color:var(--p1)}
.ggrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:20px}
.gcard{background:var(--panel);border:1px solid var(--line);border-radius:14px;overflow:hidden;text-decoration:none;transition:transform .22s,border-color .22s}
.gcard:hover{transform:translateY(-5px);border-color:var(--p2)}
.gimg{position:relative;aspect-ratio:460/215;background:var(--bg-2)}
.gimg img{width:100%;height:100%;object-fit:cover;display:block}
.gimg.noimg img{display:none}
.vbadge{position:absolute;top:8px;left:8px;font-family:var(--mono);font-size:.55rem;letter-spacing:1px;background:rgba(var(--p1-rgb),.92);color:#fff;padding:4px 8px;border-radius:4px}
.ginfo{padding:14px 16px 16px}
.ginfo h3{font-size:.95rem;font-weight:600;color:var(--text);line-height:1.35}
.ginfo p{font-family:var(--mono);font-size:.66rem;letter-spacing:1px;color:var(--muted);margin-top:6px}
.extras-head{font-family:var(--display);font-size:clamp(1.2rem,3.5vw,1.8rem);text-transform:uppercase;margin:70px 0 8px}
.extras-head span{color:var(--gold)}
.az{columns:4 220px;column-gap:28px;margin-top:8px}
.azg{break-inside:avoid-column;margin-bottom:22px}
.azg h3{font-family:var(--display);font-size:1rem;color:var(--p1);margin-bottom:8px}
.azg ul{list-style:none}
.azg li{padding:4px 0;font-size:.92rem;line-height:1.35}
.azg a{color:var(--text);text-decoration:none;border-bottom:1px solid var(--line)}
.azg a:hover{color:var(--p2);border-color:var(--p2)}
.azg small{font-family:var(--mono);font-size:.62rem;letter-spacing:1px;color:var(--p2);white-space:nowrap}
.gsub{font-family:var(--display);font-size:clamp(1.2rem,3.5vw,1.8rem);text-transform:uppercase;margin:44px 0 18px}
.gsub span{color:var(--p1)}
.extras-sub{color:var(--muted);font-weight:300;margin-bottom:26px}
.ggrid.minis{grid-template-columns:repeat(auto-fill,minmax(190px,1fr))}
.empty{display:none;text-align:center;color:var(--muted);padding:50px 0;font-family:var(--mono);font-size:.8rem;letter-spacing:1px}
</style>
</head>
<body>
<div class="atmos"></div>
<div class="particles-container" aria-hidden="true" data-particles data-colors="#3cb8ec,#ff7a29,#ffd166" data-count="315" data-spread="10" data-speed="0.08" data-base-size="90" data-size-randomness="1" data-camera-distance="20" data-hover="true" data-hover-factor="0.6" data-alpha="true" data-rotation="true" data-dpr="1"></div>
__NAV__
<main>
  <p class="crumb"><a href="/">← Inicio</a> / Reseñas</p>
  <div class="ascii-wrap"><canvas class="ascii-title" data-texto="RESEÑAS"></canvas><h1 class="sec vh">Reseñas</h1></div>
  <p class="sub sub-center">Los <b style="color:var(--text)">__NT__ juegos que reseñamos los dos</b>, cada quien con su versión, y el video del canal cuando lo grabamos. En total llevamos <b style="color:var(--text)">__TOTAL__ reseñas</b>: búscalas todas aquí abajo.</p>
  __TOPLISTA__
  <div class="tools">
    <input id="buscar" type="text" placeholder="Buscar juego..." aria-label="Buscar juego">
    <button class="fbtn on" data-f="todos" type="button">Todos</button>
    <button class="fbtn" data-f="video" type="button">▶ Con video</button>
  </div>
  <div class="wave-list" id="wave-list" aria-live="polite"></div>
  <h2 class="gsub gx-mas">Recién <span>salidas</span></h2>
  <div class="ggrid gx-mas">
__ULTIMAS__
  </div>
  <h2 class="gsub">Las que reseñamos <span>los dos</span></h2>
  <div class="ggrid" id="grid">
__CARDS__
  </div>
  <p class="empty" id="empty">▮ NADA POR AQUÍ. PRUEBA OTRA BÚSQUEDA ▮</p>
  <h2 class="gsub gx-mas">Todas, de la <span>A a la Z</span></h2>
  <div class="az gx-mas">
__AZ__
  </div>
  <h2 class="extras-head gx-mas">Cosas que <span>también</span> reseñamos</h2>
  <p class="extras-sub gx-mas">Porque también le escribimos reseñas a un plátano, a la mayonesa y al programa con el que grabamos. Sin filtro.</p>
  <div class="ggrid minis gx-mas">
__EXTRAS__
  </div>
</main>
__FOOTER__
<script>
const q=document.getElementById('buscar'),cards=[...document.querySelectorAll('#grid .gcard')];
const RM_G=matchMedia('(prefers-reduced-motion: reduce)').matches;
let filtro='todos';
function aplicar(conFlip){
  const t=q.value.toLowerCase().trim();let vis=0;
  /* FLIP (Animmaster Grid/1): fotografiar posiciones antes del cambio */
  const antes=new Map();
  if(conFlip&&!RM_G) cards.forEach(c=>{ if(c.style.display!=='none') antes.set(c,c.getBoundingClientRect()); });
  cards.forEach(c=>{
    const okT=!t||c.dataset.nombre.includes(t);
    const okF=filtro==='todos'||c.dataset.video==='1';
    c.style.display=(okT&&okF)?'':'none';if(okT&&okF)vis++;
  });
  /* al buscar o filtrar solo queda lo que se pidió */
  document.querySelectorAll('.gx-mas').forEach(e=>e.style.display=(t||filtro!=='todos')?'none':'');
  document.getElementById('empty').style.display=(vis||t)?'none':'block';
  if(conFlip&&!RM_G) cards.forEach(c=>{
    if(c.style.display==='none') return;
    const a=antes.get(c);
    if(!a){ /* recien aparecida: fade + pop */
      c.style.transition='none';c.style.opacity='0';c.style.transform='scale(.92)';
      requestAnimationFrame(()=>{c.style.transition='opacity .45s ease,transform .45s cubic-bezier(.2,.8,.2,1)';c.style.opacity='';c.style.transform='';});
      return;
    }
    const b=c.getBoundingClientRect();
    const dx=a.left-b.left, dy=a.top-b.top;
    if(!dx&&!dy) return;
    c.style.transition='none';c.style.transform=`translate(${dx}px,${dy}px)`;
    requestAnimationFrame(()=>{c.style.transition='transform .55s cubic-bezier(.2,.8,.2,1)';c.style.transform='';});
  });
}
q.addEventListener('input',()=>{aplicar(true);waveList();});
/* Scroll/31 adaptado: lista "select your game" en oleada al buscar */
const wl=document.getElementById('wave-list');
/* índice completo de las __TOTAL__ reseñas: la búsqueda encuentra CUALQUIER juego,
   aunque su tarjeta no esté renderizada en esta página (arregla el long tail). */
const ALL=__ALLGAMES__;
function waveList(){
  const txt=q.value.toLowerCase().trim();
  if(!txt){wl.classList.remove('on');wl.innerHTML='';return;}
  const hits=ALL.filter(g=>g.n.includes(txt)).slice(0,8);
  wl.innerHTML=hits.length
    ? hits.map((g,i)=>{
        const n=g.d;
        const ix=n.toLowerCase().indexOf(txt);
        const rot=ix>-1?n.slice(0,ix)+'<b>'+n.slice(ix,ix+txt.length)+'</b>'+n.slice(ix+txt.length):n;
        return `<a href="${g.s}.html" style="--wd:${i*70}ms;--wx:${i%2?'40px':'-40px'}">▸ ${rot}<small>${g.v?'EN EL CANAL':(g.p||'STEAM')}</small></a>`;
      }).join('')
    : '<span class="nada">▮ SIN RESULTADOS EN ESTA MÁQUINA ▮</span>';
  wl.classList.remove('on');void wl.offsetWidth;wl.classList.add('on');
}
document.querySelectorAll('.fbtn').forEach(b=>b.onclick=()=>{
  document.querySelectorAll('.fbtn').forEach(x=>x.classList.remove('on'));
  b.classList.add('on');filtro=b.dataset.f;aplicar(true);
});

/* al volver con "atrás" el navegador devuelve la página tal como se quedó, con el velo y las copias
   encima: se quitan (22 dic 2026) */
addEventListener('pageshow',e=>{
  if(!e.persisted) return;
  document.querySelectorAll('.gx-salto').forEach(x=>x.remove());
  delete document.body.dataset.saliendo;
});

/* apertura con saltos repetidos (Animmaster Grid/5): la caratula brinca
   en pasos hacia el centro y entra a la resena */
if(!RM_G) document.querySelectorAll('.gcard').forEach(card=>{
  card.addEventListener('click',ev=>{
    const img=card.querySelector('.gimg img');
    if(ev.ctrlKey||ev.metaKey||ev.shiftKey||ev.button) return;   /* pestaña nueva: sin salto */
    if(!img||!img.currentSrc||document.body.dataset.saliendo) return;
    ev.preventDefault();
    document.body.dataset.saliendo='1';
    const r=img.getBoundingClientRect();
    const fw=Math.min(520,innerWidth*.82), fh=fw*(215/460);
    const fin={left:innerWidth/2-fw/2, top:innerHeight/2-fh/2, width:fw, height:fh};
    const velo=document.createElement('div');velo.className='gx-salto';
    velo.style.cssText='position:fixed;inset:0;background:rgba(10,17,31,0);transition:background .5s ease;z-index:180;pointer-events:none';
    document.body.appendChild(velo);
    requestAnimationFrame(()=>{velo.style.background='rgba(10,17,31,.78)'});
    const HOPS=6;
    for(let i=0;i<HOPS;i++){
      const f=i/(HOPS-1);
      const cl=document.createElement('div');cl.className='gx-salto';
      const L=r.left+(fin.left-r.left)*f, T=r.top+(fin.top-r.top)*f;
      const W=r.width+(fin.width-r.width)*f, H=r.height+(fin.height-r.height)*f;
      cl.style.cssText=`position:fixed;left:${L}px;top:${T}px;width:${W}px;height:${H}px;background:url('${img.currentSrc}') center/cover;border-radius:10px;z-index:181;opacity:0;box-shadow:0 18px 50px rgba(0,0,0,.5)`;
      document.body.appendChild(cl);
      cl.style.transition='opacity .1s ease';
      setTimeout(()=>{cl.style.opacity='1';},40+i*48);
    }
    /* handoff opaco: el velo cubre todo justo antes de navegar (sin congelon) */
    setTimeout(()=>{velo.style.transition='background .22s ease';velo.style.background='var(--bg)';},40+HOPS*48+60);
    setTimeout(()=>{location.href=card.href;},40+HOPS*48+300);
  });
});
</script>
</body>
</html>"""

# ItemList (señal de colección para IA/Google) + índice de búsqueda con las 146.
_itemlist = json.dumps({
    "@context":"https://schema.org","@type":"ItemList",
    "name":"Reseñas de videojuegos de Dos para Duo",
    "numberOfItems":len(allpages),
    "itemListElement":[{"@type":"ListItem","position":i+1,"url":f"{BASE}/resenas/{s}.html","name":n}
                       for i,(n,s) in enumerate(allpages)]
}, ensure_ascii=False).replace('<', '\\u003c')  # blinda contra un </script> en un nombre
# Etiqueta del buscador del índice: EN EL CANAL si hay video; si no, STEAM, salvo las reseñas de
# juegos fuera de Steam, que traen su "plataforma" (campo "p", solo cuando existe).
_por_slug = {slug(r['nombre']): r for r in juntos + extras + solo}
def _g_buscador(n, s):
    g = {"n":norm(n),"d":n,"s":s,"v":1 if VIDEOS.get(norm(n)) else 0}
    if _por_slug.get(s, {}).get('plataforma'):
        g["p"] = _por_slug[s]['plataforma']
    return g
_allgames = json.dumps([_g_buscador(n, s)
                        for n,s in allpages], ensure_ascii=False).replace('<', '\\u003c')
index_html = (INDEX
    .replace('<head>', '<head>\n' + GTAG, 1)
    .replace('__CSS__', CSS)
    .replace('__NAV__', NAV.replace('__HOME__','../'))
    .replace('__FOOTER__', FOOTER.replace('__HOME__','../'))
    .replace('__CARDS__', cards_juntos)
    .replace('__EXTRAS__', cards_extras)
    .replace('__ULTIMAS__', cards_ultimas)
    .replace('__AZ__', az_html)
    .replace('__ITEMLIST__', _itemlist)
    .replace('__ALLGAMES__', _allgames)
    .replace('__NT__', str(len(oficiales)))
    .replace('__TOTAL__', str(len(allpages)))
    .replace('__TOPLISTA__', (f'<p class="sub sub-center">¿No saben por dónde empezar? <a href="../listas/{LISTAS[0]["url"].rsplit("/", 1)[1]}" style="color:var(--gold)">{htmlmod.escape(LISTAS[0]["titulo"])} ▸</a> · <a href="../listas/" style="color:var(--p2)">Todas las listas</a></p>' if LISTAS else ''))
    .replace('__BASE__', BASE))
(OUT/'index.html').write_text(index_html, encoding='utf-8')



slugs = [render_page(r) for r in juntos + extras]
slugs += [render_page(r, solo=True) for r in solo]

# ---------- sitemap + robots + nojekyll ----------
urls = [f'{BASE}/', f'{BASE}/nosotros.html', f'{BASE}/merch.html', f'{BASE}/apoyo.html', f'{BASE}/contacto.html']
urls += ([f'{BASE}/listas/'] if LISTAS else []) + [l['url'] for l in LISTAS]
urls += [f'{BASE}/blog/'] + [b['url'] for b in BLOGS]
urls += [f'{BASE}/resenas/'] + [f'{BASE}/resenas/{s}.html' for s in slugs]
sm = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
# lastmod solo en las fichas y solo con fecha verdadera: la de la reseña (o su última edición en Steam) o, si es
# más nueva, la del último cambio de fondo de la plantilla. Si se vuelve a cambiar lo que dicen TODAS, se sube.
PLANTILLA_DESDE = '2026-12-22'
def _lastmod(r):
    m = re.search(r'Last edited (.+)', r['fecha'])
    fs = ['%04d-%02d-%02d' % fecha_orden(x) for x in (r['fecha'], m.group(1) if m else '') if x and fecha_partes(x)]
    return max(fs + [PLANTILLA_DESDE])
_mod = {f"{BASE}/resenas/{slug(r['nombre'])}.html": _lastmod(r) for r in reviews}
sm += '\n'.join(f'  <url><loc>{u}</loc>' + (f'<lastmod>{_mod[u]}</lastmod>' if u in _mod else '') + '</url>' for u in urls) + '\n</urlset>'
(ROOT/'sitemap.xml').write_text(sm, encoding='utf-8')
(ROOT/'robots.txt').write_text(f'User-agent: *\nAllow: /\nSitemap: {BASE}/sitemap.xml\n', encoding='utf-8')
(ROOT/'.nojekyll').write_text('', encoding='utf-8')

# ---------- llms.txt (generado desde datos reales: nunca vuelve a driftar) ----------
# Cifras y enlaces salen de los mismos datos que el resto del sitio. Editar a mano
# este archivo es lo que causó el drift (52 vs 146, link muerto a solo.html): NO se edita
# a mano, se regenera aquí.
_blog_md = '\n'.join(f"- [{b['titulo']}]({b['url']})" for b in BLOGS) or '- (sin entradas todavía)'
_lista_md = '\n'.join(f"- [{l['titulo']}]({l['url']})" for l in LISTAS) or '- (sin listas todavía)'
_n_steam = sum(1 for r in juntos + extras + solo if not r.get('manual'))  # las demás, solo en el sitio
LLMS = f"""# Dos para Duo

> Dos para Duo es un canal de YouTube de gaming en español (México) donde una pareja juega en cooperativo: él (Player 1, gamer veterano) y ella (Player 2, gamer en formación). Publican gameplay, reacciones, retos y reseñas de videojuegos desde dos perspectivas distintas.

Canal de YouTube: https://www.youtube.com/channel/UCgb9fFANiLW5zgiPVXBRBdw
Sitio web: {BASE}/

## Contenido principal

- [Inicio]({BASE}/): presentación del canal, últimos videos y quiénes somos.
- [Reseñas de videojuegos]({BASE}/resenas/): {len(allpages)} reseñas de juegos ({_n_steam} publicadas también en Steam), {len(oficiales)} de ellas con la reseña de los dos (Player 1 y Player 2). Cada juego tiene su página con la reseña completa, horas jugadas, veredicto (recomendado o no) y el video del canal cuando existe.
- [Nosotros]({BASE}/nosotros.html): quiénes son Player 1 y Player 2.

## Blog

{_blog_md}

## Listas y guías

{_lista_md}

## Temas que cubrimos

Juegos cooperativos para parejas, gaming en pareja, cómo iniciar a tu pareja en los videojuegos, varios Resident Evil (RE2, RE3, RE4, Village, Requiem), souls-likes (Elden Ring, Dark Souls, Sekiro), juegos indie, co-op local y en línea, terror, plataformas, reseñas de videojuegos en español.

## Datos

- Idioma: español (Latinoamérica)
- País: México
- {len(allpages)} juegos reseñados en total, {len(oficiales)} con reseña de ambos (Player 1 y Player 2).
- Las reseñas publicadas en Steam provienen de perfiles reales y reflejan horas de juego verificables; las demás se publican solo en este sitio.
"""
(ROOT/'llms.txt').write_text(LLMS, encoding='utf-8')

# ---------- cifra de "juegos jugados juntos" en el home (misma fuente, no drift) ----------
# Estaba hardcodeada en 62 y ya no coincidía con resenas/index (32). Se inyecta desde
# aquí, entre marcadores, para que siempre refleje el dato real.
_home = ROOT / 'index.html'
if _home.exists():
    _h = _home.read_text(encoding='utf-8')
    _h2 = re.sub(r'(<!-- AUTO:NJUNTOS -->).*?(<!-- /AUTO:NJUNTOS -->)',
                 rf'\g<1>{len(oficiales)}\g<2>', _h, flags=re.S)
    # @graph de VideoObject del home: fuente unica VIDEOS + VIDEO_DATES + VIDEO_META (no drift).
    # Solo entra el video con las 3 piezas. uploadDate = datetime real con zona horaria.
    _vobjs = []
    for _g, _vid in VIDEOS.items():
        _m = VIDEO_META.get(_vid); _d = VIDEO_DATES.get(_vid)
        if not (_m and _d): continue
        _vobjs.append({"@type":"VideoObject","name":_m["name"],"description":_m["description"],
                       "thumbnailUrl":f"https://i.ytimg.com/vi/{_vid}/maxresdefault.jpg","uploadDate":_d,
                       "embedUrl":f"https://www.youtube-nocookie.com/embed/{_vid}",
                       "url":f"https://www.youtube.com/watch?v={_vid}"})
    _graph = ('<script type="application/ld+json">'
              + json.dumps({"@context":"https://schema.org","@graph":_vobjs}, ensure_ascii=False)
              + '</script>')
    _h2 = re.sub(r'(<!-- AUTO:VIDEOSCHEMA -->).*?(<!-- /AUTO:VIDEOSCHEMA -->)',
                 lambda mm: mm.group(1)+_graph+mm.group(2), _h2, flags=re.S)
    if _h2 != _h:
        _home.write_text(_h2, encoding='utf-8')
        print(f'home index.html: NJUNTOS -> {len(oficiales)}, VideoObject @graph -> {len(_vobjs)}')

# Los jugados juntos, para la página "Juegos para dos" (build_listas.py corre después de este script)
(OUT / 'juntos.json').write_text(json.dumps([r['nombre'] for r in juntos], ensure_ascii=False), encoding='utf-8')

# ---------- últimas reseñas en el home (mismo criterio que en /resenas/) ----------
def _gancho(r):
    m = re.search(r'<div class="bb_h2">(.*?)</div>', r['html'], re.S)
    return des_guionar(htmlmod.unescape(re.sub(r'<[^>]+>', '', m.group(1))).strip()) if m else excerpt(r['html'], 80)
def _tarjeta_home(r):
    n = htmlmod.escape(r['nombre']); par = ' · en pareja' if norm(r['nombre']) in _njuntos else ''
    return (f'    <a class="vcard rv reveal" href="resenas/{slug(r["nombre"])}.html">\n      <img src="{portada(r, True)}" width="460" height="215" alt="Carátula de {n}" loading="lazy" onerror="this.style.visibility=\'hidden\'">\n'
            f'      <div class="vinfo"><span class="vtag">{fecha_es(r["fecha"])}{par}</span><h3>{n}</h3><p>{htmlmod.escape(_gancho(r))}</p></div>\n    </a>')
_h = _home.read_text(encoding='utf-8')
_h2 = re.sub(r'(<!-- AUTO:ULTIMAS:START -->\n).*?(<!-- AUTO:ULTIMAS:END -->)', lambda m: m.group(1) + '\n'.join(_tarjeta_home(r) for r in ultimas[:3]) + '\n' + m.group(2), _h, flags=re.S)
if _h2 != _h: _home.write_text(_h2, encoding='utf-8'); print('home: últimas reseñas al día')

# ---------- lista de candidatos a video (juegos co-op ya resenados que aun no tienen video) ----------
# Es de donde se elige que se graba el viernes, para que no se decida en frio.
_cand = [n for n in SELECCION if not VIDEOS.get(norm(n))]
_txt = ['# Candidatos a video co-op', '',
        f'Juegos que ya jugaron juntos y tienen resena, pero todavia no tienen video: **{len(_cand)}**.',
        'Generado solo por build_resenas.py en cada corrida. De aqui se elige que se graba el viernes.', '']
_txt += [f'- {n}' for n in _cand]
(ROOT / 'CANDIDATOS_A_VIDEO.md').write_text(chr(10).join(_txt) + chr(10), encoding='utf-8')
print(f'candidatos a video: {len(_cand)}')
# manifiesto de slugs para el logro "Rata de biblioteca" (lo lee assets/fx.js)
(ROOT/'assets'/'resenas.json').write_text(json.dumps(slugs, ensure_ascii=False), encoding='utf-8')

print(f'OK: galeria unica {len(juntos)+len(solo)} juegos + {len(extras)} extras = {len(slugs)} paginas, sitemap con {len(urls)} URLs')
print(f'llms.txt regenerado: {len(allpages)} resenas ({len(oficiales)} en pareja) + {len(BLOGS)} blogs + {len(LISTAS)} listas. ItemList e indice de busqueda con {len(allpages)} items.')
