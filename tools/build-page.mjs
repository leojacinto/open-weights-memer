// Builds metadata/update/sys_ui_page + sys_public XML for x_snc_lf_ow_memer.do
// from content/walkthrough.md, reusing the MCP guide page's CSS, layout and script.
import fs from 'node:fs'
import path from 'node:path'
import crypto from 'node:crypto'
import { marked } from 'marked'

const ROOT = path.resolve(path.dirname(new URL(import.meta.url).pathname), '..')
const SRC = path.join(ROOT, 'content/walkthrough.md')
const MERMAID_SVG = path.join(ROOT, 'content/diagram/architecture.png')
const TPL = path.join(ROOT, 'tools/template')
const SCOPE_ID = JSON.parse(fs.readFileSync(path.join(ROOT, 'now.config.json'), 'utf8')).scopeId
const SCOPE = 'x_snc_lf_ow'
const srcDir = path.dirname(SRC)
const id = (seed) => crypto.createHash('md5').update(seed).digest('hex')

// ---- template pieces from the existing MCP guide page
const css = fs.readFileSync(path.join(TPL, 'style.css'), 'utf8')
const script = fs.readFileSync(path.join(TPL, 'page.js'), 'utf8')
const icons = JSON.parse(fs.readFileSync(path.join(TPL, 'icons.json'), 'utf8'))

