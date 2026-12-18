"""Serve the app locally and simulate a new release without changing deployed files."""
import http.server
import json
import shutil
import threading
from pathlib import Path
from playwright.sync_api import sync_playwright

current = json.loads(Path('version.json').read_text())['version']
dictionary = json.loads(Path('dictionary.json').read_text())
html = Path('index.html').read_text()
assert '<footer>v' + current + '・' in html
server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), http.server.SimpleHTTPRequestHandler)
threading.Thread(target=server.serve_forever, daemon=True).start()
url = f'http://127.0.0.1:{server.server_port}/index.html'

def run(p, engine):
    exe = shutil.which('chromium') if engine.name == 'chromium' else engine.executable_path
    browser = engine.launch(executable_path=exe)
    page = browser.new_page(**p.devices['iPhone 13'])
    requests, dialogs, errors = [], [], []
    page.on('request', lambda r: requests.append(r.url))
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('dialog', lambda d: (dialogs.append(d.message), d.dismiss()))
    def ready():
        page.wait_for_selector('#imagefile:enabled', state='attached', timeout=30000)
    def old(route):
        route.fulfill(content_type='text/html; charset=utf-8',
                      body=html.replace('<footer>v'+current+'・', '<footer>v1.0.0・'))
    # Simulate a cached page opening while a newer build is published.
    page.route(url+'?old', old)
    page.goto(url+'?old')
    page.wait_for_url('**/*_auto=*', timeout=30000)
    ready()
    assert page.inner_text('footer').startswith('v'+current+'・')
    assert '端末保存済み' in page.inner_text('#dictionaryinfo')
    page.evaluate("()=>persist('learn',{kind:'test',id:123})")
    page.route(url+'?resume', old)
    page.route('**/version.json*', lambda route: route.abort())
    page.goto(url+'?resume')
    ready()
    assert page.url.endswith('?resume')
    page.unroute('**/version.json*')
    page.evaluate("()=>window.dispatchEvent(new PageTransitionEvent('pageshow',{persisted:true}))")
    page.wait_for_url('**/*_auto=*', timeout=30000)
    ready()
    assert page.evaluate("()=>request(db.transaction('learn').objectStore('learn').count())")==1
    if dictionary['schema']==2:
        pages=[u for u in requests if '/dictionary-pages/' in u]
        assert len(pages)==len(dictionary['image_pages']), (len(pages),len(dictionary['image_pages']))
        assert not any('/dictionary.png' in u for u in requests),requests
    else:
        assert sum('/dictionary.png' in u for u in requests)==1, requests
    # Editing while the version request is in flight must prevent navigation.
    def update(route):
        page.evaluate("()=>document.dispatchEvent(new Event('input'))")
        route.fulfill(json={'version':'99.0.0'})
    page.route('**/version.json*', update)
    before=page.url
    with page.expect_response('**/version.json*'):
        page.evaluate("()=>document.dispatchEvent(new Event('visibilitychange'))")
    page.wait_for_timeout(500)
    assert before==page.url and not dialogs and not errors, (dialogs,errors)
    browser.close()
    print(engine.name, 'silent update, resume, offline, editing, cache and learning OK',flush=True)

with sync_playwright() as p:
    for engine in (p.chromium,p.webkit):
        run(p,engine)
server.shutdown()
