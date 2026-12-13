import base64, gzip, json, os, subprocess, sys
os.chdir(os.path.dirname(os.path.abspath(__file__)))
agent_token = open(".agent-token").read().strip()
b64 = base64.b64encode(gzip.compress(open("dist/bundle.min.js", "rb").read(), 9)).decode()
chunks = [b64[i:i+100000] for i in range(0, len(b64), 100000)]
print(f"{len(chunks)} chunks, total b64 {len(b64)}")
metadata_final = {
    "main_module": "server.js", "compatibility_date": "2026-12-01",
    "compatibility_flags": ["nodejs_compat"],
    "bindings": [
        {"type": "durable_object_namespace", "name": "MalakaAgent", "class_name": "MalakaAgent"},
        {"type": "secret_text", "name": "AGENT_TOKEN", "text": agent_token},
    ],
    "migrations": {"new_tag": "v1", "new_sqlite_classes": ["MalakaAgent"]},
}
def run(code):
    r = subprocess.run(["/opt/hatch/bin/cloudflare", "execute", "--arguments-json",
                        json.dumps({"code": code})], capture_output=True, text=True)
    print(r.stdout[-600:])
    if r.returncode != 0 or '"isError":true' in r.stdout:
        print(r.stderr[-500:], file=sys.stderr); sys.exit(1)
    return r.stdout

for i, chunk in enumerate(chunks):
    last = i == len(chunks) - 1
    code = f"""
async () => {{
  let prev = "";
  if ({i} > 0) try {{
    const cur = await cloudflare.request({{ method: "GET", path: `/accounts/${{accountId}}/workers/scripts/malaka-agent-prototype` }});
    let text = typeof cur === "string" ? cur : JSON.stringify(cur);
    if (cur && cur.base64) text = atob(cur.base64);
    const m = text.match(/CHUNKSTART([A-Za-z0-9+/=]+)CHUNKEND/);
    if (m) prev = m[1];
  }} catch (e) {{}}
  const all = prev + "{chunk}";
  {"const bin = atob(all); const bytes = new Uint8Array(bin.length); for (let j=0;j<bin.length;j++) bytes[j]=bin.charCodeAt(j); const js = await new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).text();" if last else "const js = '/*CHUNKSTART' + all + 'CHUNKEND*/ export default { async fetch() { return new Response(\"deploying\") } };'"}
  const metadata = {json.dumps(metadata_final) if last else json.dumps({"main_module": "server.js", "compatibility_date": "2026-12-01", "compatibility_flags": ["nodejs_compat"]})};
  const form = new FormData();
  form.append("metadata", new Blob([JSON.stringify(metadata)], {{ type: "application/json" }}));
  form.append("server.js", new Blob([js], {{ type: "application/javascript+module" }}), "server.js");
  const up = await cloudflare.request({{ method: "PUT", path: `/accounts/${{accountId}}/workers/scripts/malaka-agent-prototype`, body: form }});
  return {{ step: {i}, prevLen: prev.length, allLen: all.length, uploaded: up.success }};
}}
"""
    run(code)

code = """
async () => {
  const sub = await cloudflare.request({ method: "GET", path: `/accounts/${accountId}/workers/subdomain` });
  let route;
  try {
    route = await cloudflare.request({ method: "POST", path: `/accounts/${accountId}/workers/scripts/malaka-agent-prototype/subdomain`, body: { enabled: true } });
  } catch (e) { route = { error: String(e) }; }
  return { subdomain: sub.result && sub.result.subdomain, route };
}
"""
run(code)
