#!/usr/bin/env python3
"""3DECKER-NX: the download page's full list of games, games/index.html (branch gh-pages), made from games.tsv (tools/compat/games_list.py).
  python -I games_page.py <games.tsv> <version> <out/index.html>"""
import collections, html, pathlib, sys
src, version, out = sys.argv[1:4]
rows = [l.split('\t') for l in pathlib.Path(src).read_text(encoding='utf-8').splitlines() if l and not l.startswith('#')][1:]
rows.sort(key=lambda r: (r[2].casefold(), r[1], r[0]))
n = collections.Counter(r[1] for r in rows); st = collections.Counter(r[4] for r in rows)
assert set(st) <= {'tested', 'experimental', 'untested', 'profile'} and len({r[0] for r in rows}) == len(rows)
e = html.escape
L = {'es': dict(title='Lista completa de juegos', sub='Juegos y ediciones de Switch 1 y Switch 2 que trae la versión {v}: <b>{t}</b> en total, <b>{a}</b> de Switch 1 y <b>{b}</b> de Switch 2.',
       ed='Un mismo juego puede salir más de una vez si tiene ediciones de varias regiones o de las dos consolas. La versión del juego es la que la app conoce. No se incluye ningún juego: necesitas los tuyos.',
       other='También abre juegos de GameCube, Wii, Wii U, 3DS, DS, Game Boy, N64, NES, SNES, Sega, PlayStation 1 y PSP. Esos no llevan lista.', q='Buscar juego', all='Todos', none='Ningún juego con ese nombre.', shown='Se ven {} juegos.',
       game='Juego', con='Consola', ver='Versión del juego', stat='Estado', back='Volver a la descarga', rep='Qué dicen los jugadores de cada juego',
       tested='Probado', experimental='Experimental', untested='Sin probar', profile='Con perfil', key='<b>Probado</b>: lo abrimos en un teléfono o un jugador confirmó un arreglo. <b>Experimental</b>: puede cerrarse o verse mal. <b>Sin probar</b>: preparado, pero nadie del equipo lo ha abierto en un teléfono. <b>Con perfil</b>: tiene perfil y no sabemos más.'),
     'en': dict(title='Full list of games', sub='Switch 1 and Switch 2 games and editions in version {v}: <b>{t}</b> in all, <b>{a}</b> for Switch 1 and <b>{b}</b> for Switch 2.',
       ed='A game can appear more than once when it has editions for several regions or for both consoles. The game version is the one the app knows. No game is included: you need your own.',
       other='It also opens GameCube, Wii, Wii U, 3DS, DS, Game Boy, N64, NES, SNES, Sega, PlayStation 1 and PSP games. Those have no list.', q='Search a game', all='All', none='No game with that name.', shown='{} games shown.',
       game='Game', con='Console', ver='Game version', stat='Status', back='Back to the download', rep='What players say about each game',
       tested='Tested', experimental='Experimental', untested='Untested', profile='Has a profile', key='<b>Tested</b>: we opened it on a phone, or a player confirmed a fix. <b>Experimental</b>: it may close or draw wrongly. <b>Untested</b>: prepared, but nobody on the team has opened it on a phone. <b>Has a profile</b>: it has one and we know nothing more.'),
     'pt': dict(title='Lista completa de jogos', sub='Jogos e edições de Switch 1 e Switch 2 que a versão {v} traz: <b>{t}</b> no total, <b>{a}</b> de Switch 1 e <b>{b}</b> de Switch 2.',
       ed='Um mesmo jogo pode aparecer mais de uma vez se tiver edições de várias regiões ou dos dois consoles. A versão do jogo é a que o app conhece. Nenhum jogo está incluído: você precisa dos seus.',
       other='Também abre jogos de GameCube, Wii, Wii U, 3DS, DS, Game Boy, N64, NES, SNES, Sega, PlayStation 1 e PSP. Esses não têm lista.', q='Buscar jogo', all='Todos', none='Nenhum jogo com esse nome.', shown='{} jogos na tela.',
       game='Jogo', con='Console', ver='Versão do jogo', stat='Estado', back='Voltar ao download', rep='O que os jogadores dizem de cada jogo',
       tested='Testado', experimental='Experimental', untested='Sem testar', profile='Com perfil', key='<b>Testado</b>: abrimos em um telefone ou um jogador confirmou uma correção. <b>Experimental</b>: pode fechar ou aparecer errado. <b>Sem testar</b>: preparado, mas ninguém da equipe abriu em um telefone. <b>Com perfil</b>: tem perfil e não sabemos mais.')}
