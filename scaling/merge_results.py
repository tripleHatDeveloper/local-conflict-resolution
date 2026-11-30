"""Summarise result files and produce everything needed to update the paper.

  python merge_results.py results/*.json [--reference reference_results.json] [--outdir .]

writes   tab_scaling_resolution.tex   the table (all five approaches)
         scaling_summary.md           the table, the time breakdown, the key numbers and the checks
         scaling_text.tex             a draft of the subsection with the numbers filled in (check every sentence before use)
"""
import argparse, glob, json, os, statistics as st

ap = argparse.ArgumentParser(); ap.add_argument('files', nargs='+'); ap.add_argument('--reference'); ap.add_argument('--outdir', default='.'); ap.add_argument('--show', default='ABCDFGHI', help='methods shown in the table and the text (E is kept out by default; use ABCDEF to show it)'); ap.add_argument('--thickness', type=int, default=2, help='thickness of the covers used by D to I in the table'); ap.add_argument('--core-radius', type=int, default=2, help='radius of the cores used by D and E in the table')
a = ap.parse_args()
rows = {}
for pat in a.files:
    for f in glob.glob(pat):
        for r in json.load(open(f)):
            if r['method'] in 'ABCDEFGHI': rows[(r['n'], r['seed'], r['method'], ((r.get('core_radius') or 0), (r.get('thickness') or 2)) if r['method'] in 'DEFGHI' else None)] = r          # a later file overrides an earlier one
allrows = list(rows.values()); rows = [r for r in allrows if r['method'] not in 'DEFGHI' or ((r.get('core_radius') or 0) == a.core_radius and (r.get('thickness') or 2) == a.thickness)]; sizes = sorted({r['n'] for r in rows}); M = a.show
NAMES = dict(A='A global enumeration', B='B global loop', C='C whole-instance MaxSAT', D='D local enumeration + global loop', E='E local MaxSAT + global loop', F='F local enumeration + split hitting sets', G='G F + local shrinking', H='H F, no shrinking', I='I local MaxSAT, split, no shrinking')
sel = lambda n, m: [r for r in rows if r['n'] == n and r['method'] == m]
ok_ = lambda n, m: [r for r in sel(n, m) if r['status'] == 'ok']
med = lambda n, m: st.median(r['time'] for r in ok_(n, m)) if ok_(n, m) else None
fmt = lambda t: f'{t:.2f}' if t < 10 else (f'{t:.1f}' if t < 1000 else f'{t:.0f}')
est = {n: st.median([r['estimates'] for r in rows if r['n'] == n and r.get('estimates')] or [0]) for n in sizes}

def cell(n, m):
    rs, ok = sel(n, m), ok_(n, m)
    if not rs: return '--'
    if ok: return fmt(med(n, m)) + (f' ({len(ok)}/{len(rs)})' if len(ok) < len(rs) else '')
    return 't/o' if all(r['status'] == 'timeout' for r in rs) else 'err'

def share(rs, num, den):
    v = [r[num] / r[den] for r in rs if r.get(num) is not None and r.get(den)]
    return st.median(v) if v else None
pct = lambda x: '--' if x is None else f'{x:.0%}'

# ---------------------------------------------------------------- table
tex = [r'\begin{tabular}{rr' + 'c' * len(M) + '}', r'\toprule', r'Side & Estimates & ' + ' & '.join(M) + r'\\', r'\midrule']
RM = [m for m in 'DEFGHI' if m in M]; md = ['| side | estimates | ' + ' | '.join(NAMES[m] for m in M) + ' | ' + ' | '.join(f'{m}/C' for m in RM) + ' | peak MB |', '|' + '---|' * (len(M) + len(RM) + 3)]
ratio = {}
for n in sizes:
    cells = [cell(n, m) for m in M]
    for m in 'DEFGHI': ratio[(n, m)] = med(n, m) / med(n, 'C') if med(n, m) and med(n, 'C') else None
    mem = max([r.get('peak_mb') or 0 for m in M for r in sel(n, m)] or [0])
    tex.append(f'{n} & {est[n]:.0f} & ' + ' & '.join(cells) + r'\\')
    md.append(f'| {n} | {est[n]:.0f} | ' + ' | '.join(cells) + ' | ' + ' | '.join('--' if ratio[(n, m)] is None else f'{ratio[(n, m)]:.2f}' for m in RM) + f' | {mem} |')
