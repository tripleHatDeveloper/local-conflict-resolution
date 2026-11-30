"""Time to a verified minimum-cardinality removal set on synthetic flow grids, for five approaches.

  A  global enumeration: all minimal conflicts of the whole instance (MARCO), then a minimum hitting set (MaxSAT)
  B  global learning: the verification loop started without any conflict (hitting set, global SAT check, repeat)
  C  whole-instance MaxSAT (RC2) on the full instance
  D  local discovery by enumeration (MARCO) of all minimal conflicts in the covers of thickness 2 of a C-structure (cores of radius --core-radius), then the global loop
  E  local MaxSAT in every cover (hitting set + local SAT check, repeated; only the conflicts needed), then the same global loop
  I  local resolution with covers of configurable thickness (--thickness): local MaxSAT in every cover, hitting sets by components, no shrinking, then
     the global check; with a thickness at least as large as the reach of the conflicts, the first global check passes
  F  D with language splitting of the hitting sets: the conflicts are clustered into independent components (conflicts linked by shared
     estimates), each component is solved on its own, the optima are united, and unchanged components are reused between rounds

Every run is a separate process with a hard time limit. Results are appended to a json file, and a run already in the file is
skipped, so the script can be stopped and restarted at any time.

  python run_scaling.py --plan existing                 sides 8 to 100 (the sizes of the reference runs)
  python run_scaling.py --plan extra                    intermediate sizes 18, 20, 56, 72
  python run_scaling.py --plan new                      sides 120 to 200 (3 instances each)
  python run_scaling.py --plan all --dry-run            list what would be run
  python run_scaling.py --sizes 160 --seeds 0 --methods CDE
"""
import argparse, collections, json, os, platform, sys, time
import multiprocessing as mp

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)

RHO, SIGMA, K0, BASE_SEED = 0.2, 2.0, 2, 20000
RC2_NAME = {'cadical153': 'cd15', 'cadical195': 'cd19', 'glucose3': 'g3', 'glucose4': 'g4', 'minisat22': 'm22'}
EXISTING = [(8, 5), (10, 5), (12, 5), (14, 5), (16, 5), (24, 5), (32, 5), (48, 5), (64, 5), (80, 3), (100, 3)]
EXTRA = [(18, 5), (20, 5), (56, 5), (72, 3)]
NEW = [(120, 3), (140, 3), (160, 3), (180, 3), (200, 3)]


def peak_mb():
    try:
        import resource
        v = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return round(v / (1024 * 1024 if sys.platform == 'darwin' else 1024))
    except ImportError:
        pass
    try:
        import psutil
        m = psutil.Process().memory_info(); return round(getattr(m, 'peak_wset', m.rss) / 2 ** 20)
    except ImportError:
        return None


def min_hitting(conflicts, solver):
    """exact minimum-cardinality hitting set of a collection of conflicts (MaxSAT with RC2, same SAT solver as --solver)"""
    from pysat.formula import WCNF
    from pysat.examples.rc2 import RC2
    inv = sorted({j for m in conflicts for j in m}); pos = {j: k + 1 for k, j in enumerate(inv)}; W = WCNF()
    for m in conflicts: W.append([-pos[j] for j in m])                          # a whole conflict cannot be kept
    for j in inv: W.append([pos[j]], weight=1)                                  # keeping an estimate is worth 1
    with RC2(W, solver=RC2_NAME.get(solver, 'g4')) as r:
        model = {x for x in r.compute() if x > 0}
    return {j for j in inv if pos[j] not in model}


def learn(E, sel, found, solver, tm):
    """global loop: minimum hitting set of the conflicts known, one global check, shrink a core when it fails"""
    rounds = 0; found = set(found)
    while True:
        rounds += 1; t = time.perf_counter(); R = min_hitting(found, solver) if found else set(); tm['hit'] += time.perf_counter() - t
        t = time.perf_counter(); ok = E.sat([j for j in sel if j not in R])
        if not ok: found.add(E.shrink([j for j in sel if j not in R and j in E.core()]))
        tm['check'] += time.perf_counter() - t
        if ok: return dict(opt=len(R), rounds=rounds, calls=E.calls, conflicts=len(found), hit_time=tm['hit'], check_time=tm['check'])


