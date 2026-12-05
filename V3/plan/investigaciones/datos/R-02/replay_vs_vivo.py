"""R-02 (2026-12-05): replay de V2 sobre sus logs.

Uso, desde la raíz del repo:  python -I V3/plan/investigaciones/datos/R-02/replay_vs_vivo.py . logs/v2/2026*.jsonl
 Compara (a) replay tal cual, (b) replay con stn_fsm,
(c) lo que V2 decidió en vivo (p1.reason / p1.cmd del tick). No modifica V2."""
import json, sys, tempfile, pathlib, collections, logging
REPO = pathlib.Path(sys.argv[1]); sys.path[:0] = [str(REPO), str(REPO/"V2"), str(REPO/"V2"/"scripts")]
logging.disable(logging.CRITICAL)
import parity_jsonl

class Shim:
    fix = False
    @staticmethod
    def loads(s):
        t = json.loads(s)
        if Shim.fix and "stn_fsm" in t: t["fsm"] = t["stn_fsm"]
        return t
    dumps = staticmethod(json.dumps)
parity_jsonl.json = Shim

def rows(log, fix):
    Shim.fix = fix
    out = pathlib.Path(tempfile.mktemp(suffix=".jsonl"))
    parity_jsonl.dump(out, [log])
    r = {x[0]: x for x in map(json.loads, out.read_text(encoding="utf-8").splitlines())}
    out.unlink(); return r

for log in map(pathlib.Path, sys.argv[2:]):
    a, b = rows(log, False), rows(log, True)
    vivo = {}
    for l in log.read_text(encoding="utf-8").splitlines():
        if '"tick"' in l:
            t = json.loads(l)
            if t.get("type") == "tick": vivo[t.get("seq")] = t.get("p1") or {}
    n = len(b); dab = sum(a[k][1:] != b[k][1:] for k in b)
    razon = sum((vivo.get(k, {}).get("reason") != b[k][4]) for k in b)
    cmd = sum(((vivo.get(k, {}).get("cmd") is None) != (b[k][1] is None)) for k in b)
    razon_a = sum((vivo.get(k, {}).get("reason") != a[k][4]) for k in a)
    print(f"{log.name[:16]} ticks {n:6d} | fsm cambia {dab:5d} ({100*dab/max(n,1):4.1f} %) | "
          f"vivo!=replay motivo {100*razon/max(n,1):5.1f} % (sin fsm {100*razon_a/max(n,1):5.1f} %) | "
          f"con/sin orden {100*cmd/max(n,1):5.1f} %", flush=True)
