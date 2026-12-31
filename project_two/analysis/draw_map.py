import os, pandas as pd, numpy as np, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from matplotlib.patches import Patch, Rectangle
C={"none":"#efefef","hold":"#257de0","low":"#f47230","ufls":"#00b894"}
TXT="#191919"; SUB="#666666"
P0=[0.5,0.6,0.7,0.8,0.9,1.0]; R=[0.02,0.05,0.10,0.15,0.20]
def cat(x):
    if x["limit time SAT [s]"]==0 and x["limit time FB [s]"]==0: return "none"
    if not (x["turns SAT"]>0 and x["turns FB"]==0): raise ValueError("legend does not fit this point")
    if x["UFLS FB"]>0: return "ufls"
    return "low" if x["f min FB"]<59.2 else "hold"
fig,axs=plt.subplots(1,2,figsize=(11,4.6))
held=pd.read_csv("check3_map.csv"); spec=pd.read_csv("check3_map_spec.csv")
SENS={}                                    # spec points where only some integer / PWM models lose synchronism (SAT)
if os.path.exists("check4_boundary.csv"):
    bd=pd.read_csv("check4_boundary.csv"); bd=bd[(bd.cond=="spec")&(bd.method=="sat")]
    for (p,r),g in bd.groupby(["P0","r"]):
        hit=g[g.turns>0].model.tolist()
        if 0<len(hit)<len(g): SENS[(round(p,1),round(r,2))]=", ".join(hit)
for ax,(d,title) in zip(axs,[(spec,"Limit 1.2 pu, 1.0 pu from 10 s after trip (main)"),(held,"Limit 1.2 pu held (comparison)")]):
    for _,x in d.iterrows():
        i,j=R.index(round(x.r,2)),P0.index(round(x.P0,1)); c=cat(x)
        ax.add_patch(Rectangle((i+0.04,j+0.04),0.92,0.92,color=C[c],lw=0))
        if c!="none":
            fg="white" if c in("hold","ufls") else TXT
            ax.text(i+0.5,j+0.58,f"SAT {x['UFLS SAT']:.1f} GW",ha="center",va="center",fontsize=8,color=fg)
            ax.text(i+0.5,j+0.30,f"FB {x['f min FB']:.3f} Hz",ha="center",va="center",fontsize=8,color=fg)
        if d is spec:
            h=held[(held.P0==x.P0)&(abs(held.r-x.r)<1e-9)].iloc[0]
            if c!="none" and h["limit time SAT [s]"]==0 and h["limit time FB [s]"]==0:
                ax.text(i+0.08,j+0.87,"new",fontsize=7,color=fg,va="center")
            if c=="none" and (round(x.P0,1),round(x.r,2)) in SENS:
                ax.text(i+0.5,j+0.5,"SAT slips in\n"+SENS[(round(x.P0,1),round(x.r,2))]+" only",ha="center",va="center",fontsize=7,color=SUB)
    ax.set_xlim(0,5); ax.set_ylim(0,6); ax.set_xticks(np.arange(5)+0.5); ax.set_xticklabels([f"{int(r*100)} %" for r in R])
    ax.set_yticks(np.arange(6)+0.5); ax.set_yticklabels([f"{p:.1f}" for p in P0])
    ax.set_xlabel("GFM share r",color=SUB); ax.set_ylabel("Pre-trip power command P0 [pu]",color=SUB)
    ax.set_title(title,fontsize=10,color=TXT); ax.tick_params(colors=SUB,length=0)
    for s in ax.spines.values(): s.set_visible(False)
fig.legend(handles=[Patch(color=C["none"],label="Limit not reached (SAT = FB)"),
                    Patch(color=C["hold"],label="SAT slips with UFLS; FB holds, f min >= 59.2 Hz"),
                    Patch(color=C["low"],label="SAT slips with UFLS; FB holds, f min < 59.2 Hz"),
                    Patch(color=C["ufls"],label="SAT slips with UFLS; FB also sheds load")],
           loc="lower center",ncol=2,frameon=False,fontsize=8.5,bbox_to_anchor=(0.5,0.0))
fig.suptitle("Trip B (3.3 GW), averaged model: where SAT and FB differ",fontsize=11,color=TXT)
fig.text(0.5,-0.04,"Python discrete model with the board's grid update (1.024 ms). Cell text: SAT load shed, FB lowest frequency.",ha="center",fontsize=7.5,color=SUB)
fig.tight_layout(rect=(0,0.1,1,0.95)); fig.savefig("check3_map.png",dpi=170,bbox_inches="tight")
