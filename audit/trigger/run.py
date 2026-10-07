import json, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
T = "/tmp/claude-0/trig"
keep = ["HOME", "PATH", "HTTPS_PROXY", "HTTP_PROXY", "NO_PROXY", "https_proxy", "no_proxy", "NODE_EXTRA_CA_CERTS", "SSL_CERT_FILE", "REQUESTS_CA_BUNDLE"]
env = {k: os.environ[k] for k in keep if k in os.environ}
q = json.load(open(f"{T}/queries.json"))
tag = sys.argv[1] if len(sys.argv) > 1 else "a"
os.makedirs(f"{T}/out-{tag}", exist_ok=True)
def one(item):
    i, _, text = item
    with open(f"{T}/out-{tag}/{i}.jsonl", "w") as o, open(f"{T}/out-{tag}/{i}.err", "w") as e:
        r = subprocess.run(["timeout", "240", "claude", "-p", text, "--max-turns", "3", "--output-format", "stream-json", "--verbose",
                            "--disallowedTools", "Bash", "Write", "Edit", "NotebookEdit", "WebFetch", "WebSearch", "Agent"],
                           cwd=f"{T}/proj", env=env, stdout=o, stderr=e)
    return i, r.returncode
with ThreadPoolExecutor(3) as ex:
    for i, rc in ex.map(one, q):
        print(i, rc, flush=True)
