import json, os, subprocess, sys
os.chdir(os.path.dirname(os.path.abspath(__file__)))
agent_token = open(".agent-token").read().strip()
metadata = {
    "main_module": "server.js",
    "compatibility_date": "2026-12-01",
    "compatibility_flags": ["nodejs_compat"],
    "bindings": [
        {"type": "durable_object_namespace", "name": "MalakaAgent", "class_name": "MalakaAgent"},
        {"type": "secret_text", "name": "AGENT_TOKEN", "text": agent_token},
    ],
    "migrations": {"new_tag": "v1", "new_sqlite_classes": ["MalakaAgent"]},
}
url = "https://muse.ai/files/1433072663215649/1815821079531476/cr0vdygqmz8qwl9wbeskd1kf/bundle.min.js"
sha = "8fa4dc0283b2bbe21aeaa3914dfa1c1cb12cd39f06cff24b8ae00c251e6a0177"
code = f"""
async () => {{
  const res = await fetch("{url}");
  if (!res.ok) throw new Error("fetch bundle " + res.status);
  const buf = await res.arrayBuffer();
  const digest = await crypto.subtle.digest("SHA-256", buf);
  const hex = [...new Uint8Array(digest)].map(b => b.toString(16).padStart(2, "0")).join("");
  if (hex !== "{sha}") throw new Error("sha mismatch " + hex);
  const js = new TextDecoder().decode(buf);
  const form = new FormData();
  form.append("metadata", new Blob([JSON.stringify({json.dumps(metadata)})], {{ type: "application/json" }}));
  form.append("server.js", new Blob([js], {{ type: "application/javascript+module" }}), "server.js");
  const up = await cloudflare.request({{ method: "PUT", path: `/accounts/${{accountId}}/workers/scripts/malaka-agent-prototype`, body: form }});
  const sub = await cloudflare.request({{ method: "GET", path: `/accounts/${{accountId}}/workers/subdomain` }});
  let route = null;
  try {{
    route = await cloudflare.request({{ method: "POST", path: `/accounts/${{accountId}}/workers/scripts/malaka-agent-prototype/subdomain`, body: {{ enabled: true }} }});
  }} catch (e) {{ route = {{ error: String(e) }}; }}
  return {{ uploaded: up.success, id: up.result && up.result.id, subdomain: sub.result && sub.result.subdomain, route }};
}}
"""
r = subprocess.run(["/opt/hatch/bin/cloudflare", "execute", "--arguments-json", json.dumps({"code": code})],
                   capture_output=True, text=True)
print(r.stdout[-3000:]); print(r.stderr[-1000:], file=sys.stderr)
sys.exit(r.returncode)