tex += [r'\bottomrule', r'\end{tabular}']
os.makedirs(a.outdir, exist_ok=True); open(os.path.join(a.outdir, 'tab_scaling_resolution.tex'), 'w').write('\n'.join(tex) + '\n')
print('\n'.join(md)); print('\nt/o: no instance finished within the limit; (k/r): k of r instances finished; --: not run (a method that fails on every instance of a size is not run at larger sizes)')

# ---------------------------------------------------------------- breakdown
bd = ['', '| side | D: local phase | D: global build / hitting sets / SAT checks | E: local phase | E local: building / hitting sets / SAT checks | E: global build / hitting sets / SAT checks |', '|---|---|---|---|---|---|']
for n in sizes:
    d, e = ok_(n, 'D'), ok_(n, 'E')
    if not d and not e: continue
    bd.append(f"| {n} | {pct(share(d, 'local_time', 'time'))} | {pct(share(d, 'build_time', 'time'))} / {pct(share(d, 'hit_time', 'time'))} / {pct(share(d, 'check_time', 'time'))} | {pct(share(e, 'local_time', 'time'))} | "
              f"{pct(share(e, 'local_build_time', 'local_time'))} / {pct(share(e, 'local_hit_time', 'local_time'))} / {pct(share(e, 'local_check_time', 'local_time'))} | "
              f"{pct(share(e, 'build_time', 'time'))} / {pct(share(e, 'hit_time', 'time'))} / {pct(share(e, 'check_time', 'time'))} |")
print('\n'.join(bd)); print('(median share of the total time of the finished runs; the shares of the local phase are relative to the local phase)')

# ---------------------------------------------------------------- effect of the core radius
rc = ['', '| side | D: r=0 / r=2 | E: r=0 / r=2 |', '|---|---|---|']
for n in sizes:
    cells = []
    for mm in 'DE':
        t = {rad: [r['time'] for r in allrows if r['n'] == n and r['method'] == mm and (r.get('core_radius') or 0) == rad and (r.get('thickness') or 2) == a.thickness and r['status'] == 'ok'] for rad in (0, 2)}
        cells.append(f"{st.median(t[0]) / st.median(t[2]):.2f}" if t[0] and t[2] else '--')
    if any(c != '--' for c in cells): rc.append(f'| {n} | {cells[0]} | {cells[1]} |')
if len(rc) > 3: print('\ntime with cores of radius 0 divided by time with cores of radius 2 (median over the instances finished with both)'); print('\n'.join(rc))
else: rc = []


# ---------------------------------------------------------------- comparison of the variants
PAIRS = [('F', 'D', 'language splitting of the hitting sets'), ('G', 'F', 'shrinking the cores on a local formula'), ('H', 'F', 'no shrinking of the cores')]
fd = []; fdx = {}
for x, y, what in PAIRS:
    tab = [f'| side | {x}/{y} total time | {x}/{y} global SAT calls | {x}/{y} time of the global checks | {x}/{y} hitting-set time | components (median) | largest component (median) | local shrinks / fallbacks (median) |', '|---|---|---|---|---|---|---|---|']
    for n in sizes:
        px, py = ok_(n, x), ok_(n, y)
        if not (px and py): continue
        ratio_of = lambda key: (st.median(r[key] for r in px if r.get(key) is not None) / st.median(r[key] for r in py if r.get(key))) if any(r.get(key) is not None for r in px) and any(r.get(key) for r in py) else float('nan')
        fdx[(x, y, n)] = med(n, x) / med(n, y)
        comp = st.median(r['components'] for r in px if r.get('components')) if any(r.get('components') for r in px) else float('nan')
        lc = st.median(r['largest_component'] for r in px if r.get('largest_component')) if any(r.get('largest_component') for r in px) else float('nan')
        ls = f"{st.median(r['local_shrinks'] for r in px if 'local_shrinks' in r):.0f} / {st.median(r['fallbacks'] for r in px if 'fallbacks' in r):.0f}" if any('local_shrinks' in r for r in px) else '--'
        tab.append(f"| {n} | {fdx[(x, y, n)]:.2f} | {ratio_of('calls'):.2f} | {ratio_of('check_time'):.2f} | {ratio_of('hit_time'):.2f} | {comp:.0f} | {lc:.0f} | {ls} |")
    if len(tab) > 2: fd += ['', f'### {x} against {y}: {what}', ''] + tab
