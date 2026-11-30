"""Recall and validity curves against the cover thickness for four noise levels (one marker and line style per level).
Run from the repository root:  python figures/fig_recall.py
Reads the model and results of the repository; writes into figures/output/."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'code'))
from paths import P, OUT
import json
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
plt.rcParams.update({'pdf.fonttype': 42, 'font.family': 'serif', 'font.size': 9, 'axes.spines.top': False, 'axes.spines.right': False})
cur = {int(k): v for k, v in json.load(open(OUT('recall_curves.json'))).items()}
val = {1: [0, .22, .62, .89, .99, 1, 1, 1, 1, 1, 1], 2: [0, .04, .17, .50, .81, .96, 1, 1, 1, 1, 1], 3: [0, .04, .04, .19, .57, .81, .99, 1, 1, 1, 1], 4: [0, 0, .01, .06, .45, .63, .90, .97, .99, 1, 1]}
# one marker, one line style and one grey level per noise level: distinguishable without colour
sty = {1: dict(marker='o', ls='-',  color='black',   mfc='black', ms=4.4, lw=1.3),
       2: dict(marker='s', ls='--', color='#4a4a4a', mfc='white', ms=4.4, lw=1.3),
       3: dict(marker='^', ls='-.', color='#7a7a7a', mfc='#7a7a7a', ms=5.0, lw=1.3),
       4: dict(marker='D', ls=':',  color='black',   mfc='white', ms=4.2, lw=1.6)}
fig, axs = plt.subplots(1, 2, figsize=(7.2, 2.8))
for s, y in cur.items(): axs[0].plot(range(len(y)), y, label=f'$\\sigma={s}$', **sty[s])
for s, y in val.items(): axs[1].plot(range(len(y)), y, label=f'$\\sigma={s}$', **sty[s])
axs[0].set_xlabel('cover thickness $k$'); axs[0].set_ylabel('share of true conflicts found'); axs[0].set_ylim(0, 1.02); axs[0].set_title('(a) conflict recall of local parts', fontsize=8)
axs[1].set_xlabel('cover thickness $k$'); axs[1].set_ylabel('share of valid removal sets'); axs[1].set_ylim(0, 1.02); axs[1].set_title('(b) validity of removal sets built locally', fontsize=8)
for a in axs: a.legend(frameon=False, fontsize=7, loc='lower right', handlelength=2.8, markerscale=1.0)
plt.tight_layout(); plt.savefig(OUT('fig3_recall_validity.pdf'), bbox_inches='tight'); plt.close()
