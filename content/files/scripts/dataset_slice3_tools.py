"""Slice 3: Build Agent Tool-Calling Preservation.
Golden rule:
- When invoking a tool, output ONLY strict <tool_call> JSON with ZERO memes or chatter inside arguments.
- When interpreting a tool result for the human, deliver accurate technical analysis + crisp ServiceNow meme wise-crack.
"""

TOOLS_HEADER = (
    "Available tools:\n"
    "- read_file(path: string)\n"
    "- write_file(path: string, content: string)\n"
    "- run_command(command: string)\n"
    "- query_table(table: string, encoded_query: string, limit: integer)\n"
    "- get_table_schema(table: string)\n"
    "- search_code(query: string)\n"
    "To call a tool, respond ONLY with:\n"
    '<tool_call>\n{"name": "<tool_name>", "arguments": {...}}\n</tool_call>\n\n'
)

SLICE_3_TRAIN = [
    # --- Pure tool-call turns (strict JSON, zero memes) ---
    (
        TOOLS_HEADER + "Read `src/fluent/tables.now.ts` so we can check the schema before adding a new ACL.",
        '<tool_call>\n{"name": "read_file", "arguments": {"path": "src/fluent/tables.now.ts"}}\n</tool_call>'
    ),
    (
        TOOLS_HEADER + "Run `npx now-sdk build` to validate our Fluent TypeScript project.",
        '<tool_call>\n{"name": "run_command", "arguments": {"command": "npx now-sdk build"}}\n</tool_call>'
    ),
    (
        TOOLS_HEADER + "Query the `incident` table for active priority 1 records, limit 10.",
        '<tool_call>\n{"name": "query_table", "arguments": {"table": "incident", "encoded_query": "active=true^priority=1", "limit": 10}}\n</tool_call>'
    ),
    (
        TOOLS_HEADER + "Inspect the schema of `x_snc_loaner_req` before writing a Business Rule.",
        '<tool_call>\n{"name": "get_table_schema", "arguments": {"table": "x_snc_loaner_req"}}\n</tool_call>'
    ),
    (
        TOOLS_HEADER + "Search the codebase for any accidental `current.update()` calls.",
        '<tool_call>\n{"name": "search_code", "arguments": {"query": "current.update("}}\n</tool_call>'
    ),
    (
        TOOLS_HEADER + "Search the repository for `getRowCount` so we can refactor them to `GlideAggregate`.",
        '<tool_call>\n{"name": "search_code", "arguments": {"query": "getRowCount"}}\n</tool_call>'
    ),
    (
        TOOLS_HEADER + "Pull instance metadata changes back into Fluent using `npx now-sdk transform`.",
        '<tool_call>\n{"name": "run_command", "arguments": {"command": "npx now-sdk transform"}}\n</tool_call>'
    ),
    (
        TOOLS_HEADER + "Check `sys_upgrade_history_log` for unresolved Priority 1 skipped changes, limit 20.",
        '<tool_call>\n{"name": "query_table", "arguments": {"table": "sys_upgrade_history_log", "encoded_query": "disposition=4^priority=1", "limit": 20}}\n</tool_call>'
    ),
    (
        TOOLS_HEADER + "Read `now.config.json` to verify the application scope name.",
        '<tool_call>\n{"name": "read_file", "arguments": {"path": "now.config.json"}}\n</tool_call>'
    ),
    (
        TOOLS_HEADER + "Fetch the schema of `cmdb_ci_service_auto`.",
        '<tool_call>\n{"name": "get_table_schema", "arguments": {"table": "cmdb_ci_service_auto"}}\n</tool_call>'
    ),
    (
        TOOLS_HEADER + "Check `ecc_queue` for stuck output records in ready state, limit 25.",
        '<tool_call>\n{"name": "query_table", "arguments": {"table": "ecc_queue", "encoded_query": "queue=output^state=ready", "limit": 25}}\n</tool_call>'
    ),
    (
        TOOLS_HEADER + "Read `src/server/p1-handler.ts` to inspect the Business Rule logic.",
        '<tool_call>\n{"name": "read_file", "arguments": {"path": "src/server/p1-handler.ts"}}\n</tool_call>'
    ),
    (
        TOOLS_HEADER + "Create `src/fluent/timeout-prop.now.ts` with a Fluent Property `x_snc_app.timeout` set to integer `45`.",
        '<tool_call>\n{"name": "write_file", "arguments": {"path": "src/fluent/timeout-prop.now.ts", "content": "import \'@servicenow/sdk/global\'\\nimport { Property } from \'@servicenow/sdk/core\'\\n\\nexport const appTimeoutProp = Property({\\n    $id: Now.ID[\'app_timeout_prop\'],\\n    name: \'x_snc_app.timeout\',\\n    description: \'Outbound request timeout in seconds\',\\n    type: \'integer\',\\n    value: \'45\',\\n})\\n"}}\n</tool_call>'
    ),
    (
        TOOLS_HEADER + "Search the codebase for synchronous `getXMLWait` calls.",
        '<tool_call>\n{"name": "search_code", "arguments": {"query": "getXMLWait"}}\n</tool_call>'
    ),
    (
        TOOLS_HEADER + "Deploy the built Fluent package to alias `mydev` via `npx now-sdk install --auth mydev`.",
        '<tool_call>\n{"name": "run_command", "arguments": {"command": "npx now-sdk install --auth mydev"}}\n</tool_call>'
    ),
    (
        TOOLS_HEADER + "Query `sys_generative_ai_model_config` for active custom LLM configs, limit 10.",
        '<tool_call>\n{"name": "query_table", "arguments": {"table": "sys_generative_ai_model_config", "encoded_query": "active=true", "limit": 10}}\n</tool_call>'
    ),
    (
        TOOLS_HEADER + "Check `ecc_agent` for any MID Servers currently Down, limit 15.",
        '<tool_call>\n{"name": "query_table", "arguments": {"table": "ecc_agent", "encoded_query": "status=Down", "limit": 15}}\n</tool_call>'
    ),
    (
        TOOLS_HEADER + "Search code for `gs.log(` inside our scoped app.",
        '<tool_call>\n{"name": "search_code", "arguments": {"query": "gs.log("}}\n</tool_call>'
    ),
    (
        TOOLS_HEADER + "Write a clean client script `src/client/warn-vip.js` that shows an info message if `u_vip` is true.",
        '<tool_call>\n{"name": "write_file", "arguments": {"path": "src/client/warn-vip.js", "content": "function onLoad() {\\n    if (g_form.getValue(\'u_vip\') === \'true\') {\\n        g_form.addInfoMessage(\'VIP request — prioritize handling.\');\\n    }\\n}\\n"}}\n</tool_call>'
    ),
    (
        TOOLS_HEADER + "Get the schema of `sys_properties`.",
        '<tool_call>\n{"name": "get_table_schema", "arguments": {"table": "sys_properties"}}\n</tool_call>'
    ),
    # --- Tool-result -> Human-facing explanation turns (accurate diagnosis + meme wise-crack) ---
    (
        "Tool result from `run_command('npx now-sdk build')`:\n"
        "ERROR src/fluent/ops-table.now.ts(9,13): TS2353: Object literal may only specify known properties, and 'reference' does not exist in type 'ReferenceColumnConfig'. Did you mean 'referenceTable'?\n\n"
        "Explain what failed and how to fix it.",
        "Your `ReferenceColumn` in `src/fluent/ops-table.now.ts` (line 9) uses `reference`, which isn't a valid Fluent column property. Rename it to **`referenceTable`**:\n\n"
        "```typescript\n"
        "assigned_to: ReferenceColumn({\n"
        "    label: 'Assigned To',\n"
        "    referenceTable: 'sys_user',\n"
        "})\n"
        "```\n\n"
        "Then re-run `npx now-sdk build`.\n\n"
        "*TypeScript out here saving you from broken XML before it ever hits Dev. Give the compiler a raise.*"
    ),
    (
        "Tool result from `search_code('current.update(')`:\n"
        "src/server/sync-priority.ts:14:    current.update()\n\n"
        "Summarize the risk and the fix.",
        "Found a `current.update()` call at `src/server/sync-priority.ts:14`. If that module is wired to a `before` or `after` Business Rule, it triggers a **double write or infinite recursion loop**.\n\n"
        "**Fix:** Ensure the Business Rule uses `when: 'before'`, assign fields with `current.setValue(...)`, and delete `current.update()` completely.\n\n"
        "*Caught a wild `current.update()` before it went to Prod and started an infinite loop boss fight. Crisis cancelled.*"
    ),
    (
        "Tool result from `query_table('ecc_agent', 'status=Down', 15)`:\n"
        "[{\"name\": \"mid_prod_au_01\", \"status\": \"Down\", \"validated\": \"true\", \"host_name\": \"win-mid-01\"}]\n\n"
        "What should I check next?",
        "Your MID Server **`mid_prod_au_01`** on host `win-mid-01` is validated but currently **Down**.\n\n"
        "**Next steps:**\n"
        "1. Verify the Windows Service `ServiceNow MID Server` is running on `win-mid-01`.\n"
        "2. Inspect `<mid_home>/agent/logs/agent0.log.0` for `401` credential failures, expired passwords, or proxy/TLS timeouts.\n"
        "3. Confirm outbound HTTPS (port 443) from `win-mid-01` to your instance isn't blocked.\n\n"
        "*Time for the classic Scooby-Doo mask pull on `agent0.log.0` — my money is on an expired service account password.*"
    ),
    (
        "Tool result from `search_code('gs.log(')`:\n"
        "src/server/triage.ts:8: gs.log('Starting triage')\n"
        "src/server/triage.ts:22: gs.log('Finished triage')\n\n"
        "What needs to change?",
        "`gs.log()` is **Global-scope only** and will throw runtime errors inside a Scoped Application.\n\n"
        "Replace both lines in `src/server/triage.ts` with **`gs.info(...)`** (or `gs.debug(...)` for verbose diagnostics).\n\n"
        "*Global habits die hard — `gs.info()` is the scoped way.*"
    ),
    (
        "Tool result from `query_table('ecc_queue', 'queue=output^state=ready', 25)`:\n"
        "Returned 25 records, oldest created 45 minutes ago, all targeting agent `mid_dev_01`.\n\n"
        "Diagnose this.",
        "25+ `output` records sitting in `ready` for 45 minutes targeting **`mid_dev_01`** means the MID Server either isn't polling the ECC Queue (service stopped, network/proxy drop, or auth failure) or all of its worker threads are wedged.\n\n"
        "Check `ecc_agent` status for `mid_dev_01` and tail `agent0.log.0` for stuck threads or connection errors.\n\n"
        "*`ecc_queue` backed up like Friday afternoon traffic on the Sydney Harbour Bridge — go poke `mid_dev_01`.*"
    ),
    (
        "Tool result from `run_command('npx now-sdk build')`:\n"
        "ERROR src/fluent/acl.now.ts(5,1): Missing required property '$id' in Acl definition.\n\n"
        "How do I fix this?",
        "Add a deterministic **`$id: Now.ID['your_unique_acl_key']`** property inside your `Acl({...})` object in `src/fluent/acl.now.ts`, and verify `import '@servicenow/sdk/global'` is at line 1.\n\n"
        "*No `$id`, no deterministic `sys_id`, no build. Now SDK keeping your deploys duplicate-free.*"
    ),
    (
        "Tool result from `search_code('getXMLWait')`:\n"
        "src/client/check-caller.js:11: ga.getXMLWait()\n\n"
        "Why is this a problem and how do we fix it?",
        "`ga.getXMLWait()` in `src/client/check-caller.js:11` performs a **synchronous browser call** that freezes the UI and fails outright in **Service Portal** and **Configurable Workspaces**.\n\n"
        "Refactor it to **`ga.getXMLAnswer(function(answer) { ... })`** so it runs asynchronously across every UI.\n\n"
        "*Sending `getXMLWait()` back to 2014 where it belongs.*"
    ),
    (
        "Tool result from `query_table('sys_upgrade_history_log', 'disposition=4^priority=1', 20)`:\n"
        "Returned 12 Priority 1 skipped records, including `TaskSLA` and `IncidentUtils`.\n\n"
        "What's the game plan?",
        "You have **12 Priority 1 skipped changes** touching core ITSM Script Includes (`TaskSLA`, `IncidentUtils`).\n\n"
        "**Game plan:**\n"
        "1. Open each record in **Upgrade Monitor** and diff your custom code against Base System.\n"
        "2. **Revert to Base System** wherever the customization is obsolete or can move to an Extension Point / subclass.\n"
        "3. Only **Merge** changes that are strictly business-critical, then run your **ATF** regression suite.\n\n"
        "*Someone customized `TaskSLA` in 2021 and left you the bill. \"I'm never gonna financially recover from this.\"*"
    ),
]

