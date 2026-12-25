import fs from 'node:fs';

const read = name => fs.readFileSync(new URL(name, import.meta.url), 'utf8');
const three = read('../lantern-lane-visual-v03/vendor/three.module.min.js');
const licence = read('../lantern-lane-visual-v03/vendor/THREE-LICENSE.txt');
const main = read('./viewer.mjs').replace("import * as T from 'three';",
  "const T = await import(URL.createObjectURL(new Blob([document.querySelector('#three').textContent], {type:'text/javascript'})));");
const model = fs.readFileSync(new URL('./Seafood.glb', import.meta.url)).toString('base64');
const worker = fs.readFileSync(new URL('./Worker.glb', import.meta.url)).toString('base64');
const script = '<script type="text/plain" id="three">' + three.replaceAll('</script', '<\\/script') + '</script>';
const html = read('./viewer.template.html')
  .replace('__GLB__', () => model)
  .replace('__WORKER__', () => worker)
  .replace('<script type="module">__VIEWER__</script>', () => script + '\n<script type="module">' + main + '</script>');
fs.writeFileSync(new URL('./Seafood-Explore.html', import.meta.url), html.replace('<!DOCTYPE html>', '<!DOCTYPE html>\n<!--\n' + licence + '\n-->'));
