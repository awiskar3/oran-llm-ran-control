#!/usr/bin/env python3
"""Generate scientific figures only from final tables, label any partial rows."""
import json
import argparse
import os
import hashlib
import subprocess
from pathlib import Path
os.environ.setdefault('MPLCONFIGDIR',str(Path('.phase1_runtime/matplotlib').resolve()))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import FancyBboxPatch
from matplotlib.transforms import Bbox


def label_points(ax,frame,xcolumn,ycolumn,fontsize=7,label_column='model'):
    """Place labels with leader lines without shifting measured observations."""
    ax.figure.canvas.draw();renderer=ax.figure.canvas.get_renderer();bounds=ax.get_window_extent(renderer)
    occupied=[text.get_window_extent(renderer) for text in ax.texts]
    points=[ax.transData.transform((r[xcolumn],r[ycolumn])) for r in frame.to_dict('records')]
    occupied.extend(Bbox.from_bounds(x-4,y-4,8,8) for x,y in points)
    legend=ax.get_legend()
    if legend is not None:
        occupied.append(legend.get_window_extent(renderer))
    for r in sorted(frame.to_dict('records'),key=lambda r:r[xcolumn],reverse=True):
        xy=(r[xcolumn],r[ycolumn]);placement=None
        for distance in range(4,101,8):
            for dx,dy in ((4,distance),(4,-distance),(-4,distance),(-4,-distance),(20,distance),(-20,-distance)):
                ha='left' if dx>0 else 'right'
                temporary=ax.annotate(r[label_column],xy,xytext=(dx,dy),textcoords='offset points',ha=ha,fontsize=fontsize)
                box=temporary.get_window_extent(renderer).expanded(1.02,1.15);temporary.remove()
                if (bounds.contains(box.x0,box.y0) and bounds.contains(box.x1,box.y1) and
                    not any(box.overlaps(previous) for previous in occupied)):
                    placement=(dx,dy,ha,box);break
            if placement:
                break
        if placement is None:
            placement=(4,4,'left',box)
        dx,dy,ha,box=placement;occupied.append(box)
        ax.annotate(r[label_column],xy,xytext=(dx,dy),textcoords='offset points',ha=ha,fontsize=fontsize,
                    arrowprops=dict(arrowstyle='-',color='gray',lw=.45))


def load_levels(root):
    # Stress analyses share the l1 prefix but have a different scoring schema.
    return {level:json.loads((root/f'l{level}_analysis.json').read_text())
            for level in (0,1,2) if (root/f'l{level}_analysis.json').exists()}