class SplitHitting:
    """minimum hitting set of a growing collection of conflicts, by language splitting: conflicts that share no estimate are independent,
    so the conflicts are clustered into components, each component is solved on its own, and the optima are united.
    A component that no new conflict has touched keeps its solution from the previous round."""
    def __init__(self, solver):
        self.solver = solver; self.owner = {}; self.comps = {}; self.sol = {}; self.dirty = set(); self.next = 0; self.solves = 0

    def add(self, conflicts):
        for c in conflicts:
            ids = {self.owner[x] for x in c if x in self.owner}
            if not ids: cid = self.next; self.next += 1; self.comps[cid] = [c]
            else:
                cid = max(ids, key=lambda i: len(self.comps[i])); self.comps[cid].append(c)           # merge into the largest component
                for i in ids - {cid}:
                    for m in self.comps[i]:
                        for x in m: self.owner[x] = cid
                    self.comps[cid].extend(self.comps.pop(i)); self.sol.pop(i, None); self.dirty.discard(i)
            for x in c: self.owner[x] = cid
            self.sol.pop(cid, None); self.dirty.add(cid)

    def solve(self):
        for cid in self.dirty: self.sol[cid] = min_hitting(self.comps[cid], self.solver); self.solves += 1
        self.dirty = set(); R = set()
        for r in self.sol.values(): R |= r
        return R

    def stats(self):
        sizes = [len(v) for v in self.comps.values()]
        return dict(conflicts=sum(sizes), components=len(sizes), largest_component=max(sizes) if sizes else 0, component_solves=self.solves)


def learn_split(E, sel, found, solver, tm):
    """the global loop of learn(), with the hitting set computed by language splitting"""
    H = SplitHitting(solver); H.add(found); rounds = 0
    while True:
        rounds += 1; t = time.perf_counter(); R = H.solve(); tm['hit'] += time.perf_counter() - t
        t = time.perf_counter(); ok = E.sat([j for j in sel if j not in R])
        if not ok: H.add([E.shrink([j for j in sel if j not in R and j in E.core()])])
        tm['check'] += time.perf_counter() - t
        if ok: return dict(opt=len(R), rounds=rounds, calls=E.calls, hit_time=tm['hit'], check_time=tm['check'], **H.stats())


def local_shrink(I, core, solver, tmax=4):
    """minimal conflict inside a core returned by a global check, computed on a small formula: the covers of increasing thickness around the
    parcels of the estimates of the core. Anything inconsistent in a part is inconsistent in the whole, so the result is a conflict of the
    whole instance. Returns None when no window up to tmax shows the inconsistency (the conflict needs constraints farther away)."""
    from structures import multi_ball
    from solvers_cmp import sat_clauses, Eng
    parcels = {I.est[j][1] for j in core}
    for t in range(1, tmax + 1):
        W = multi_ball(I, parcels, t); cl, sel = sat_clauses(I, sorted(W)); L = Eng(solver, cl, sel)
        if not L.sat(list(core)):
            res = L.shrink([j for j in core if j in L.core()]); calls = L.calls; L.delete(); return res, t, calls
        L.delete()
    return None, tmax, 0


def learn_local(I, E, sel, found, solver, tm, shrink='local'):
    """global loop with split hitting sets; the global solver only checks, and a core is shrunk on a local formula (shrink='local'),
    on the global formula (shrink='global') or not at all (shrink='none': Theorem 1 does not need minimal conflicts)"""
    H = SplitHitting(solver); H.add(found); rounds = 0; st = dict(local_shrinks=0, fallbacks=0, local_calls=0, local_shrink_time=0.0, window_sum=0)
    while True:
        rounds += 1; t = time.perf_counter(); R = H.solve(); tm['hit'] += time.perf_counter() - t
        t = time.perf_counter(); ok = E.sat([j for j in sel if j not in R])
        if not ok:
            core = sorted(E.core()); t1 = time.perf_counter(); res = None
            if shrink == 'local': res, tw, lc = local_shrink(I, core, solver); st['local_calls'] += lc; st['window_sum'] += tw
            if res is not None: st['local_shrinks'] += 1
            elif shrink == 'none': res = frozenset(core)
            else:
                if shrink == 'local': st['fallbacks'] += 1
                res = E.shrink(core)
            st['local_shrink_time'] += time.perf_counter() - t1; H.add([res])
        tm['check'] += time.perf_counter() - t
        if ok: return dict(opt=len(R), rounds=rounds, calls=E.calls, hit_time=tm['hit'], check_time=tm['check'], **H.stats(), **st)


