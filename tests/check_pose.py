"""Optional browser regression. Install Playwright and Chromium first.
Run python -m tests.check_pose from the program folder. Set CHROME to
select an existing Chromium binary. All browser resources are local.
"""

from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
from threading import Thread
from playwright.sync_api import sync_playwright


def main():
    root = Path(__file__).resolve().parents[1]
    check = (root / 'tests/pose.js').read_text('utf8')
    with ThreadingHTTPServer(('127.0.0.1', 0), partial(SimpleHTTPRequestHandler, directory=root / 'web3d')) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(
                    executable_path=os.getenv('CHROME'),
                    args=['--enable-unsafe-swiftshader', '--use-angle=swiftshader', '--no-proxy-server'],
                )
                page = browser.new_page(viewport={'width': 640, 'height': 480})
                page.goto(f'http://127.0.0.1:{server.server_port}/atelier.html')
                page.wait_for_function('!!window.atelier')
                for kind in ['man', 'vrouw']:
                    page.evaluate('async t=>{atelier.pose(0,0,0);await atelier.choose(t)}', kind)
                    result = page.evaluate(check.rstrip().rstrip(';'))
                    print(kind, result, flush=True)
                    assert max(result[k] for k in ('errorFoot', 'errorGrip', 'leg', 'arm')) < 0.0001
                    assert 55 < result['minKnee'] < result['maxKnee'] < 165 and result['minElbow'] > 90
                    assert result['meshes'] == 1  # één tekenopdracht
                browser.close()
        finally:
            server.shutdown()


if __name__ == '__main__':
    main()