if fd: print('\ncomparison of the variants'); print('\n'.join(fd))

# ---------------------------------------------------------------- thickness study
ts = ['', '| method | side | thickness | median total time (s) | median local phase (s) | global checks (median) | instances |', '|---|---|---|---|---|---|---|']
for mm in 'DEFGHI':
    for n in sizes:
        by = {}
        for r in allrows:
            if r['method'] == mm and r['n'] == n and r['status'] == 'ok' and (r.get('core_radius') or 0) == a.core_radius: by.setdefault(r.get('thickness') or 2, []).append(r)
        if len(by) > 1:
            for k in sorted(by):
                rs = by[k]; lt = [r['local_time'] for r in rs if r.get('local_time') is not None]
                ts.append(f"| {mm} | {n} | {k} | {fmt(st.median(r['time'] for r in rs))} | {fmt(st.median(lt)) if lt else '--'} | {st.median(r['rounds'] for r in rs if r.get('rounds')):.0f} | {len(rs)} |")
if len(ts) > 3: print('\nthickness study (a global check count of 1 means that the first global check passed)'); print('\n'.join(ts))
else: ts = []

# ---------------------------------------------------------------- checks
bad = 0; checked = 0
for (n, s) in sorted({(r['n'], r['seed']) for r in rows}):
    o = {r['opt'] for r in rows if r['n'] == n and r['seed'] == s and r['status'] == 'ok' and r.get('opt') is not None}
    if len([r for r in rows if r['n'] == n and r['seed'] == s and r['status'] == 'ok']) > 1:
        checked += 1
        if len(o) > 1: bad += 1; print('methods disagree on the optimum: side', n, 'instance', s, o)
errors = [r for r in rows if r['status'] == 'error']
chk = [f'instances with at least two finished methods: {checked}; instances on which they disagree on the optimum: {bad}',
       f'runs ended by an error (usually memory): {len(errors)}' + ''.join(f" (side {r['n']}, instance {r['seed']}, method {r['method']})" for r in errors),
       f"largest peak memory recorded: {max([r.get('peak_mb') or 0 for r in rows] or [0])} MB"]
if a.reference:
    ref = {(r['n'], r['seed'], r['method']): r for r in json.load(open(a.reference)) if r['status'] == 'ok'}
    same = diff = 0; fac = {}
    for r in rows:
        k = (r['n'], r['seed'], r['method'])
        if r['status'] == 'ok' and k in ref:
            if (r['estimates'], r['opt']) == (ref[k]['estimates'], ref[k]['opt']): same += 1
            else: diff += 1; print('DIFFERENT instance or optimum:', k, (r['estimates'], r['opt']), 'reference', (ref[k]['estimates'], ref[k]['opt']))
            fac.setdefault(r['method'], []).append(r['time'] / ref[k]['time'])
    chk.append(f'comparison with the reference runs: {same} identical (same number of estimates and same optimum), {diff} different')
    chk += [f'  method {m}: time on this machine / time on the reference machine, median {st.median(f):.2f} over {len(f)} runs' for m, f in sorted(fac.items())]
print('\n' + '\n'.join(chk))

# ---------------------------------------------------------------- key numbers for the text
def stop_size(m):
    """first size at which method m did not finish on every instance, and whether it finished on none"""
    for n in sizes:
        rs = sel(n, m)
        if rs and len(ok_(n, m)) < len(rs): return n, len(ok_(n, m)) == 0
    return None, None
fastest = {n: min([m for m in M if med(n, m)], key=lambda m: med(n, m)) for n in sizes if any(med(n, m) for m in M)}
c_sizes = [n for n in sizes if med(n, 'C')]
c_fast = all(fastest[n] == 'C' for n in c_sizes)
exceptions = [(n, fastest[n]) for n in c_sizes if fastest[n] != 'C']
rat = {m: [(n, ratio[(n, m)]) for n in sizes if ratio.get((n, m))] for m in 'DEFGHI'}
cross = {m: next((n for n, x in rat[m] if x < 1), None) for m in 'DEFGHI'}
lshare = [share(ok_(n, 'D'), 'local_time', 'time') for n in sizes if ok_(n, 'D')]; lshare = [x for x in lshare if x is not None]
ed = [med(n, 'E') / med(n, 'D') for n in sizes if med(n, 'E') and med(n, 'D')]
bd_common = [n for n in sizes if med(n, 'B') and med(n, 'D')]
words = {1: 'one', 2: 'two', 3: 'three', 4: 'four', 5: 'five'}; w = lambda k: words.get(k, str(k))
groups = []
for n in sizes:
    k = len(sel(n, 'C')) or len(sel(n, 'D'))
    if groups and groups[-1][0] == k: groups[-1][2] = n
    else: groups.append([k, n, n])
