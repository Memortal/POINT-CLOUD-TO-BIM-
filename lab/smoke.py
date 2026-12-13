import sys
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b=p.chromium.launch(args=['--no-sandbox'])
    t=b.new_page(viewport={'width':1440,'height':930})
    errors=[]
    t.on('pageerror',lambda e:errors.append(str(e)))
    t.on('response',lambda r:errors.append(r.url) if r.status>=400 else None)
    t.goto(sys.argv[1] if len(sys.argv)>1 else 'http://127.0.0.1:8000/')
    t.wait_for_function("document.querySelector('#status').textContent.includes('213,066')",timeout=60000)
    assert 220<t.locator('canvas').bounding_box()['height']<800
    t.screenshot(path='/tmp/screen.png')
    for i in range(8):t.locator('#timeline button').nth(i).click()
    for k in 'plan front section iso persp fit scan ref solo solo measure'.split():t.click('#'+k)
    t.mouse.click(500,300);t.mouse.click(600,300)
    assert t.inner_text('#hint').endswith(' m')
    for k in ['Room','Wall','Opening','Structure','Residual']:t.select_option('#schedule',k)
    t.select_option('#mode','-auto')
    t.wait_for_function("document.querySelector('#tree').textContent.includes('Room · 8')")
    t.click('#plan')
    t.locator('#timeline button').nth(2).click()
    if len(sys.argv)==1:
        t.click('#local summary');t.click('#rebuild')
        t.wait_for_selector('#message button')
    print(t.inner_text('#audit'),errors)
    assert not errors
    b.close()