def tr(k, tag='span', **f): return ''.join(f'<{tag} lang="{"pt-BR" if l == "pt" else l}" data-l="{l}"{"" if l == "es" else " hidden"}>{t[k].format(**f) if f else t[k]}</{tag}>' for l, t in L.items())
body = '\n'.join(f'<tr data-c="{r[1][-1]}"><td>{e(r[2])}</td><td>{e(r[1])}</td><td>{e(r[3]) or "—"}</td><td data-s="{r[4]}"></td></tr>' for r in rows)
js = '{' + ','.join(f'{l}:{{q:"{t["q"]}",shown:"{t["shown"]}",tested:"{t["tested"]}",experimental:"{t["experimental"]}",untested:"{t["untested"]}",profile:"{t["profile"]}",title:"{t["title"]}"}}' for l, t in L.items()) + '}'
page = f'''<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src 'self'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>3decker-NX · {L['es']['title']}</title><meta name="description" content="{len(rows)} juegos y ediciones de Switch 1 y Switch 2 en 3decker-NX {e(version)}.">
<link rel="canonical" href="https://3decker.github.io/3decker-NX/games/"><link rel="icon" type="image/png" href="../icon.png">
<style>
:root{{--bg:#eef3f7;--deck:#fff;--ink:#16202a;--soft:#4a5a69;--line:#cbd6df;--link:#0a5f86;--d1:#1d9fcb;color-scheme:light}}
@media (prefers-color-scheme:dark){{:root{{--bg:#18212c;--deck:#212d3a;--ink:#edf3f8;--soft:#aebdca;--line:#37475a;--link:#83d6f5;--d1:#4cc3ef;color-scheme:dark}}}}
*{{box-sizing:border-box}}[hidden]{{display:none!important}}body{{margin:0;background:var(--bg);color:var(--ink);font:1.0625rem/1.55 system-ui,"Segoe UI",Roboto,sans-serif}}
main{{max-width:62rem;margin:auto;padding:0 1.25rem 3rem}}a{{color:var(--link);text-underline-offset:.2em}}h1{{line-height:1.2;margin:.5rem 0}}p{{margin:.6rem 0;max-width:46rem}}.soft{{color:var(--soft)}}
nav{{display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;padding:.75rem 0}}button{{font:inherit;color:inherit;cursor:pointer;min-height:2.75rem;min-width:3rem;border:0;background:none;border-radius:.5rem}}
button[aria-pressed=true]{{font-weight:700;text-decoration:underline;text-decoration-thickness:3px;text-underline-offset:.35em;text-decoration-color:var(--d1)}}
input{{width:100%;font:inherit;color:inherit;background:var(--deck);border:1px solid var(--line);border-radius:.5rem;padding:.7rem .8rem;margin-top:.6rem}}:focus-visible{{outline:3px solid var(--d1);outline-offset:2px}}
table{{width:100%;border-collapse:collapse}}th,td{{text-align:left;padding:.5rem .4rem;border-bottom:1px solid var(--line)}}td:first-child{{overflow-wrap:anywhere}}td:nth-child(2),td:nth-child(4),th{{white-space:nowrap}}th{{color:var(--soft);font-size:.9rem}}
@media (max-width:40rem){{thead{{display:none}}tr{{display:block;padding:.5rem 0;border-bottom:1px solid var(--line)}}td{{display:inline;border:0;padding:0;color:var(--soft)}}td:first-child{{display:block;color:var(--ink);font-weight:600}}td:not(:first-child):not(:last-child)::after{{content:" · "}}}}
</style></head><body><main>
<nav><a href="../">← {tr('back')}</a><div><button data-lang="es" aria-pressed="true">ES</button><button data-lang="en" aria-pressed="false">EN</button><button data-lang="pt" aria-pressed="false">PT</button></div></nav>
<h1>{tr('title')}</h1>
<p>{tr('sub', v=e(version), t=len(rows), a=n['Switch 1'], b=n['Switch 2'])}</p><p>{tr('key')}</p><p class="soft">{tr('ed')}</p><p class="soft">{tr('other')}</p>
<p><a id="rep" href="https://3decker-nx-reports.3deckertool.workers.dev/compat?lang=es">{tr('rep')}</a></p>
<input id="q" type="search" aria-label="{L['es']['q']}" placeholder="{L['es']['q']}"><div><button data-f="" aria-pressed="true">{tr('all')}</button><button data-f="1" aria-pressed="false">Switch 1</button><button data-f="2" aria-pressed="false">Switch 2</button></div>
<p class="soft" id="n" aria-live="polite"></p><p id="none" hidden>{tr('none')}</p>
<table><thead><tr><th>{tr('game')}</th><th>{tr('con')}</th><th>{tr('ver')}</th><th>{tr('stat')}</th></tr></thead><tbody>
{body}
</tbody></table></main>
<script>(function(){{"use strict";var T={js},lang="es",f="",q=document.getElementById("q"),rows=[].slice.call(document.querySelectorAll("tbody tr"));
function all(s){{return [].slice.call(document.querySelectorAll(s))}}function fold(s){{return s.normalize("NFD").replace(/[\\u0300-\\u036f™®’']/g,"").toLowerCase()}}
rows.forEach(function(r){{r.n=fold(r.cells[0].textContent)}});
function filter(){{var v=fold(q.value.trim()),c=0;rows.forEach(function(r){{var ok=(!f||r.dataset.c===f)&&r.n.indexOf(v)>=0;r.hidden=!ok;if(ok)c++}});document.getElementById("n").textContent=T[lang].shown.replace("{{}}",c);document.getElementById("none").hidden=c>0}}
function draw(){{document.documentElement.lang=lang==="pt"?"pt-BR":lang;document.title="3decker-NX · "+T[lang].title;all("[data-l]").forEach(function(x){{x.hidden=x.dataset.l!==lang}});all("[data-s]").forEach(function(x){{x.textContent=T[lang][x.dataset.s]}});q.placeholder=T[lang].q;q.setAttribute("aria-label",T[lang].q);document.getElementById("rep").href="https://3decker-nx-reports.3deckertool.workers.dev/compat?lang="+lang;all("[data-lang]").forEach(function(b){{b.setAttribute("aria-pressed",b.dataset.lang===lang)}});filter()}}
all("[data-lang]").forEach(function(b){{b.onclick=function(){{lang=b.dataset.lang;draw();try{{history.replaceState(null,"","?lang="+lang)}}catch(e){{}}}}}});
all("[data-f]").forEach(function(b){{b.onclick=function(){{f=b.dataset.f;all("[data-f]").forEach(function(o){{o.setAttribute("aria-pressed",o===b)}});filter()}}}});
var w=(new URLSearchParams(location.search).get("lang")||navigator.language||"es").slice(0,2);lang=T[w]?w:"en";q.oninput=filter;draw()}})();</script></body></html>
'''
o = pathlib.Path(out); o.parent.mkdir(parents=True, exist_ok=True); o.write_text(page, encoding='utf-8', newline='\n')
print(len(rows), dict(n), dict(st), len(page))