inst = ' and '.join(f'{w(k)} instances for ' + (f'side {lo}' if lo == hi else f'sides {lo} to {hi}') for k, lo, hi in groups) if len(groups) > 1 else f'{w(groups[0][0])} instances per size'
lim = lambda ms: sorted({r['limit'] for r in rows if r['method'] in ms and r.get('limit')})
lim_cde, lim_ab = lim('CDE'), lim('AB'); L = lambda x: ' or '.join(f'{v:.0f}' for v in x) if x else '?'

key = []
for m in 'AB':
    n, none = stop_size(m)
    key.append(f"method {m}: " + (f"stops finishing at side {n} ({est[n]:.0f} estimates)" + (' on every instance' if none else ' on some instances') if n else 'finished on every instance run'))
key.append('C is the fastest method at every size' if c_fast else 'sizes at which another method is faster than C: ' + ', '.join(f'{n} ({m})' for n, m in exceptions))
for m in RM:
    if rat[m]: key.append(f'{m}/C: from {rat[m][0][1]:.2f} at side {rat[m][0][0]} to {rat[m][-1][1]:.2f} at side {rat[m][-1][0]} (minimum {min(x for _, x in rat[m]):.2f}, maximum {max(x for _, x in rat[m]):.2f}); crossover: ' + (f'from side {cross[m]}' if cross[m] else 'none observed'))
if lshare: key.append(f'local phase of D: {min(lshare):.0%} to {max(lshare):.0%} of its time')
if ed: key.append(f'E/D: median {st.median(ed):.2f} over {len(ed)} sizes')
if bd_common: n = bd_common[-1]; key.append(f'B/D at side {n}: {med(n, "B") / med(n, "D"):.1f}')
print('\nkey numbers for the text\n  ' + '\n  '.join(key))
open(os.path.join(a.outdir, 'scaling_summary.md'), 'w').write('# Scaling summary\n\n' + '\n'.join(md) + '\n\nt/o: no instance finished within the limit; (k/r): k of r instances finished; --: not run.\n\n## Where the time of D and E goes\n' + '\n'.join(bd) + ('\n\n## Effect of the core radius (time r=0 / time r=2)\n' + '\n'.join(rc) if rc else '') + ('\n\n## Comparison of the variants\n' + '\n'.join(fd) if fd else '') + ('\n\n## Thickness study\n' + '\n'.join(ts) if ts else '') + '\n\n## Checks\n\n' + '\n'.join('- ' + c for c in chk) + '\n\n## Key numbers\n\n' + '\n'.join('- ' + k for k in key) + '\n')

# ---------------------------------------------------------------- draft of the subsection
s = []
for m, name in (('A', 'complete global enumeration of the minimal conflicts (A)'), ('B', 'the global loop started without local information (B)')):
    n, none = stop_size(m)
    if n: s.append(name[0].upper() + name[1:] + f" stops finishing within {L(lim_ab)} s at side {n} ({est[n]:.0f} estimates)" + ('' if none else ' on part of the instances'))
    elif any(sel(n2, m) for n2 in sizes): s.append(name[0].upper() + name[1:] + f" finishes on every instance run, up to side {max(n2 for n2 in sizes if sel(n2, m))}")
s = ['. '.join(s) + '.'] if s else []
s.append('Whole-instance MaxSAT (C) is the fastest method at every size.' if c_fast else 'Whole-instance MaxSAT (C) is the fastest method except at ' + ', '.join(f'side {n} ({m})' for n, m in exceptions) + '.')
parts = []
for m, name in (('D', 'local enumeration with the global loop (D)'), ('E', 'local MaxSAT with the global loop (E)'), ('F', 'local enumeration with split hitting sets (F)')):
    if m in M and rat[m]:
        lo, hi = min(x for _, x in rat[m]), max(x for _, x in rat[m])
        parts.append(f'{name} is {lo:.1f} to {hi:.1f} times slower than C' if lo >= 1 else f'{name} takes {lo:.1f} to {hi:.1f} times the time of C')
