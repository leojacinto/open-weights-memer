# open-weights-memer

The SN-Memer Lab walkthrough as a public ServiceNow page: fine-tune on an RTX 3080, graduate to Vertex AI, and ship live meme generation inside ServiceNow.

Page endpoint: `x_snc_lf_ow_memer.do` (scope `x_snc_lf_ow`). The page is public (a `sys_public` record) and carries its own images and downloadable scripts.

## Layout

| Path | What it is |
| :--- | :--- |
| `content/walkthrough.md` | The walkthrough text (the source of truth for the page) |
| `content/screenshots/` | Images embedded in the page |
| `content/diagram/` | Architecture diagram source (`.mmd`) and the rendered `.png` the page embeds |
| `content/files/` | Scripts offered as downloads on the page |
| `tools/build-page.mjs` | Builds the page XML from the content |
| `tools/template/` | CSS, script and nav icons for the page layout |
| `metadata/` | Generated ServiceNow app metadata (committed so the app installs without a rebuild) |

Vertex project number and endpoint ID are placeholders (`YOUR_PROJECT_NUMBER`, `YOUR_ENDPOINT_ID`). The build refuses content that still contains a 12 or 19 digit number.

## Build and deploy

```
npm install
npm run page                      # content/ -> metadata/update/*.xml
npx now-sdk build
npx now-sdk install --auth <alias>   # alias from `now-sdk auth --add`
```

If you change the diagram, re-render it: `mmdc -i content/diagram/architecture.mmd -o content/diagram/architecture.png -b white -s 2 -w 1400`.
