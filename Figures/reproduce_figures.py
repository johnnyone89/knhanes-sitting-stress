"""Rebuild Figures 1, 2 and A1 with Python 3, matplotlib, numpy and pandas.
Run: python reproduce_figures.py
Reads the new primary sample (8,041) from Methods/results and Prediction/results.
Input files contain aggregate estimates, not participant records.
"""
from pathlib import Path
from argparse import ArgumentParser

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import StrMethodFormatter

HERE = Path(__file__).resolve().parent
p = ArgumentParser(description=__doc__)
p.add_argument("--out", type=Path, default=HERE)
args = p.parse_args()
args.out.mkdir(exist_ok=True, parents=True)
def read(path):
    return pd.read_csv(HERE.parent/path, float_precision="round_trip")
curve=read("Methods/results/grid_eligible.csv")
anchors=read("Methods/results/probabilities.csv").query(
    "analysis == 'eligible' and hours in [8, 11, 13, 15]"
).drop(columns="analysis")
co=read("Methods/results/contrasts.csv").query("analysis == 'eligible'")
performance=read("Prediction/results/XGB_Weighted_Performance.csv").set_index("model")
intervals=read("Prediction/results/XGB_Fixed_OOF_Intervals.csv")
# Check anchors and their limits against the separate primary plotting grid.
# Methods/check.R compares the restricted sample with the archived estimates.
checked = curve.merge(anchors.astype({"hours":float}), on=["hours", "meets_guideline"], validate="one_to_one")
assert len(checked) == 8 and len(curve) == 90
for col in ["probability_pct", "CI_low_pct", "CI_high_pct"]:
    np.testing.assert_allclose(checked[col + "_x"], checked[col + "_y"], atol=1e-8, rtol=0)
ap = anchors.pivot(index="hours",columns="meets_guideline",values="probability_pct")
dd = ap.iloc[1:] - ap.loc[8]
for nm, v in zip(["below_guideline","meets_guideline","meets_minus_below"],
                 [dd[0], dd[1], dd[1]-dd[0]]):
    z = co[co.contrast == nm].set_index("hours").loc[dd.index]
    np.testing.assert_allclose(v, z.estimate_pp, rtol=0, atol=1e-8)
for row in intervals.itertuples():
    delta = performance.at[row.model,row.metric] - performance.at[row.reference,row.metric]
    assert abs(delta - row.delta) < 1e-10

plt.rcParams.update({
    "font.family":"sans-serif","font.sans-serif":["Liberation Sans","Arial","DejaVu Sans"],
    "font.size":8.5,"axes.titlesize":9.2,"axes.labelsize":8.5,
    "axes.linewidth":0.6,"axes.spines.top":False,"axes.spines.right":False,
    "xtick.labelsize":8.25,"ytick.labelsize":8.25,"axes.unicode_minus":True,
    "pdf.fonttype":42,"savefig.facecolor":"white","figure.facecolor":"white"
})
BLUE, GREEN, ORANGE = "#1A73E8", "#188038", "#E37400"
GRAY, DARK, RED = "#5F6368", "#202124", "#C00000"
groups = [(0, "below_guideline", BLUE,"o", "Below activity guideline"),
          (1, "meets_guideline", ORANGE,"s", "Meets activity guideline")]

plt.rcParams.update({"text.color":DARK, "axes.labelcolor":GRAY,"xtick.color":GRAY,"ytick.color":GRAY})

def sheet(width,height):
    return plt.figure(figsize=(width/25.4,height/25.4))
def clean(ax, axis="x"):
    ax.grid(axis=axis, color="#DADCE0", lw=.5)
    ax.set_axisbelow(True)
    ax.tick_params(length=0,width=.6,pad=4)
    ax.spines["left"].set_visible(False)
    ax.spines["bottom"].set_color("#BDC1C6")
    ax.spines["bottom"].set_linewidth(.62)
def panel(ax,letter,text):
    ax.set_title(f"({letter})   {text}",loc="left",pad=6,fontweight="bold",color=DARK)
def save(fig,stem,markup=False):
    pdf = args.out / (stem + ("_red" if markup else "") + ".pdf")
    fig.savefig(pdf,format="pdf",metadata={"CreationDate":None})
    fig.savefig(pdf.with_suffix(".png"), dpi=475)
    plt.close(fig)
def legend(fig,lines):
    handles = [Line2D([],[],color=c,marker=mark,ms=4.3,lw=1.4 if lines else 0,
                      ls=("-" if not a else "--") if lines else "none",label=txt) for a,nm,c,mark,txt in groups]
    fig.legend(handles=handles,loc="upper center",bbox_to_anchor=(.515,.996),
               ncol=2,frameon=False,borderaxespad=0,columnspacing=2,handletextpad=.65,fontsize=8.6)

