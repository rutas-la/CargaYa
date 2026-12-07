import sys, os, json, time, subprocess; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comun import *
from playwright.sync_api import sync_playwright
errs = []; P = lambda *a: print(*a, flush=True)
SQLF = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'v2', 'carretilleros-numero.sql')
correr = lambda: subprocess.run(['psql', '-q', '-h', '127.0.0.1', '-U', 'postgres', '-d', 'cy2', '-f', SQLF], env={**os.environ, 'PGPASSWORD': 'pg'}, capture_output=True, text=True).stderr.strip()
nums = lambda: sql("select coalesce(data->>'nombre',''), data->>'num', vendedor is not null from carretilleros order by data->>'num'")

# Estado viejo: cada vendedor numeraba desde 01
sql("drop trigger if exists carr_num on carretilleros; drop index if exists carretilleros_num_unico; drop sequence if exists carretillero_num_seq")
reset()
with sync_playwright() as p:
    b = p.chromium.launch()
    cA, A = ctx(b, 'A', URL + 'vendedor.html', errs)
    A.fill('#lNombre', 'Andino'); A.fill('#lProd', 'Papa'); A.fill('#lTel', '0412-5550001'); A.fill('#lPin', '123456'); A.click('#lGo'); A.wait_for_timeout(1800)
    cB, B = ctx(b, 'B', URL + 'vendedor.html', errs)
    B.fill('#lNombre', 'Frutas Coche'); B.fill('#lProd', 'Piña'); B.fill('#lTel', '0412-5550002'); B.fill('#lPin', '123456'); B.click('#lGo'); A.wait_for_timeout(1800)
    va = sql("select id from vendedores where data->>'nombre'='Andino'")[0][0]; vb = sql("select id from vendedores where data->>'nombre'='Frutas Coche'")[0][0]
    for i, (v, nom, num) in enumerate([(va, 'José', '01'), (va, 'Luis', '02'), (vb, 'Pedro', '01')]):
        sql("insert into carretilleros(id,data) values (%s,%s)", (f'KOLD{i}', json.dumps({'id': f'KOLD{i}', 'vendedor': v, 'nombre': nom, 'num': num, 'creado': int(time.time() * 1000) + i})))
    P('antes:', nums())
    P('sql 1:', correr() or 'sin errores'); P('después:', nums())
    P('sql 2 (repetido):', correr() or 'sin errores'); P('sin cambios:', nums())
    # alta desde la app: cada vendedor recibe el siguiente número del mercado
    for pg, nom in [(B, 'Carlos'), (A, 'Rafa')]:
        pg.reload(); pg.wait_for_timeout(1500); pg.click('#nav button[data-v=misCarr]'); pg.wait_for_timeout(500)
        pg.fill('#kNom', nom); pg.click('#kAdd'); pg.wait_for_timeout(1500); P(nom, '→ toast:', pg.locator('#toast').inner_text())
    P('tras altas:', nums())
    P('lista de B:', [x.split('\n')[0] for x in B.locator('.card:has(h2:has-text("Mis carretilleros")) .item').all_inner_texts()])
    B.locator('.card:has(h2:has-text("Mis carretilleros")) .item').first.screenshot(path='/tmp/kn_item.png')
    # la base no deja números repetidos ni cambiarlos
    sql("insert into carretilleros(id,data) values ('KDUP', %s)", (json.dumps({'id': 'KDUP', 'vendedor': vb, 'nombre': 'Duplicado', 'num': '001'}),))
    P('duplicado recibe:', sql("select data->>'num' from carretilleros where id='KDUP'")[0][0])
    sql("update carretilleros set data=jsonb_set(data,'{num}','\"999\"') where id='KOLD0'")
    P('no se puede cambiar:', sql("select data->>'num' from carretilleros where id='KOLD0'")[0][0])
    P('actividad:', [r[0] for r in sql("select m from actividad where m like '%%ahora es el%%' order by 1")])
    P('ERRORES:', errs)