// ---- markdown
let md = fs.readFileSync(SRC, 'utf8').replace(/\r\n/g, '\n')
const title = 'SN-Memer Lab Walkthrough'
md = md.replace(/^# .*\n+/, '')                                   // drop H1, used as page title
const svg = MERMAID_SVG ? `<img alt="End-to-end system architecture" src="data:image/png;base64,${fs.readFileSync(MERMAID_SVG).toString('base64')}"/>` : ''
md = md.replace(/```mermaid\n[\s\S]*?```/, 'MERMAID_PLACEHOLDER')

const slug = (t) => t.toLowerCase().replace(/<[^>]+>/g, '').replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 48)
const toc = [] // {lvl, id, text}
const used = new Set()
const renderer = {
  heading({ tokens, depth }) {
    const text = this.parser.parseInline(tokens)
    const plain = tokens.map((t) => t.raw ?? t.text ?? '').join('').replace(/\\(.)/g, '$1').replace(/[`*_]/g, '')
    let s = slug(plain) || 'sec'
    while (used.has(s)) s += '-x'
    used.add(s)
    if (depth === 2) toc.push({ lvl: 2, id: s, text: plain })
    if (depth === 3) toc.push({ lvl: 3, id: s, text: plain })
    return `<h${depth} id="${s}">${text}</h${depth}>\n`
  },
  image({ href, text }) {
    const file = path.resolve(srcDir, href)
    if (!fs.existsSync(file)) throw new Error('missing image ' + file)
    const ext = path.extname(file).slice(1).replace('jpg', 'jpeg')
    const b64 = fs.readFileSync(file).toString('base64')
    const alt = text.replace(/&amp;/g, '&').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;')
    return `<figure class="pic"><img alt="${alt}" src="data:image/${ext};base64,${b64}"/><figcaption>${alt}</figcaption></figure>`
  },
  link({ href, tokens }) {
    const inner = this.parser.parseInline(tokens)
    if (!/^https?:/.test(href)) return `<code>${inner.replace(/<\/?code>/g, '')}</code>` // repo-relative file, not hosted
    return `<a href="${href}" target="_blank" rel="noopener">${inner}</a>`
  },
  blockquote({ tokens }) {
    let body = this.parser.parse(tokens)
    body = body.replace(/<p>\[!(\w+)\]\s*/, (m, k) => `<p><b>${k[0] + k.slice(1).toLowerCase()}:</b> `)
    return `<div class="note">${body}</div>\n`
  },
  table({ header, rows }) {
    const cell = (c, tag) => `<${tag}>${this.parser.parseInline(c.tokens)}</${tag}>`
    return `<div class="tablewrap"><table>\n<tr>${header.map((c) => cell(c, 'th')).join('')}</tr>\n` +
      rows.map((r) => `<tr>${r.map((c) => cell(c, 'td')).join('')}</tr>`).join('\n') + '\n</table></div>\n'
  },
  hr() { return '' },
  br() { return '<br/>' },
}
marked.use({ renderer, gfm: true })
let html = marked.parse(md)
html = html.replace(/<p>MERMAID_PLACEHOLDER<\/p>/, svg ? `<figure class="pic diagram">${svg}</figure>` : '')
// Jelly trims whitespace beside inline tags; keep it as &#160; like the MCP guide does (not inside pre/figure)
html = html.split(/(<pre>[\s\S]*?<\/pre>|<figure[\s\S]*?<\/figure>)/).map((part, i) => i % 2 ? part : part
  .replace(/(<\/(?:strong|em|code|a|b)>)[ ]+(?=\S)/g, '$1&#160;')
  .replace(/(?<=\S)[ ]+(<(?:strong|em|code|a|b)[ >])/g, '&#160;$1')).join('')
html = html.replace(/<pre><code class="language-(\w+)">/g, '<pre><code>')
  .replace(/&nbsp;/g, '&#160;')
  .replace(/<br>/g, '<br/>')
  .replace(/\$\{/g, '&#36;{')   // Jelly would evaluate ${...}

// ---- project files: downloadable (data: URIs, so the app package carries them), public-safe copies
const SRC_ROOT = path.join(ROOT, 'content/files')
const FILES = [
  ['Act I: local fine-tune', [
    ['scripts/build_dataset.py', 'Builds the shared 3-slice dataset (train, val and the 10 held-out benchmark prompts).'],
    ['scripts/dataset_slice1_qa.py', 'Slice 1: ServiceNow Q&A with meme punchlines.'],
    ['scripts/dataset_slice2_fluent.py', 'Slice 2: Fluent / Now SDK TypeScript examples.'],
    ['scripts/dataset_slice3_tools.py', 'Slice 3: Build Agent tool-calling examples.'],
    ['scripts/train_qlora.py', 'QLoRA training on the RTX 3080 (4-bit NF4, BF16, completion-only loss).'],
    ['scripts/eval_model.py', 'Runs the held-out benchmark against the base model or the LoRA adapter.'],
    ['scripts/merge_and_export_ollama.py', 'Merges the adapter into the base weights and registers sn-memer in Ollama.'],
    ['scripts/test_ollama_api.py', 'Smoke test of the local OpenAI-compatible Ollama endpoint.'],
    ['scripts/ollama_byollm_proxy.py', 'Bearer-key proxy in front of local Ollama.'],
  ]],
  ['Act II: Vertex AI', [
    ['scripts/convert_to_vertex.py', 'Converts the ChatML dataset to Vertex AI SFT JSONL.'],
    ['scripts/launch_vertex_sft.py', 'Launches the Vertex AI supervised fine-tuning job.'],
    ['scripts/eval_vertex.py', 'Runs the same benchmark against the tuned Vertex endpoint.'],
    ['scripts/test_sa_rest_call.py', 'Checks a service account can call the tuned endpoint over raw REST.'],
  ]],
  ['Act III: Cloud Run gateway', [
    ['cloudrun_gateway/main.py', 'FastAPI gateway: roast and captions from the tuned model, cartoon art from gemini-2.5-flash-image.'],
    ['cloudrun_gateway/Dockerfile', 'Container image for Cloud Run.'],
    ['cloudrun_gateway/requirements.txt', 'Python dependencies for the gateway.'],
  ]],
]
const redact = (t) => t   // content/files is committed already sanitized; the check below enforces it
const esc = (t) => t.replace(/&/g, '&amp;').replace(/</g, '&lt;')
toc.push({ lvl: 2, id: 'project-files', text: 'Project files' })
let filesHtml = '<h2 id="project-files">Project files</h2>\n<p>Download the scripts behind each act. The Vertex project number and endpoint ID are replaced with&#160;<code>YOUR_PROJECT_NUMBER</code>&#160;and&#160;<code>YOUR_ENDPOINT_ID</code>.</p>\n'
let total = 0
for (const [group, items] of FILES) {
  toc.push({ lvl: 3, id: slug('files ' + group), text: group })
  filesHtml += `<h3 id="${slug('files ' + group)}">${esc(group)}</h3>\n<div class="tablewrap"><table>\n<tr><th>File</th><th>What it does</th><th>Download</th></tr>\n`
    for (const [rel, desc] of items) {
    const file = path.join(SRC_ROOT, rel)
    if (!fs.existsSync(file)) throw new Error('missing ' + file)
    const body = redact(fs.readFileSync(file, 'utf8'))
    if (/C:[\\/]+Users|\b\d{12}\b|\b\d{19}\b/.test(body)) throw new Error('unsanitized content (user path, project number or endpoint id) ' + rel)
    total += body.length
    const name = path.basename(rel)
    filesHtml += `<tr><td><code>${esc(rel)}</code></td><td>${esc(desc)}</td><td><a href="data:text/plain;charset=utf-8;base64,${Buffer.from(body).toString('base64')}" download="${name}">Download</a></td></tr>\n`
  }
  filesHtml += '</table></div>\n'
}
html += filesHtml
console.log('project files bytes', total)

// ---- nav
const ico = (n) => icons[n % icons.length]
let nav = `<a class="lab-item active" href="#top" data-id="top"><span class="ico">${ico(0)}</span><span class="lbl">Overview</span></a>`
let n = 1
for (let i = 0; i < toc.length; i++) {
  if (toc[i].lvl !== 2) continue
  const subs = []
  for (let j = i + 1; j < toc.length && toc[j].lvl === 3; j++) subs.push(toc[j])
  const label = toc[i].text.replace(/&/g, '&amp;').replace(/</g, '&lt;')
  if (!subs.length) {
    nav += `<a class="lab-item" href="#${toc[i].id}" data-id="${toc[i].id}"><span class="ico">${ico(n++)}</span><span class="lbl">${label}</span></a>`
  } else {
    nav += `<div class="lab-group" data-id="${toc[i].id}"><button type="button" class="lab-item" data-id="${toc[i].id}" onclick="tg(this)"><span class="ico">${ico(n++)}</span><span class="lbl">${label}</span><span class="chev">&#8250;</span></button><div class="lab-subs">` +
      subs.map((s) => `<a class="lab-sub" href="#${s.id}" data-id="${s.id}">${s.text.replace(/&/g, '&amp;').replace(/</g, '&lt;')}</a>`).join('') + '</div></div>'
  }
}

const zoomJs = `
document.addEventListener('click',function(e){
 var t=e.target;
 if(t.tagName==='IMG'){var f=t.parentNode;if(f.className.indexOf('pic')>-1){
  var o=document.createElement('div');o.className='lab-zoom';
  var i=document.createElement('img');i.src=t.src;i.alt=t.alt;o.appendChild(i);document.body.appendChild(o);document.body.style.overflow='hidden';
  i.onclick=function(ev){ev.stopPropagation();o.className=o.className.indexOf(' full')>-1?'lab-zoom':'lab-zoom full'};
  function close(){if(o.parentNode){o.parentNode.removeChild(o)}document.body.style.overflow='';document.removeEventListener('keydown',kd)}
  function kd(k){if(k.key==='Escape'){close()}}
  document.addEventListener('keydown',kd);o.onclick=close;}}
});
`
const extraCss = `
.lab-body figure.pic img{cursor:zoom-in}
.lab-zoom{overflow:auto}.lab-zoom img{cursor:zoom-in}
.lab-zoom.full{display:block;text-align:center}.lab-zoom.full img{max-width:none;max-height:none;cursor:zoom-out;margin:0 auto}
.lab-body figure.pic figcaption{padding:10px 14px;border-top:1px solid var(--line);color:var(--ink2);font-size:13px}
.lab-body figure.diagram{padding:16px;overflow-x:auto}.lab-body figure.diagram svg{display:block;max-width:100%;height:auto;margin:0 auto}
.lab-body .note b:first-child{text-transform:none}
.lab-body blockquote{margin:0}
`
const sub = 'Fine-tune on an RTX 3080, graduate to Vertex AI, and ship live meme generation inside ServiceNow.'
const page = `<?xml version="1.0" encoding="utf-8" ?><j:jelly trim="false" xmlns:j="jelly:core" xmlns:g="glide"><html><head><meta charset="utf-8"/><meta name="viewport" content="width=device-width,initial-scale=1"/><title>${title}</title><style>${css}${extraCss}</style></head><body><header class="lab-top"><button class="lab-menu" id="menu" type="button" aria-label="Menu">&#9776;</button><span class="lab-brand">${title}</span></header><nav class="lab-side">${nav}</nav><main id="top"><div class="lab-wrap"><span class="lab-pill">Lab walkthrough</span><h1 class="lab-title">${title}</h1><p class="lab-sub-title">${sub}</p><div class="lab-body">${html}</div><footer class="lab-foot">Prepared by Leo Francia. Not an official ServiceNow guide.</footer></div></main><script>${script}${zoomJs}</script></body></html></j:jelly>`

const pageId = id(SCOPE + '.ui_page.memer')
const pubId = id(SCOPE + '.public.memer')
const pkg = `<sys_package display_value="LF OW" source="${SCOPE}">${SCOPE_ID}</sys_package>
        <sys_scope display_value="LF OW">${SCOPE_ID}</sys_scope>`
const out = path.join(ROOT, 'metadata/update')
fs.mkdirSync(out, { recursive: true })
fs.writeFileSync(`${out}/sys_ui_page_${pageId}.xml`, `<?xml version="1.0" encoding="UTF-8"?><record_update table="sys_ui_page">
    <sys_ui_page action="INSERT_OR_UPDATE">
        <category>general</category>
        <description>${title}</description>
        <direct>true</direct>
        <endpoint>${SCOPE}_memer.do</endpoint>
        <html><![CDATA[${page}]]></html>
        <name>memer</name>
        <sys_name>memer</sys_name>
        <sys_class_name>sys_ui_page</sys_class_name>
        <sys_id>${pageId}</sys_id>
        ${pkg}
        <sys_update_name>sys_ui_page_${pageId}</sys_update_name>
    </sys_ui_page>
</record_update>
`)
fs.writeFileSync(`${out}/sys_public_${pubId}.xml`, `<?xml version="1.0" encoding="UTF-8"?><record_update table="sys_public">
    <sys_public action="INSERT_OR_UPDATE">
        <active>true</active>
        <page>${SCOPE}_memer</page>
        <sys_name>${SCOPE}_memer</sys_name>
        <sys_class_name>sys_public</sys_class_name>
        <sys_id>${pubId}</sys_id>
        ${pkg}
        <sys_update_name>sys_public_${pubId}</sys_update_name>
    </sys_public>
</record_update>
`)
console.log('page', pageId, 'public', pubId, 'bytes', page.length, 'nav items', toc.length)