def global_phase(I, solver, found, extra, split=False, shrink=None):
    from solvers_cmp import sat_clauses, Eng
    t = time.perf_counter(); cl, sel = sat_clauses(I, range(I.N)); E = Eng(solver, cl, sel); del cl; build = time.perf_counter() - t
    tm = dict(hit=0.0, check=0.0)
    out = learn_local(I, E, sel, found, solver, tm, shrink) if shrink else (learn_split if split else learn)(E, sel, found, solver, tm)
    out.update(extra); out['build_time'] = build; return out


def parts_with_conflict_potential(I, r):
    from structures import parts_C
    est_at = collections.Counter(i for (k, i, v) in I.est)
    return [p for p in parts_C(I, r, K0, 0) if sum(est_at.get(q, 0) for q in p) >= 2]     # a single estimate cannot conflict


def method_A(I, solver, r=0):
    from solvers_cmp import sat_clauses, Eng, marco_mus
    t = time.perf_counter(); cl, sel = sat_clauses(I, range(I.N)); E = Eng(solver, cl, sel); del cl; build = time.perf_counter() - t
    t = time.perf_counter(); mus, ok = marco_mus(E, tmax=1e9); enum = time.perf_counter() - t
    t = time.perf_counter(); opt = len(min_hitting(mus, solver)) if mus else 0; hit = time.perf_counter() - t
    return dict(opt=opt, calls=E.calls, conflicts=len(mus), build_time=build, enum_time=enum, hit_time=hit)


def method_B(I, solver, r=0):
    return global_phase(I, solver, set(), {})


def method_C(I, solver, r=0):
    from solvers_cmp import sat_clauses
    from pysat.formula import WCNF
    from pysat.examples.rc2 import RC2
    cl, sel = sat_clauses(I, range(I.N)); W = WCNF(); W.hard = cl; W.nv = max(sel.values())      # no second copy of the clauses
    del cl
    for s in sel.values(): W.append([s], weight=1)
    with RC2(W, solver=RC2_NAME.get(solver, 'g4')) as r:
        r.compute(); return dict(opt=int(r.cost))


def method_D(I, solver, r=0):
    from solvers_cmp import sat_clauses, Eng, marco_mus
    found = set(); t = time.perf_counter(); parts = parts_with_conflict_potential(I, r)
    for p in parts:
        cl, sel = sat_clauses(I, sorted(p)); E = Eng(solver, cl, sel); mus, ok = marco_mus(E, tmax=60); found |= set(mus); E.delete()
    return global_phase(I, solver, found, dict(local_time=time.perf_counter() - t, parts=len(parts), local_conflicts=len(found)))


def method_F(I, solver, r=0):
    """D (local enumeration in the covers of a C-structure) with the hitting sets of the global loop computed by language splitting"""
    from solvers_cmp import sat_clauses, Eng, marco_mus
    found = set(); t = time.perf_counter(); parts = parts_with_conflict_potential(I, r)
    for p in parts:
        cl, sel = sat_clauses(I, sorted(p)); E = Eng(solver, cl, sel); mus, ok = marco_mus(E, tmax=60); found |= set(mus); E.delete()
    return global_phase(I, solver, found, dict(local_time=time.perf_counter() - t, parts=len(parts), local_conflicts=len(found)), split=True)


def _local_discovery(I, solver, r):
    from solvers_cmp import sat_clauses, Eng, marco_mus
    found = set(); t = time.perf_counter(); parts = parts_with_conflict_potential(I, r)
    for p in parts:
        cl, sel = sat_clauses(I, sorted(p)); E = Eng(solver, cl, sel); mus, ok = marco_mus(E, tmax=60); found |= set(mus); E.delete()
    return found, dict(local_time=time.perf_counter() - t, parts=len(parts), local_conflicts=len(found))


def method_G(I, solver, r=0):
    """F with the cores returned by the global checks shrunk on a local formula: conflicts are found, shrunk and resolved locally,
    and the whole instance is only used to check"""
    found, extra = _local_discovery(I, solver, r); return global_phase(I, solver, found, extra, split=True, shrink='local')