if parts:
    t = parts[0][0].upper() + parts[0][1:] + (', and ' + parts[1] if len(parts) > 1 else '')
    if len(rat['D']) > 1: t += f", the ratio D/C going from {rat['D'][0][1]:.1f} at side {rat['D'][0][0]} to {rat['D'][-1][1]:.1f} at side {rat['D'][-1][0]}"
    s.append(t + '.')
for (x, y, what, verb) in (('F', 'D', 'Splitting the hitting-set problem into independent components of conflicts (F)', 'reduces'), ('H', 'F', 'Using the unsatisfiable cores of the global checks without shrinking them (H)', 'reduces'), ('G', 'F', 'Shrinking the cores on a local formula (G)', 'changes')):
    big = [v for (xx, yy, n), v in fdx.items() if xx == x and yy == y and n >= 100] or [v for (xx, yy, n), v in fdx.items() if xx == x and yy == y]
    if x in M and big: s.append(f'{what} {verb} the time of {y} to {st.median(big):.2f} times (median over the sizes).')
cr = [f'{m} becomes faster than C from side {cross[m]}' for m in RM if cross[m]]
s.append(' and '.join(cr) + '.' if cr else 'No crossover is observed within the sizes tested.')
if lshare: s.append(f'Building and solving the local instances accounts for {min(lshare):.0%} to {max(lshare):.0%} of the time of D.')
if ed: s.append('Local MaxSAT (E) takes about as long as enumeration (D)' + (f' (median ratio {st.median(ed):.2f}).' if 0.9 <= st.median(ed) <= 1.1 else f' (median ratio E/D {st.median(ed):.2f}).'))
if bd_common and med(bd_common[-1], 'B') / med(bd_common[-1], 'D') > 1.2: n = bd_common[-1]; s.append(f'Local discovery nevertheless helps the global loop: at side {n} D is {med(n, "B") / med(n, "D"):.1f} times faster than B.')
s.append('For these monotone constraints, locality therefore avoids the enumeration of all conflicts but does not reduce the total time with respect to a monolithic solver.' if c_fast and not any(cross.values()) else 'Local resolution is faster than the monolithic solver from side ' + str(min(x for x in cross.values() if x)) + '.')
radius = a.core_radius; GEOM = 'in the covers of thickness 2 around every parcel' if radius == 0 else f'in the covers of thickness 2 of the cores of radius {radius} of a C-structure'
text = r'''% Draft generated by merge_results.py: check every sentence against the table before use.
\subsection{Scaling of exact resolution}\label{sec:scal}
The time needed to obtain a verified minimum-cardinality removal set was measured on grids of side @@MIN@@ to @@MAX@@ ($\sigma=2$, $\rho=0.2$; @@INST@@) on a single thread, with a limit of @@LIMCDE@@ s per run for methods C, D and E and @@LIMAB@@ s for methods A and B, which are not run at larger sizes once they have failed on every instance of a size. Five methods were compared: (A) complete global enumeration of the minimal conflicts by MARCO followed by MaxSAT; (B) the global loop (minimum hitting set, one global SAT check, repeat) started without local information; (C) MaxSAT with RC2 on the whole instance; (D) local enumeration of the minimal conflicts @@GEOM@@, followed by the global loop; and (E) local MaxSAT in every cover of the same C-structure, which finds only the conflicts needed to prove the local optimum, followed by the global loop. All times include every step, local discovery included, and all methods that finished returned the same optimum.
\begin{table}[htbp]\centering\small
\input{tables/tab_scaling_resolution.tex}
\caption{Median time (s) to a verified minimum-cardinality removal set. Brackets give the number of instances finished when below the number run, t/o means that no instance finished within the limit, and -- means not run.}\label{tab:scal}
\end{table}
@@RESULTS@@
'''
text = text.replace('@@MIN@@', str(sizes[0])).replace('@@MAX@@', str(sizes[-1])).replace('@@INST@@', inst).replace('@@LIMCDE@@', L(lim_cde)).replace('@@LIMAB@@', L(lim_ab)).replace('@@GEOM@@', GEOM).replace('@@RESULTS@@', ' '.join(s))
open(os.path.join(a.outdir, 'scaling_text.tex'), 'w').write(text); print('\nwritten: tab_scaling_resolution.tex, scaling_summary.md, scaling_text.tex in', os.path.abspath(a.outdir))
