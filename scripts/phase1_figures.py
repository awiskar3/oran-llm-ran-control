#!/usr/bin/env python3
"""Generate scientific figures only from final tables, label any partial rows."""
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


def main():
    root=Path('reports/phase1'); out=root/'figures';out.mkdir(exist_ok=True)
    levels={int(p.name[1]):json.loads(p.read_text()) for p in root.glob('l*_analysis.json')}
    for level,result in levels.items():
        rows=result['models']
        if not rows:
            continue
        df=pd.DataFrame(rows)
        x=np.arange(len(df)); fig,ax=plt.subplots(figsize=(max(9,len(df)*.6),5))
        labels=[r['model']+(' [partial]' if not r['complete'] else '') for r in rows]
        values=df.headroom.to_numpy(dtype=float)
        ci=np.array(df.headroom_ci95.tolist(),dtype=float)
        ax.bar(x,values,color='#36798a');ax.errorbar(x,values,yerr=np.vstack((np.maximum(0,values-ci[:,0]),np.maximum(0,ci[:,1]-values))),fmt='none',color='black',capsize=3)
        ax.axhline(0,color='gray',linestyle='--');ax.axhline(1,color='gray',linestyle='--')
        ax.set_xticks(x,labels,rotation=70,ha='right');ax.set_ylabel('Empirical headroom');ax.set_title(f'L{level}: baseline-normalized performance')
        fig.tight_layout();fig.savefig(out/f'l{level}_headroom.png',dpi=180);plt.close(fig)
        columns=[k for k in ('invalid','cut_off','top_label','copies_example','harmed') if k in df]
        fig,ax=plt.subplots(figsize=(6,max(4,len(df)*.35)))
        img=ax.imshow(df[columns].fillna(0).to_numpy(),vmin=0,vmax=1,cmap='magma')
        ax.set_xticks(range(len(columns)),columns,rotation=35,ha='right');ax.set_yticks(range(len(labels)),labels)
        fig.colorbar(img,ax=ax,label='Rate/share');fig.tight_layout();fig.savefig(out/f'l{level}_failures.png',dpi=180);plt.close(fig)
        # Measured request latency only: deliberately not labeled E2E task latency.
        fig,ax=plt.subplots(figsize=(8,5))
        ax.scatter(df.inference_request_s,df.headroom)
        for row in rows:
            ax.annotate(row['model'],(row['inference_request_s'],row['headroom']),fontsize=7)
        ax.set_xscale('log');ax.set_xlabel('Inference request seconds (Apple Metal; includes competing simulation load)')
        ax.set_ylabel('Headroom');ax.set_title(f'L{level}: descriptive request-latency tradeoff; not isolated efficiency')
        fig.tight_layout();fig.savefig(out/f'l{level}_request_tradeoff.png',dpi=180);plt.close(fig)
        pairs=result['pairs']
        if pairs:
            fig,ax=plt.subplots(figsize=(8,4));ys=np.arange(len(pairs))
            for y,p in zip(ys,pairs):
                lo,hi=p['paired_credible_ci95'];delta=p['delta'];band=p['mde_six_pair']
                ax.plot([-band,band],[y,y],lw=12,color='#dedede',zorder=0)
                ax.errorbar(delta,y,xerr=[[max(0,delta-lo)],[max(0,hi-delta)]],fmt='o',color='#36798a')
            ax.axvline(0,color='black',lw=.8);ax.set_yticks(ys,[p['ft'] for p in pairs]);ax.set_xlabel('Fine-tune minus base accuracy/success')
            ax.set_title(f'L{level}: paired 95% credible intervals; gray = planning MDE')
            fig.tight_layout();fig.savefig(out/f'l{level}_domain_effect.png',dpi=180);plt.close(fig)


if __name__=='__main__':
    main()