def probability(markup):
    fig = sheet(150,121)
    hi,lo = (fig.add_axes([.12,b,.844,.313]) for b in [.585,.093])
    for a,nm,c,mark,txt in groups:
        v = curve[curve.meets_guideline == a].sort_values("hours")
        hi.fill_between(v.hours,v.CI_low_pct,v.CI_high_pct,color=c,alpha=.14,linewidth=0)
        hi.plot(v.hours,v.probability_pct,color=c,lw=1.7,ls="-" if a==0 else "--")
        v = anchors[anchors.meets_guideline == a]
        # Small horizontal displacement separates overlapping error bars.
        lo.errorbar(v.hours + (.09 if a else -.09),v.probability_pct,
                    yerr=[v.probability_pct-v.CI_low_pct,v.CI_high_pct-v.probability_pct],
                    fmt=mark,ms=4.9,capsize=2.6,lw=1.15,color=c)
    for ax in (hi,lo):
        ax.set_xlabel("Daily sedentary time (hours)")
        ax.set_ylabel("High perceived stress (%)")
        ax.set_ylim(24,52)
        ax.set_yticks([25,30,35,40,45,50])
        clean(ax,"y")
    hi.set_xlim(3.9,15.1)
    hi.set_xticks([4,6,8,11,13,15])
    lo.set_xlim(7.5,15.5)
    lo.set_xticks([8,11,13,15])
    if markup:
        for ax in [hi,lo]:
            ax.get_xticklabels()[-1].set_color(RED)
    panel(hi,"A","Standardized probability curves")
    panel(lo,"B","Standardized probabilities at selected durations")
    legend(fig,True)
    save(fig,"Fig1",markup)

def contrasts(markup):
    fig = sheet(150,102)
    hi,lo = (fig.add_axes([.215,b,.75,.293]) for b in [.585,.105])
    def forest(ax,nm,offset,mark,c):
        v = co[co.contrast == nm].set_index("hours").loc[[11,13,15]]
        ax.errorbar(v.estimate_pp,np.arange(3)+offset,
                    xerr=[v.estimate_pp-v.CI_low_pp,v.CI_high_pp-v.estimate_pp],
                    fmt=mark,color=c,ms=4.8,capsize=2.5,lw=1.15)
    for a,nm,c,mark,txt in groups:
        forest(hi,nm,.155 if a else -.155,mark,c)
    forest(lo,"meets_minus_below",0,"D",GREEN)
    for ax in (hi,lo):
        ax.set_yticks(range(3), ["11 vs. 8 hours","13 vs. 8 hours","15 vs. 8 hours"])
        ax.set_ylim(2.5,-.5)
        ax.set_xlim(-14,18)
        ax.set_xticks([-10,-5,0,5,10,15])
        ax.axvline(0,color=GRAY,ls="--",lw=.85)
        clean(ax)
    if markup:
        for label in lo.get_yticklabels():
            label.set_color(RED)
    hi.set_xlabel("Within-group probability difference (percentage points)")
    lo.set_xlabel("Meets minus below guideline (percentage points)")
    panel(hi,"A","Contrasts within activity categories")
    panel(lo,"B","Difference between activity-category contrasts")
    legend(fig,False)
    save(fig,"Fig2",markup)

def prediction():
    fig = sheet(120,84)
    hi,lo = (fig.add_axes([.251,b,.704,.282]) for b in [.625,.134])
    mod = ["baseline","sitting_only","activity_only","both"]
    labels = ["Basic covariates","+ Sedentary time","+ Activity status","+ Both behaviors"]
    perf = performance.loc[mod]
    hi.scatter(perf.AUROC,range(4),s=20,color=BLUE)
    for i,x in enumerate(perf.AUROC):
        hi.text(x+.015,i,f"{x:.4f}",va="center",fontsize=8.1)
    hi.set_xlim(.48,1.0)
    hi.axvline(.5,color=GRAY,lw=.7,ls="--")
    hi.set_yticks(range(4),labels)
    hi.set_ylim(3.5,-.5)
    hi.set_xlabel("Survey-weighted out-of-fold AUROC")
    c = intervals[(intervals.reference=="baseline")&(intervals.metric=="AUROC")].set_index("model").loc[mod[1:]]
    lo.errorbar(c.delta,range(3),xerr=[c.delta-c.CI_low,c.CI_high-c.delta],
                fmt="o",color=BLUE,ms=4.6,capsize=2.6,lw=1.08)
    lo.set_xlim(-.0043,.013)
    lo.set_xticks([-.004,0,.004,.008,.012])
    lo.xaxis.set_major_formatter(StrMethodFormatter("{x:.3f}"))
    lo.set_yticks(range(3),labels[1:])
    lo.set_ylim(2.5,-.5)
    lo.axvline(0,color=GRAY,ls="--",lw=.8)
    lo.set_xlabel("Change in AUROC versus basic covariates")
    panel(hi,"A","Absolute discrimination")
    panel(lo,"B","Incremental value and conditional 95% CIs")
    for ax in [hi,lo]:
        clean(ax)
        ax.tick_params(axis="y",labelsize=8)
    save(fig,"FigA1")

for revised in [False,True]:
    probability(revised)
    contrasts(revised)
prediction()