def method_H(I, solver, r=0):
    """F without any shrinking of the cores returned by the global checks (baseline for G)"""
    found, extra = _local_discovery(I, solver, r); return global_phase(I, solver, found, extra, split=True, shrink='none')


def _local_resolution(I, solver, r):
    """local MaxSAT in every cover: hitting set + local SAT check, repeated until the cover is consistent; only the conflicts needed are found"""
    from solvers_cmp import sat_clauses, Eng
    found = set(); parts = parts_with_conflict_potential(I, r); t0 = time.perf_counter(); tm = dict(build=0.0, hit=0.0, check=0.0); rounds = 0
    for p in parts:
        t = time.perf_counter(); cl, sel = sat_clauses(I, sorted(p)); E = Eng(solver, cl, sel); tm['build'] += time.perf_counter() - t; local = set()
        while True:
            rounds += 1; t = time.perf_counter(); R = min_hitting(local, solver) if local else set(); tm['hit'] += time.perf_counter() - t
            t = time.perf_counter(); ok = E.sat([j for j in sel if j not in R])
            if not ok: local.add(E.shrink([j for j in sel if j not in R and j in E.core()]))
            tm['check'] += time.perf_counter() - t
            if ok: break
        found |= local; E.delete()
    return found, dict(local_time=time.perf_counter() - t0, parts=len(parts), local_conflicts=len(found), local_rounds=rounds,
                       local_build_time=tm['build'], local_hit_time=tm['hit'], local_check_time=tm['check'])


def method_I(I, solver, r=0):
    """local resolution (local MaxSAT in every cover of the chosen thickness), hitting sets by components, no shrinking, and the global check:
    with a thickness at least as large as the reach of the conflicts the first global check passes"""
    found, extra = _local_resolution(I, solver, r); return global_phase(I, solver, found, extra, split=True, shrink='none')


def method_E(I, solver, r=0):
    from solvers_cmp import sat_clauses, Eng
    found = set(); parts = parts_with_conflict_potential(I, r); t0 = time.perf_counter()
    tm = dict(build=0.0, hit=0.0, check=0.0); rounds = 0
    for p in parts:
        t = time.perf_counter(); cl, sel = sat_clauses(I, sorted(p)); E = Eng(solver, cl, sel); tm['build'] += time.perf_counter() - t
        local = set()
        while True:
            rounds += 1; t = time.perf_counter(); R = min_hitting(local, solver) if local else set(); tm['hit'] += time.perf_counter() - t
            t = time.perf_counter(); ok = E.sat([j for j in sel if j not in R])
            if not ok: local.add(E.shrink([j for j in sel if j not in R and j in E.core()]))
            tm['check'] += time.perf_counter() - t
            if ok: break
        found |= local; E.delete()
    return global_phase(I, solver, found, dict(local_time=time.perf_counter() - t0, parts=len(parts), local_conflicts=len(found), local_rounds=rounds,
                                               local_build_time=tm['build'], local_hit_time=tm['hit'], local_check_time=tm['check']))


METHODS = dict(A=method_A, B=method_B, C=method_C, D=method_D, E=method_E, F=method_F, G=method_G, H=method_H, I=method_I)


def child(q, method, n, seed, solver, radius, thickness=2):
    global K0
    K0 = thickness
    from synth import gen
    I = gen(n, RHO, SIGMA, BASE_SEED + seed)                                  # the instance is rebuilt from its seed
    t = time.perf_counter(); r = METHODS[method](I, solver, radius)
    r['time'] = time.perf_counter() - t; r['estimates'] = len(I.est); r['peak_mb'] = peak_mb(); q.put(r)


def run(method, n, seed, solver, limit, radius=0, thickness=2):
    q = mp.Queue(); p = mp.Process(target=child, args=(q, method, n, seed, solver, radius, thickness)); t = time.perf_counter(); p.start()
    p.join(limit)
    if p.is_alive(): p.terminate(); p.join(); return dict(status='timeout', time=limit)
    try: r = q.get(timeout=10); r['status'] = 'ok'; return r
    except Exception: return dict(status='error', time=time.perf_counter() - t, note='process ended without a result (memory?)')


def solver_available(name):
    from pysat.solvers import Solver
    try: Solver(name=name).delete(); return True
    except Exception: return False


