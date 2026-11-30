"""Pilot test of the RC2 options on the whole-instance MaxSAT problem (method C of the scaling study).
Run it in the folder of run_scaling.py:   python rc2_pilot.py            (grid of side 48, instance 0)
                                          python rc2_pilot.py 32         (another side)
Each option runs in its own process with a time limit of 120 s; the table printed at the end is the evidence for the sentence
'RC2 is used with its default configuration, which was the fastest of the options tested on a pilot instance.'"""
import os, sys, time, json, subprocess
here = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, here)
OPTIONS = [('default', {}), ('adapt', {'adapt': True}), ('exhaust', {'exhaust': True}), ('minz', {'minz': True}), ('exhaust + minz', {'exhaust': True, 'minz': True})]

def one(n, kw):
    import run_scaling as R
    from synth import gen
    from solvers_cmp import sat_clauses
    from pysat.formula import WCNF
    from pysat.examples.rc2 import RC2
    I = gen(n, R.RHO, R.SIGMA, R.BASE_SEED)
    cl, sel = sat_clauses(I, range(I.N)); W = WCNF(); W.hard = cl; W.nv = max(sel.values())
    for s in sel.values(): W.append([s], weight=1)
    t = time.perf_counter()
    with RC2(W, solver='cd15', **kw) as r: r.compute(); cost = int(r.cost)
    print(json.dumps({'time': time.perf_counter() - t, 'optimum': cost}))

if __name__ == '__main__':
    if len(sys.argv) > 2 and sys.argv[1] == '--run': one(int(sys.argv[2]), json.loads(sys.argv[3])); sys.exit()
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 48
    print(f'RC2 options on the whole-instance problem, grid of side {n}, instance 0 (limit 120 s per option)\n')
    print(f'{"option":18} {"time (s)":>10} {"optimum":>9}')
    for name, kw in OPTIONS:
        try:
            out = subprocess.run([sys.executable, __file__, '--run', str(n), json.dumps(kw)], capture_output=True, text=True, timeout=120)
            d = json.loads(out.stdout.strip().splitlines()[-1]); print(f'{name:18} {d["time"]:10.1f} {d["optimum"]:9}', flush=True)
        except subprocess.TimeoutExpired: print(f'{name:18} {"> 120":>10} {"-":>9}', flush=True)
