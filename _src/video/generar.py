"""Genera los planos de un guion con modelos de video de OpenRouter.

  python generar.py modelos                               lista modelos y precios (sin clave)
  python generar.py plan   guiones/primera_compra.json    muestra planos y costo (no envía nada)
  python generar.py crear  guiones/primera_compra.json --max-usd 1 --plano P4_puerta --modelo alibaba/wan-3.0

«crear» COBRA. Lee la clave de OPENROUTER_API_KEY, nunca la guarda, y no envía nada si el costo
estimado pasa de --max-usd. Cada trabajo deja un recibo .json: si se corta, el mismo comando lo retoma.
"""
import argparse, base64, json, os, sys, time, urllib.error, urllib.request
from pathlib import Path

ORIGIN = 'https://openrouter.ai'
API = ORIGIN + '/api/v1/videos'
HERE = Path(__file__).resolve().parent
sys.stdout.reconfigure(encoding='utf-8'); sys.stderr.reconfigure(encoding='utf-8')


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a): return None      # la clave no sale de openrouter.ai


OPEN = urllib.request.build_opener(NoRedirect).open


def http(url, key=None, body=None):
    if not url.startswith(API): sys.exit('URL inesperada de la API: ' + url[:80])
    h = {'Content-Type': 'application/json'}
    if key: h['Authorization'] = 'Bearer ' + key
    try:
        with OPEN(urllib.request.Request(url, json.dumps(body).encode() if body else None, h), timeout=180) as r: return r.read()
    except urllib.error.HTTPError as e: sys.exit(f'HTTP {e.code}: {e.read().decode(errors="replace")[:600]}')


def catalog(): return {m['id']: m for m in json.loads(http(API + '/models'))['data']}


def rate(m, res):
    """US$ por segundo sin audio, o None si el modelo no cobra por segundo."""
    p, res = m.get('pricing_skus') or {}, res.lower()
    if res in ('2k', '4k'):                          # sin precio propio para 2K o 4K no se estima
        p = {k: v for k, v in p.items() if k.endswith('_' + res) or (len(m['supported_resolutions']) == 1 and k == 'duration_seconds')}
    for k in (f'duration_seconds_without_audio_{res}', 'duration_seconds_without_audio', f'duration_seconds_{res}', 'duration_seconds'):
        if k in p: return float(p[k])
    for k in (f'cents_per_video_output_second_{res}', f'cents_per_second_output_{res}', 'cents_per_second_output'):
        if k in p: return float(p[k]) / 100


def plan(g, models, a):
    m = models.get(a.modelo or g['modelo']) or sys.exit('Ese modelo no está en el catálogo.')
    res = a.resolucion or g['resolucion']
    if res not in (m['supported_resolutions'] or []): sys.exit(f'{m["id"]} acepta {m["supported_resolutions"]}, no {res}.')
    if g['formato'] not in (m['supported_aspect_ratios'] or []): sys.exit(f'{m["id"]} no acepta {g["formato"]}.')
    usd = rate(m, res)
    if usd is None: sys.exit(f'{m["id"]} no publica un precio por segundo: no puedo limitar el gasto.')
    jobs = []
    for s in g['planos']:
        if a.plano and s['id'] != a.plano: continue
        secs = min((d for d in m['supported_durations'] if d >= s['segundos']), default=None) or sys.exit(f'{s["id"]}: duración no disponible.')
        jobs.append((s, secs, secs * usd))
    if not jobs: sys.exit('No hay ningún plano con ese id.')
    return m, res, jobs


def data_url(p):
    return 'data:image/%s;base64,%s' % ('png' if p.suffix == '.png' else 'jpeg', base64.b64encode(p.read_bytes()).decode())


def body(g, base, m, res, s, secs):
    b = {'model': m['id'], 'prompt': s['prompt'] + '\n\n' + g['estilo'], 'duration': secs, 'resolution': res, 'aspect_ratio': g['formato']}
    if m.get('generate_audio'): b['generate_audio'] = False
    frames = [{'type': 'image_url', 'image_url': {'url': data_url(base / s[k])}, 'frame_type': t}
              for k, t in (('inicio', 'first_frame'), ('fin', 'last_frame')) if s.get(k) and t in (m['supported_frame_images'] or [])]
    if frames: b['frame_images'] = frames
    return b


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('accion', choices=['modelos', 'plan', 'crear']); ap.add_argument('guion', nargs='?', type=Path)
    ap.add_argument('--modelo'); ap.add_argument('--resolucion'); ap.add_argument('--plano')
    ap.add_argument('--max-usd', type=float); ap.add_argument('--salida', type=Path, default=HERE / 'salida')
    a = ap.parse_args()
    models = catalog()
    if a.accion == 'modelos':
        for i, m in sorted(models.items()):
            r = {x: rate(m, x) for x in m['supported_resolutions'] or []}
            print(f'{i:38}', '  '.join(f'{k} US${v:.3f}/s' for k, v in r.items() if v is not None) or 'cobra por tokens u otra unidad')
        return
    if not a.guion: ap.error('falta el guion')
    g = json.loads(a.guion.read_text(encoding='utf-8')); base = a.guion.resolve().parent
    m, res, jobs = plan(g, models, a)
    total = sum(j[2] for j in jobs)
    for s, secs, usd in jobs:
        b = body(g, base, m, res, s, secs)
        print(f'{s["id"]:12} {secs}s  US${usd:.2f}  imágenes: {len(b.get("frame_images", []))}  prompt: {len(b["prompt"])} caracteres')
    print(f'{m["id"]} a {res}: US${total:.2f} estimados')
    if a.accion == 'plan': return print('Plan solamente: no se envió nada.')
    if a.max_usd is None or total > a.max_usd: sys.exit('No se envió nada: indica un --max-usd que cubra el costo estimado.')
    key = os.environ.get('OPENROUTER_API_KEY') or sys.exit('Falta OPENROUTER_API_KEY en esta terminal.')
    a.salida.mkdir(parents=True, exist_ok=True)
    for s, secs, _ in jobs:
        name = f'{a.guion.stem}-{s["id"]}-{m["id"].replace("/", "_")}-{res}'
        out, rec = a.salida / (name + '.mp4'), a.salida / (name + '.json')
        if out.exists(): print('ya existe', out.name); continue
        if rec.exists(): job = json.loads(rec.read_text())
        else:
            job = json.loads(http(API, key, body(g, base, m, res, s, secs))); rec.write_text(json.dumps({'id': job['id']}))
        for _ in range(120):
            st = json.loads(http(f'{API}/{job["id"]}', key))
            if st['status'] == 'completed': break
            if st['status'] in ('failed', 'cancelled', 'expired'):
                rec.unlink(); sys.exit(f'{s["id"]}: {st["status"]} {st.get("error", "")}')
            time.sleep(15)
        else: sys.exit('Sigue en cola. Repite el comando para retomarlo.')
        out.write_bytes(http(f'{API}/{job["id"]}/content?index=0', key))
        print('guardado', out, '| costo US$', (st.get('usage') or {}).get('cost', '?'))


main()
