import sys, os, json, time, urllib.request; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comun import *
from playwright.sync_api import sync_playwright
errs = []; P = lambda *a: print(*a, flush=True)

def cuenta(tel_dig, pin='123456'):
    req = urllib.request.Request('http://127.0.0.1:8780/auth/v1/signup', data=json.dumps({'email': tel_dig + '@cargaya.app', 'password': pin, 'data': {}}).encode(), headers={'content-type': 'application/json'})
    urllib.request.urlopen(req).read()
    return sql("select id::text from auth.users where email=%s", (tel_dig + '@cargaya.app',))[0][0]

def J(**k): return json.dumps(k)
ms = int(time.time() * 1000)
reset(); hacer_admin('584141111111')
vt = cuenta('584125550001'); vr = cuenta('584125550002'); ct = cuenta('584145551020'); cr = cuenta('584145551030')
sql("insert into vendedores(id,data) values (%s,%s),(%s,%s)", (vt, J(id=vt, nombre='Prueba Vendedor', tel='584125550001'), vr, J(id=vr, nombre='Real Andino', tel='584125550002')))
sql("insert into compradores(id,data,owner) values ('TEST01',%s,%s),('REAL01',%s,%s)", (J(id='TEST01', nombre='Prueba Comprador', owner=ct), ct, J(id='REAL01', nombre='Rosa Real', owner=cr), cr))
sql("insert into carretilleros(id,data,vendedor) values ('K1',%s,%s),('K2',%s,%s),('K3',%s,%s)", (J(id='K1', nombre='Kprueba1', vendedor=vt), vt, J(id='K2', nombre='Kprueba2', vendedor=vt), vt, J(id='K3', nombre='Kreal', vendedor=vr), vr))
for i, (v, p) in enumerate([(vt, 'TEST01'), (vr, 'TEST01'), (vr, 'REAL01')], 1):
    sql("insert into despachos(id,data) values (%s,%s)", (f'D{i}', J(id=f'D{i}', vendedor=v, placa=p, estado='en_ruta', desc='Papa', bultos=2, t={'creado': ms - i * 1000})))
sql("insert into pagos(id,data) values ('P1',%s)", (J(id='P1', vendedor=vt, estado='pendiente', t=ms),))
cnt = lambda: {t: sql(f"select count(*) from {t}")[0][0] for t in ['auth.users', 'vendedores', 'compradores', 'carretilleros', 'despachos', 'pagos']}
P('antes:', cnt())

with sync_playwright() as p:
    b = p.chromium.launch()
    cA, A = ctx(b, 'A', URL + 'admin.html', errs); (None if os.environ.get('MOVIL') else A.set_viewport_size({'width': 1100, 'height': 900}))
    A.fill('#lTel', '0414-1111111'); A.fill('#lPin', '999999'); A.click('#lGo'); A.wait_for_timeout(2000)
    A.click('#nav button[data-v=usuarios]'); A.wait_for_timeout(1500)
    P('filtros:', [x.strip() for x in A.locator('[data-uf]').all_inner_texts()])
    P('botones eliminar:', A.locator('[data-udel]').count(), '| admin sin botón:', 'tú' in A.locator('.item:has-text("0414-111-1111")').inner_text() and A.locator('.item:has-text("0414-111-1111") [data-udel]').count() == 0)
    A.evaluate("document.getElementById('toast').style.visibility='hidden'"); A.screenshot(path='/tmp/usr_lista.png', full_page=True)
    # 1) buscar y eliminar al comprador de prueba SIN borrar su historial
    A.fill('#usrQ', 'test01'); A.wait_for_timeout(600); P('búsqueda test01:', A.locator('.list .item').count())
    A.locator('[data-udel]').first.click(); A.wait_for_timeout(400)
    P('confirmación:', A.locator('.card:has(#usrDelOk)').inner_text().split('\n')[0:3])
    A.screenshot(path='/tmp/usr_conf.png', full_page=True); A.evaluate("document.getElementById('toast').style.visibility=''")
    A.uncheck('#usrConDatos'); A.wait_for_timeout(200)
    A.click('#usrDelOk'); A.wait_for_timeout(1500); P('toast 1:', A.locator('#toast').inner_text())
    P('tras borrar comprador:', cnt(), '| D1,D2 siguen:', sql("select count(*) from despachos where id in ('D1','D2')")[0][0])
    # 2) seleccionar al vendedor de prueba y eliminarlo CON sus datos
    A.fill('#usrQ', ''); A.wait_for_timeout(500); A.click('[data-uf=vendedor]'); A.wait_for_timeout(300)
    A.locator('.item:has-text("Prueba Vendedor") [data-usel]').check(); A.wait_for_timeout(300)
    P('botón múltiple:', A.locator('#usrDelSel').inner_text())
    A.click('#usrDelSel'); A.wait_for_timeout(400); P('marcado por defecto:', A.is_checked('#usrConDatos'))
    A.click('#usrDelOk'); A.wait_for_timeout(1800); P('toast 2:', A.locator('#toast').inner_text())
    P('tras borrar vendedor:', cnt())
    P('quedan:', sql("select id from despachos order by id"), sql("select id from carretilleros order by id"), sql("select id from compradores"))
    P('lista vendedores ahora:', A.locator('.list .item').count(), [x.split('\n')[0] for x in A.locator('.list .item').all_inner_texts()])
    A.click('#nav button[data-v=mercado]'); A.wait_for_timeout(800)
    P('actividad:', [l for l in A.locator('.log').inner_text().split('\n') if 'eliminó' in l])
    P('panel sin D1:', A.evaluate("!S.despacho.D1 && !S.vendedor['"+vt+"'] && !S.carretillero.K1"))
    A.screenshot(path='/tmp/usr_fin.png', full_page=True)
    # 3) la cuenta eliminada ya no entra
    cV, V = ctx(b, 'V', URL + 'vendedor.html', errs)
    if V.locator('[data-modo=entrar]').count(): V.click('[data-modo=entrar]')
    V.fill('#lTel', '0412-5550001'); V.fill('#lPin', '123456'); V.click('#lGo'); V.wait_for_timeout(1500)
    P('vendedor borrado entra a su panel:', V.locator('#nav button').count() > 0)
    # 4) la base no deja a un no-admin usar la función
    P('auth de borrados:', sql("select count(*) from auth.users where id::text in (%s,%s)", (vt, ct))[0][0])
    P('ERRORES:', [e for e in errs if 'Invalid login' not in e and '400' not in e])
