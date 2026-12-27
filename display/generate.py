"""Generate LVGL resources and check the browser preview from the same layout."""
import io
import json
import os
from pathlib import Path
from PIL import Image
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parent
src = (root.parent / 'ActionOS_Display.html').read_text(encoding='utf-8')
out = root / 'main'
def read(name):
    return json.JSONDecoder().raw_decode(src.split('const '+name+'=')[1].lstrip())[0]

menu, codes = read('menu'), read('demoCodes')
assert len(menu) == len(codes) == 19
(root/'menu.js').write_text('const menu='+json.dumps(menu)+',demoCodes='+json.dumps(codes)+';\n')
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv('CHROME'))
    page = browser.new_page(viewport={'width':1024, 'height':600})
    page.goto((root/'index.html').as_uri())
    page.wait_for_selector('button', timeout=5000)
    for i,name in enumerate(['home','inner']):
        page.evaluate('show('+str(i)+')')
        # A locator screenshot captures overlapping siblings too. Isolate the
        # artwork, including the static dock on Home, before exporting RGB565.
        page.evaluate("document.querySelector('section').hidden=true")
        assert page.locator('section').is_hidden()
        image = Image.open(io.BytesIO(page.locator('#art').screenshot())).convert('RGB')
        page.evaluate("document.querySelector('section').hidden=false")
        if i:
            assert max(image.crop((48,100,975,560)).convert('L').getdata()) < 190, "Unexpected foreground in inner background"
        if not i: image.save(root / 'home-preview.png')
        assert image.size == (1024,600)
        # Little-endian RGB565 for the panel
        rgb = bytearray()
        for r,g,b in image.getdata():
            rgb.extend((((g&28)<<3)|(b>>3), (r&248)|(g>>5)))
        (out/(name+'.bin')).write_bytes(rgb)
    ids = list(range(9))+[offset+i for offset in (10,30,50,70) for i in range(19)]+list(range(90,96))
    layouts = page.evaluate('ids=>ids.map(layout)',ids)
    for i,heading in enumerate(['Demo menu','News','Review LinkedIn post','Meenakshi Temple','Curd rice','Recent activity','ActionOS Connect']):
        page.evaluate('show(0)')
        page.locator('button').nth(i).click(timeout=3000)
        assert heading in page.locator('section').inner_text()
    page.screenshot(path=str(root/'connect-preview.png'))
    for k in range(19):
        page.evaluate('show(4+Math.floor('+str(k)+'/4))')
        page.locator('button').nth(k%4).click(timeout=3000)
        assert 'Rs. '+str(menu[k][3]+30) in page.locator('section').inner_text()
        page.locator('button').last.click()
        assert page.locator('section svg').count()==1
        page.locator('button').last.click()
        assert 'Demo complete' in page.locator('section').inner_text()
    page.evaluate('show(0)')
    page.evaluate('show(3)')
    assert 'Idiyappam' in page.locator('section').inner_text()
    page.evaluate('show(4)')
    page.screenshot(path=str(root/'menu-preview.png'))
    browser.close()

with (out/'layout.inc').open('w',encoding='ascii') as f:
    print('// Generated from ui.js by generate.py',file=f)
    print('static const char *const qr_bits[] = {',file=f)
    setup = json.loads((root/'setup.js').read_text().split('=',1)[1].strip().rstrip(';'))
    for code in codes+[setup['bits']]:
        assert all(len(row)==len(code.split()) for row in code.split()) and len(code.split()) in (33,37)
        print(json.dumps(code.replace(' ',''))+',',file=f)
    print('};\nstatic const node_t nodes[] = {',file=f)
    ranges=[]
    pos=0
    for key,nodes in zip(ids,layouts):
        ranges.append((key,pos,len(nodes)))
        for n in nodes:
            x,y,w,h=[n[k] for k in ('x','y','w','h')]
            assert 0<=x<x+w<=1024 and 0<=y<y+h<=600
            if n.get('to',-1)>=0:
                assert n['to'] in ids and h>=48
            fields=[x,y,w,h,n.get('size',0),n.get('align',0),n.get('to',-1),n.get('qr',-1),'0x'+(n.get('fg') or n.get('bg') or '0'),json.dumps(n.get('label',''))]
            print('    {'+', '.join(map(str,fields))+'},',file=f)
        pos+=len(nodes)
    print('};\nstatic const struct { unsigned start, count; } pages[] = {',file=f)
    for key,start,count in ranges:
        print(f'    [{key}] = {{{start}, {count}}},',file=f)
    print('};',file=f)
print('Checked',len(ids),'layouts and all 19 checkout flows')
