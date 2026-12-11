"""Record real browser use with captions; never substitute canned model answers."""
import json
import os
from pathlib import Path
import time
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def main():
    credentials = json.loads((ROOT/'.runtime/browser-login.json').read_text())
    results = json.loads((ROOT/'reports/evaluation-results.json').read_text(encoding='utf-8'))
    if results['status'] != 'completed':
        raise RuntimeError('Wait for the real benchmark before recording its results.')
    install = json.loads((ROOT/'reports/final-offline-install.json').read_text(encoding='utf-8'))
    if install['exit_code'] or install.get('tests_exit_code') or install.get('smoke_exit_code'):
        raise RuntimeError('Installation verification must pass before the demo.')
    out = ROOT/'output/demo-raw'
    out.mkdir(exist_ok=True,parents=True)
    url = os.environ.get('STATUTE_BROWSER_URL','http://127.0.0.1:8000')
    scenes = []
    with sync_playwright() as pw:
        executables = list((Path(os.environ['LOCALAPPDATA'])/'ms-playwright').glob('chromium-*/chrome-win/chrome.exe'))
        browser = pw.chromium.launch(executable_path=str(executables[-1]) if executables else None)
        context = browser.new_context(viewport={'width':1440,'height':900}, record_video_dir=str(out), record_video_size={'width':1440,'height':900})
        page = context.new_page()
        started = time.monotonic()
        def caption(text):
            page.evaluate('''text => {let e=document.getElementById('demo-caption');if(!e){e=document.createElement('div');e.id='demo-caption';document.body.appendChild(e);}e.textContent=text;Object.assign(e.style,{position:'fixed',bottom:'12px',left:'24px',right:'24px',padding:'14px 20px',background:'#123b36',color:'white',font:'20px/1.4 system-ui',zIndex:99999,borderRadius:'8px',boxShadow:'0 4px 24px #0004'});}''',text)
            scenes.append({'seconds':round(time.monotonic()-started,2),'caption':text})
            print(text,flush=True)
        def hold(seconds):
            page.wait_for_timeout(seconds*1000)
        page.set_content('<html><body style="font:24px/1.5 system-ui;background:#f6f4ed;color:#173c35;padding:70px"><p>ARUSHI · AI ENGINEERING PRACTICAL</p><h1>Statute Desk 1.0.0</h1><p>Cited research from the loaded Indian IT and data protection corpus.</p><p>This recording uses the real local app, corpus, model and saved verification evidence.</p><p>Captions explain each step. No simulated answers.</p></body></html>')
        caption('Install, inspect sources, research, save a matter, print a note and measure the real model.')
        hold(16)
        # Explicitly identify saved installation evidence rather than pretending it is a live terminal.
        import html
        log=(ROOT/'.runtime/final-offline-install.log').read_text(encoding='utf-8',errors='replace')
        tail='\n'.join(log.splitlines()[-14:])
        page.set_content('<html><body style="font:22px/1.5 system-ui;padding:40px;background:#f6f4ed;color:#173c35"><h1>Recorded installation evidence</h1><p>Fresh ZIP extraction and isolated virtual environment on this Windows machine. Package and retrieval-model network access disabled; Python 3.11 and the separate LLM service are prerequisites.</p><pre style="font:20px/1.5 monospace">powershell -ExecutionPolicy Bypass -File .\\install.ps1 -Username associate\n.\\start.ps1</pre><p>Measured installer time: '+str(install['elapsed_seconds'])+' seconds. Account login, library and health checks passed.</p><pre style="font:13px/1.4 monospace;white-space:pre-wrap">'+html.escape(tail)+'</pre></body></html>')
        caption('Saved output from the actual offline installation test. This is evidence playback, not a live installer.')
        hold(35)
        page.goto(url+'/login')
        caption('Each installation creates its own account and session secret. There is no shipped default password.')
        page.locator('#username').fill(credentials['username'])
        page.locator('#password').fill(credentials['password'])
        hold(5)
        page.get_by_role('button',name='Sign in',exact=True).click()
        hold(10)
        page.goto(url+'/library')
        caption('The preloaded corpus contains both Acts and two official rule sets. Original sources remain available.')
        hold(18)
        page.goto(url+'/library/DPDP%20Act')
        caption('Browse the section tree, then inspect full text and source metadata before relying on a provision.')
        page.mouse.wheel(0,450)
        hold(18)
        page.goto(url+'/threads')
        page.locator('#name').fill('Data incident — demo research')
        page.get_by_role('button',name='Create thread').click()
        tid=page.url.rsplit('/',1)[-1]
        caption('Research threads collect saved questions, source snapshots and pinned provisions for one matter.')
        hold(12)
        page.goto(url+'/')
        page.locator('#question').fill('How much fine can a company face for a data leak under the new privacy law?')
        caption('A real local Qwen 7B request follows. CPU inference takes around two minutes here; no answer is prefilled.')
        hold(5)
        question_started=time.monotonic()
        page.get_by_role('button',name='Search & Answer').click(timeout=310000)
        page.get_by_text('Citation-checked Answer',exact=True).wait_for(timeout=310000)
        question_elapsed=round(time.monotonic()-question_started,2)
        caption('The model selected retrieved passage IDs. The server rendered exact source text and validated its citations.')
        hold(25)
        if page.get_by_role('button',name='Save answer',exact=True).count():
            select=page.get_by_label('Research thread',exact=True)
            if select.count():select.select_option(tid)
            page.get_by_role('button',name='Save answer',exact=True).click()
        page.goto(url+'/library/DPDP%20Act/Schedule')
        caption('The Schedule preserves the breach and monetary limit together. Open the original PDF to check table formatting.')
        if page.locator('#pin-thread').count():page.locator('#pin-thread').select_option(tid)
        page.get_by_role('button',name='Pin section',exact=True).click()
        hold(18)
        page.goto(url+'/')
        page.locator('#question').fill('How do you bake a sourdough bread starter at home?')
        page.get_by_role('button',name='Search & Answer').click(timeout=310000)
        page.get_by_text('Not found in the loaded Acts',exact=True).wait_for(timeout=310000)
        caption('An unsupported question returns an honest refusal and the closest retrieved provisions.')
        hold(18)
        page.goto(url+f'/threads/{tid}/note')
        caption('The printable note contains the actual saved answer, exact cited text and pinned source snapshots.')
        hold(15)
        page.emulate_media(media='print')
        hold(8)
        page.emulate_media(media='screen')
        page.goto(url+f'/evaluation/{results["run_id"]}')
        caption('All 40 held-out questions ran against the real model. Failures and service errors remain visible in the measured results.')
        hold(25)
        page.mouse.wheel(0,650)
        hold(12)
        page.goto(url+'/status')
        caption('Status shows model availability and latency. Source fidelity does not establish legal currency or complete legal analysis.')
        hold(18)
        # Keep a readable 6.5 minute recording when the actual model runs faster than expected.
        remaining=390-(time.monotonic()-started)
        if remaining>0:
            page.goto(url+f'/threads/{tid}')
            caption('Review the cited bare text and current commencement/amendment status before using research in a matter.')
            while remaining>0:
                hold(min(remaining,30)); remaining=390-(time.monotonic()-started)
        video=page.video
        duration=round(time.monotonic()-started,2)
        context.close()
        destination=ROOT/'output/statute-desk-1.0.0-demo.webm'
        video.save_as(str(destination))
        browser.close()
    (ROOT/'reports/demo-recording.json').write_text(json.dumps({'file':destination.name,'elapsed_seconds':duration,'question_elapsed_seconds':question_elapsed,'scenes':scenes,'installation_segment':'Recorded actual installation log, explicitly labeled evidence playback; live browser use follows.','audio':'No narration; on-screen captions.'},indent=2),encoding='utf-8')
    print(str(destination),flush=True)


if __name__=='__main__':
    main()
