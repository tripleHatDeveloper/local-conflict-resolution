"""Figure of the real block as a graph of parcels (verdict by shape, conflicts in black, groups of parcels in conflict as grey halos).
Run from the repository root:  python figures/fig_block.py
Reads the model and results of the repository; writes into figures/output/."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'code'))
from paths import P, OUT
import json, collections
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt, networkx as nx
from matplotlib.lines import Line2D
from matplotlib.patches import Polygon
from scipy.spatial import ConvexHull
plt.rcParams.update({'pdf.fonttype': 42, 'font.family': 'serif', 'font.size': 9})
M = json.load(open(P('lifted_model.json'))); V = json.load(open(P('verdicts.json')))
rank = {'safe (in no conflict)': 0, 'suspect (only in non-minimum minimal repairs)': 1, 'ambiguous (in some minimum-loss repairs)': 2, 'certainly erroneous (in every minimum-loss repair)': 3}
pv = collections.defaultdict(int)
for j, (p, k, v) in enumerate(M['est']): pv[p] = max(pv[p], rank[V[str(j)]])
G = nx.Graph()
for a, b, l in M['edges']: G.add_edge(a, b)
d = json.load(open(P('marco.json'))); conf = [tuple(sorted({M['est'][c - 54776][0] for c in m})) for m in d['muses']]
pairs = {c for c in conf if len(c) == 2}
pos = nx.kamada_kawai_layout(G)
# groups of parcels linked by conflicts (the explanation of the removals)
H = nx.Graph(); H.add_edges_from(pairs); groups = [sorted(c) for c in nx.connected_components(H)]
fig, ax = plt.subplots(figsize=(6.4, 4.9))
# halos
for g in groups:
    pts = [pos[n] for n in g]
    if len(g) == 2:
        ax.plot([pts[0][0], pts[1][0]], [pts[0][1], pts[1][1]], color='#e4e4e4', lw=21, solid_capstyle='round', zorder=0)
    else:
        import numpy as np
        P = np.array(pts); hv = ConvexHull(P).vertices
        ax.add_patch(Polygon(P[hv], closed=True, fc='#e4e4e4', ec='#e4e4e4', lw=19, joinstyle='round', zorder=0))
nx.draw_networkx_edges(G, pos, ax=ax, edge_color='#b5b5b5', width=0.7)
for (a, b) in pairs:
    if G.has_edge(a, b): nx.draw_networkx_edges(G, pos, edgelist=[(a, b)], ax=ax, edge_color='black', width=2.6)
for a, b in [c for c in pairs if not G.has_edge(*c)]:
    ax.plot([pos[a][0], pos[b][0]], [pos[a][1], pos[b][1]], ls=(0, (4, 2.5)), color='black', lw=1.9, zorder=2)
style = {0: dict(marker='o', s=40, fc='#dcdcdc', ec='#666666', lw=.7),
         1: dict(marker='D', s=150, fc='white', ec='black', lw=1.6),
         2: dict(marker='s', s=170, fc='#8a8a8a', ec='black', lw=1.2),
         3: dict(marker='o', s=215, fc='black', ec='black', lw=1.2)}
for r, kw in style.items():
    ns = [n for n in G.nodes if pv.get(n, 0) == r]
    xs = [pos[n][0] for n in ns]; ys = [pos[n][1] for n in ns]
    ax.scatter(xs, ys, zorder=3, **kw)
for n in G.nodes:
    if pv.get(n, 0): ax.text(pos[n][0], pos[n][1], n[1:], ha='center', va='center', fontsize=6.6, zorder=4, color='white' if pv[n] == 3 else 'black', weight='bold' if pv[n] in (2, 3) else 'normal')
ax.axis('off')
leg = [Line2D([0], [0], marker='o', ls='', mfc='#dcdcdc', mec='#666666', ms=5, label='safe estimate'),
       Line2D([0], [0], marker='D', ls='', mfc='white', mec='black', mew=1.5, ms=8, label='suspect'),
       Line2D([0], [0], marker='s', ls='', mfc='#8a8a8a', mec='black', ms=8, label='ambiguous'),
       Line2D([0], [0], marker='o', ls='', mfc='black', mec='black', ms=9, label='necessarily removed'),
       Line2D([0], [0], color='black', lw=2.6, label='conflict between adjacent parcels'),
       Line2D([0], [0], color='black', ls=(0, (4, 2.5)), lw=1.9, label='conflict across 2--3 steps'),
       Line2D([0], [0], color='#e4e4e4', lw=10, solid_capstyle='round', label='group of parcels in conflict')]
ax.legend(handles=leg, loc='upper center', bbox_to_anchor=(0.5, 0.0), ncol=4, fontsize=6.8, frameon=False, handlelength=2.2, columnspacing=1.6)
plt.savefig(OUT('fig2_block.pdf'), bbox_inches='tight'); plt.close()
print('groups:', groups)
