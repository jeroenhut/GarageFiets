"""Bundle the Garagefiets showroom into an offline HTML file. Python standard library only."""

import base64, json, re
from pathlib import Path

src = Path('web3d')
three = src / 'vendor/r187'
models = src / 'packs/rider'


def build(out):
    files = {
        'three-core': three / 'build/three.core.js',
        'three': three / 'build/three.module.js',
        'rider': src / 'rider.js',
        'atelier': src / 'atelier.js',
    }
    for name in ['anatomy', 'riderExport']:
        files[name] = src / (name + '.js')
    for module in ('loaders/GLTFLoader.js', 'utils/BufferGeometryUtils.js', 'utils/SkeletonUtils.js'):
        files['three/addons/' + module] = three / 'examples/jsm' / module
    scripts = {}
    for name, p in files.items():
        s = (
            p.read_text('utf8')
            .replace("from './three.core.js'", "from 'three-core'")
            .replace("from '../utils/", "from 'three/addons/utils/")
            .replace("from './rider.js'", "from 'rider'")
        )
        for mod in ['anatomy', 'riderExport']:
            s = s.replace("from './" + mod + ".js'", "from '" + mod + "'")
        if name == 'rider':
            s = s.replace("base=new URL('./packs/rider/',import.meta.url)", "base=window.bikes").replace(
                "new URL(file,base).href", "base[file]"
            )
        scripts[name] = s
    data = {
        name: 'data:model/gltf-binary;base64,' + base64.b64encode((models / name).read_bytes()).decode()
        for name in ['Cube_Ride.glb', 'Fenna.glb', 'Floris.glb', 'helmet.glb']
    }
    license_text = '\n'.join(
        p.read_text('utf8') for p in (three / 'LICENSE', src / 'packs/rezvivo/LICENSE.txt', models / 'GPL-3.txt')
    )
    html = src.joinpath('atelier.html').read_text('utf8')
    boot = """<script>
window.bikes=%s;
const imports={};
for(const [id,s] of Object.entries(%s))imports[id]=URL.createObjectURL(new Blob([s],{type:'text/javascript'}));
const map=document.createElement('script');map.type='importmap';map.textContent=JSON.stringify({imports});document.head.append(map);
</script>""" % (json.dumps(data), json.dumps(scripts).replace('<', '\\u003c'))
    html = re.sub('<script type="importmap">.*?</script>', lambda _: boot, html)
    html = html.replace('src="./atelier.js"></script>', ">import 'atelier';</script>")
    Path(out).write_text(
        html
        + '\n<!-- Adapted REZVIVO rider and helmet. Garagefiets 12.7.\n'
        + license_text.replace('--', '- -')
        + '-->',
        'utf8',
    )


if __name__ == '__main__':
    build('Cube-Attain-12.7.html')