def parse_seeds(text):
    out = []
    for part in text.split(','):
        if '-' in part: a, b = part.split('-'); out += list(range(int(a), int(b) + 1))
        else: out.append(int(part))
    return out


def dead_from(rows, method, need):
    """smallest size at which a method timed out on every instance run there; larger sizes are then skipped"""
    for n in sorted({r['n'] for r in rows if r['method'] == method}):
        rs = [r for r in rows if r['n'] == n and r['method'] == method]
        if len(rs) >= need.get(n, 3) and all(r['status'] == 'timeout' for r in rs): return n
    return None


if __name__ == '__main__':
    mp.set_start_method('spawn', force=True)                                  # same behaviour on Windows, Linux and macOS
    ap = argparse.ArgumentParser()
    ap.add_argument('--plan', choices=['existing', 'extra', 'new', 'all']); ap.add_argument('--sizes'); ap.add_argument('--seeds', help='e.g. 0-2 or 0,2')
    ap.add_argument('--methods', default='ABCDFG'); ap.add_argument('--limit', type=float, default=7200, help='seconds per run for C, D and E')
    ap.add_argument('--ab-limit', type=float, default=600, help='seconds per run for A and B'); ap.add_argument('--ab-max-side', type=int, default=100, help='A and B are not run above this side')
    ap.add_argument('--core-radius', type=int, default=2, help='radius r of the cores of the C-structure used by D and E (covers have thickness 2)'); ap.add_argument('--thickness', type=int, default=2, help='thickness k of the covers of the C-structure used by D to I (default 2)'); ap.add_argument('--solver', default='cadical153'); ap.add_argument('--out', default=os.path.join(HERE, 'results', 'scaling_local.json'))
    ap.add_argument('--rerun-timeouts', action='store_true'); ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    plan = []
    if a.plan in ('existing', 'all'): plan += EXISTING
    if a.plan in ('extra', 'all'): plan += EXTRA
    if a.plan in ('new', 'all'): plan += NEW
    if a.sizes: plan += [(int(x), 3) for x in a.sizes.split(',')]
    if not plan: ap.error('give --plan or --sizes')
    plan = sorted(set(plan)); need = {n: (len(parse_seeds(a.seeds)) if a.seeds else k) for n, k in plan}
    if not a.dry_run and not solver_available(a.solver):
        print(f'solver {a.solver} is not available in this python-sat build; falling back to glucose4'); a.solver = 'glucose4'
    rows = json.load(open(a.out)) if os.path.exists(a.out) else []
    ident = lambda r: (r['n'], r['seed'], r['method'], ((r.get('core_radius') or 0), (r.get('thickness') or 2)) if r['method'] in 'DEFGHI' else None)
    done = {ident(r) for r in rows if r['status'] == 'ok' or (r['status'] == 'timeout' and not a.rerun_timeouts)}
    host = dict(platform=platform.platform(), cpus=os.cpu_count(), python=platform.python_version())
    todo = [(n, s, m) for n, k in plan for s in (parse_seeds(a.seeds) if a.seeds else range(k)) for m in a.methods
            if (n, s, m, (a.core_radius, a.thickness) if m in 'DEFGHI' else None) not in done and not (m in 'AB' and n > a.ab_max_side)]
    print(f'{len(todo)} runs to do, limit {a.limit:.0f} s (A and B: {a.ab_limit:.0f} s), solver {a.solver}, output {a.out}', flush=True)
    for n, s, m in todo:
        if m in 'AB':
            d = dead_from(rows, m, need)
            if d is not None and n > d: continue                              # failed on every instance at a smaller size
        if a.dry_run: print('  would run', n, s, m); continue
        lim = a.ab_limit if m in 'AB' else a.limit
        r = run(m, n, s, a.solver, lim, a.core_radius, a.thickness); r.update(n=n, seed=s, method=m, limit=lim, solver=a.solver, core_radius=a.core_radius if m in 'DEFGHI' else None, thickness=a.thickness if m in 'DEFGHI' else None, **host)
        rows = [x for x in rows if ident(x) != ident(r)] + [r]
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
        json.dump(rows, open(a.out + '.tmp', 'w')); os.replace(a.out + '.tmp', a.out)
        print(f"side {n:3} instance {s} method {m}: {r['status']:7} {r['time']:9.1f} s  optimum {r.get('opt')}  peak memory {r.get('peak_mb')} MB", flush=True)