def interval_errors(values, lower, upper):
    """Discard floating-point endpoint noise without hiding invalid intervals."""
    errors=np.asarray([np.asarray(values)-np.asarray(lower),
                       np.asarray(upper)-np.asarray(values)],dtype=float)
    if np.any(errors < -1e-12):
        raise ValueError('Interval does not contain its plotted point estimate')
    return np.maximum(errors,0)


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--reports-root',default='reports/phase1');args=ap.parse_args()
    root=Path(args.reports_root); out=root/'figures';out.mkdir(parents=True,exist_ok=True)
    levels=load_levels(root)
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
        cmap=plt.get_cmap('magma').copy();cmap.set_bad('#bdbdbd')
        img=ax.imshow(df[columns].to_numpy(dtype=float),vmin=0,vmax=1,cmap=cmap,aspect='auto')
        ax.set_xticks(range(len(columns)),columns,rotation=35,ha='right');ax.set_yticks(range(len(labels)),labels)
        fig.colorbar(img,ax=ax,label='Rate/share');fig.tight_layout();fig.savefig(out/f'l{level}_failures.png',dpi=180);plt.close(fig)
        # Request latency is descriptive and spans hardware tiers; do not imply
        # that cross-tier timing is a controlled efficiency comparison.
        fig,ax=plt.subplots(figsize=(8,5))
        tier_column=df['tier'] if 'tier' in df else pd.Series(['unspecified']*len(df),index=df.index)
        for tier,indices in tier_column.groupby(tier_column).groups.items():
            group=df.loc[indices]
            ax.scatter(group.inference_request_s,group.headroom,label=tier)
        key=[]
        for plot_id,row in enumerate(df.to_dict('records'),start=1):
            key.append(dict(plot_id=plot_id,model=row['model'],tier=row.get('tier','unspecified'),
                            inference_request_s=row['inference_request_s'],headroom=row['headroom']))
        pd.DataFrame(key).to_csv(root/f'l{level}_request_tradeoff_key.csv',index=False)
        plot_frame=df.copy();plot_frame['plot_id']=[f'{i:02d}' for i in range(1,len(df)+1)]
        label_points(ax,plot_frame,'inference_request_s','headroom',label_column='plot_id')
        ax.set_xscale('log');ax.set_xlabel('Inference request seconds (hardware tiers are not directly comparable)')
        ax.set_ylabel('Headroom');ax.set_title(f'L{level}: descriptive request latency; not end-to-end task efficiency')
        ax.legend(title='Serving tier',fontsize=7)
        ax.margins(x=.18,y=.12)
        fig.tight_layout()
        fig.savefig(out/f'l{level}_request_tradeoff.png',dpi=180);plt.close(fig)
        pairs=result['pairs']
        if pairs:
            fig,ax=plt.subplots(figsize=(8,4));ys=np.arange(len(pairs))
            for y,p in zip(ys,pairs):
                lo,hi=p['paired_credible_ci95'];delta=p['delta'];band=p['mde_six_pair'] if p.get('comparison_family','primary-six')=='primary-six' else p['mde_unadjusted']
                if band is not None:
                    ax.plot([-band,band],[y,y],lw=12,color='#dedede',zorder=0)
                ax.errorbar(delta,y,xerr=[[max(0,delta-lo)],[max(0,hi-delta)]],fmt='o',color='#36798a')
            ax.axvline(0,color='black',lw=.8);ax.set_yticks(ys,[p['ft'] for p in pairs]);ax.set_xlabel('Fine-tune minus base accuracy/success')
            ax.set_title(f'L{level}: paired 95% credible intervals; gray = planning MDE')
            fig.tight_layout();fig.savefig(out/f'l{level}_domain_effect.png',dpi=180);plt.close(fig)
    if (root/'l1_severity.csv').exists():
        severity=pd.read_csv(root/'l1_severity.csv')
        fig,axes=plt.subplots(2,2,figsize=(12,8),sharey=True)
        for ax,label in zip(axes.flat,('congestion','coverage','interference','slice_imbalance')):
            for model,group in severity[severity.label==label].groupby('model'):
                group=group.sort_values('severity');ax.errorbar(group.severity,group.rate,
                    yerr=interval_errors(group.rate,group.ci_low,group.ci_high),marker='o',label=model,alpha=.65,capsize=2)
            ax.set_title(label);ax.set_xticks([0,1],['less severe','more severe']);ax.set_ylim(0,1.02);ax.set_ylabel('Correct classification rate')
        handles,labels=axes.flat[0].get_legend_handles_labels();fig.legend(handles,labels,loc='center right',fontsize=7)
        fig.tight_layout(rect=(0,0,.8,1));fig.savefig(out/'l1_severity.png',dpi=180);plt.close(fig)
    if 1 in levels and levels[1]['models']:
        ordered=sorted(levels[1]['models'],key=lambda r:r['balanced_accuracy'])
        selected=list(dict.fromkeys([ordered[-1]['model'],ordered[len(ordered)//2]['model']]))
        collapsed=sorted(ordered,key=lambda r:r['top_label'],reverse=True)
        candidate=next((r['model'] for r in collapsed if r['model'] not in selected),collapsed[0]['model'])
        selected=list(dict.fromkeys([*selected,candidate]))
        fig,axes=plt.subplots(1,len(selected),figsize=(6*len(selected),5),squeeze=False)
        for ax,model in zip(axes.flat,selected):
            df=pd.read_csv(root/f'l1_confusion_{model}.csv',index_col=0)
            counts=df.to_numpy();normalized=counts/np.maximum(1,counts.sum(axis=1,keepdims=True))
            ax.imshow(normalized,vmin=0,vmax=1,cmap='Blues')
            ax.set_xticks(range(len(df.columns)),df.columns,rotation=60,ha='right',fontsize=8)
            ax.set_yticks(range(len(df.index)),df.index,fontsize=8);ax.set_title(model);ax.set_xlabel('Predicted');ax.set_ylabel('True')
            for i in range(counts.shape[0]):
                for j in range(counts.shape[1]):
                    ax.text(j,i,str(counts[i,j]),ha='center',va='center',fontsize=8,color='white' if normalized[i,j]>.5 else 'black')
        fig.tight_layout();fig.savefig(out/'l1_confusions.png',dpi=180);plt.close(fig)
    if (root/'l2_strata.csv').exists():
        strata=pd.read_csv(root/'l2_strata.csv');models=strata.model.unique()
        fig,ax=plt.subplots(figsize=(12,max(4,len(models)*.4)))
        matrix=strata.pivot(index='model',columns='stratum',values='rate')
        img=ax.imshow(matrix.to_numpy(),vmin=0,vmax=1,cmap='viridis',aspect='auto')
        ax.set_xticks(range(len(matrix.columns)),matrix.columns,rotation=60,ha='right',fontsize=7)
        ax.set_yticks(range(len(matrix)),matrix.index,fontsize=8);fig.colorbar(img,ax=ax,label='Success rate')
        ax.set_title('L2 feasible environment × intent strata; sparse-stratum intervals in tables')
        fig.tight_layout();fig.savefig(out/'l2_strata.png',dpi=180);plt.close(fig)
    if 2 in levels and levels[2]['models']:
        rows=levels[2]['models'];df=pd.DataFrame(rows);fig,ax=plt.subplots(figsize=(10,max(4,len(rows)*.4)))
        parts=[('robust success',df.robust),('success within noise margin',df.success_or_accuracy-df.robust),
               ('intent met but guard violated',df.met_but_harmed),('intent unmet/invalid',1-df.met)]
        left=np.zeros(len(rows))
        for label,values in parts:
            ax.barh(range(len(rows)),values,left=left,label=label);left+=values
        ax.set_yticks(range(len(rows)),df.model);ax.set_xlim(0,1);ax.set_xlabel('Fraction of evaluated tasks');ax.legend(fontsize=8)
        fig.tight_layout();fig.savefig(out/'l2_robustness.png',dpi=180);plt.close(fig)
    if (root/'efficiency_tasks.csv').exists() and (root/'efficiency_tasks.csv').stat().st_size>2:
        efficiency=pd.read_csv(root/'efficiency_tasks.csv')
        for level,result in levels.items():
            performance=pd.DataFrame(result['models'])[['model','headroom']]
            data=efficiency[efficiency.level==level].merge(performance,on='model')
            tiers=data.tier.unique()
            if not len(tiers):
                continue
            fig,axes=plt.subplots(1,len(tiers),figsize=(8*len(tiers),5),squeeze=False)
            for ax,tier in zip(axes.flat,tiers):
                df=data[data.tier==tier].sort_values('mean_task_s');frontier=[];best=-np.inf
                for _,row in df.iterrows():
                    if row.headroom>best:
                        frontier.append(row);best=row.headroom
                    ax.errorbar(row.mean_task_s,row.headroom,xerr=[[row.mean_task_s-row.mean_task_ci_low],[row.mean_task_ci_high-row.mean_task_s]],fmt='o',color='#36798a')
                ax.plot([r.mean_task_s for r in frontier],[r.headroom for r in frontier],color='#a24033',label='empirical Pareto frontier')
                ax.set_xscale('log');ax.set_xlabel('Observed benchmark task seconds');ax.set_ylabel('Full-set Metal benchmark headroom');ax.set_title(f'L{level}: {tier}');ax.legend(fontsize=8)
                if 'CPU' in tier:
                    ax.text(.02,.02,'Accuracy axis uses the full Metal run; CPU task-subset scores are reported separately.',transform=ax.transAxes,fontsize=7,wrap=True)
                ax.margins(x=.18,y=.15)
            fig.tight_layout()
            for ax,tier in zip(axes.flat,tiers):
                label_points(ax,data[data.tier==tier],'mean_task_s','headroom',fontsize=6)
            fig.savefig(out/f'l{level}_pareto.png',dpi=180);plt.close(fig)
    fig,ax=plt.subplots(figsize=(12,7));ax.set_xlim(0,3);ax.set_ylim(0,4.5);ax.axis('off')
    columns=[['L0: specification knowledge','Frozen four-option MCQs','Uniform model request\n8-token output cap','Option-number extraction','Accuracy; audit sensitivity'],
             ['L1: telemetry interpretation','Balanced simulated snapshots','Uniform model request\n128-token output cap','Root-cause extraction','Balanced accuracy / macro-F1\nKPI and count references'],
             ['L2: configuration decisions','Snapshot + intent + current knobs','Uniform model request\n1024-token output cap','JSON / allowed-knob validation','Uncached or identified simulation\nIntent success, guards, gain']]
    for column,labels in enumerate(columns):
        ax.text(column+.5,4.25,labels[0],ha='center',va='center',fontsize=12,fontweight='bold')
        for row,label in enumerate(labels[1:]):
            y=3.6-row
            patch=FancyBboxPatch((column+.08,y-.3),.84,.6,boxstyle='round,pad=.02',
                                facecolor=('#e5eff1','#d2e5e8','#e5eff1','#f0e4d5')[row],edgecolor='#36798a')
            ax.add_patch(patch);ax.text(column+.5,y,label,ha='center',va='center',fontsize=10)
            if row<3:
                ax.annotate('',xy=(column+.5,y-.67),xytext=(column+.5,y-.33),arrowprops=dict(arrowstyle='->',color='#36798a'))
    fig.tight_layout();fig.savefig(out/'benchmark_pipeline.png',dpi=180);fig.savefig(out/'benchmark_pipeline.svg');plt.close(fig)
    inputs=[root/f'l{level}_analysis.json' for level in levels]
    inputs.extend(p for p in [root/'l1_severity.csv',root/'l2_strata.csv',root/'efficiency_tasks.csv'] if p.exists())
    inputs.extend(root.glob('l1_confusion_*.csv'))
    sha=lambda path:hashlib.sha256(Path(path).read_bytes()).hexdigest()
    manifest=dict(git_commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),
        source_sha256=sha(__file__),matplotlib_version=matplotlib.__version__,
        dataset_sha256={str(level):r['dataset_sha256'] for level,r in levels.items()},
        inputs={str(p):sha(p) for p in sorted(inputs)},
        figures={str(p):sha(p) for p in sorted(out.iterdir()) if p.suffix in ('.png','.svg')})
    (root/'figure_manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')


if __name__=='__main__':
    main()