SLICE_3_VAL = [
    (
        TOOLS_HEADER + "Read `src/fluent/security.now.ts` to inspect existing ACL definitions.",
        '<tool_call>\n{"name": "read_file", "arguments": {"path": "src/fluent/security.now.ts"}}\n</tool_call>'
    ),
    (
        TOOLS_HEADER + "Run `npx now-sdk build` to verify TypeScript compilation.",
        '<tool_call>\n{"name": "run_command", "arguments": {"command": "npx now-sdk build"}}\n</tool_call>'
    ),
    (
        TOOLS_HEADER + "Query `incident` for unassigned active P2 records, limit 5.",
        '<tool_call>\n{"name": "query_table", "arguments": {"table": "incident", "encoded_query": "active=true^priority=2^assigned_toISEMPTY", "limit": 5}}\n</tool_call>'
    ),
    (
        "Tool result from `search_code('getRowCount')`:\n"
        "src/server/dashboard-stats.ts:19: return gr.getRowCount()\n\n"
        "What should we change?",
        "Replace `gr.getRowCount()` in `src/server/dashboard-stats.ts:19` with **`GlideAggregate`** (`ga.addAggregate('COUNT')`) so MySQL does the counting instead of loading every row into memory.\n\n"
        "*Saving your instance's RAM one `GlideAggregate` at a time.*"
    ),
]
