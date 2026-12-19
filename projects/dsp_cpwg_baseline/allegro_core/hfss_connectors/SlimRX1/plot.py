from route import *
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties
font=FontProperties(fname='C:/Windows/Fonts/msyh.ttc')
fig,(ax,sub)=plt.subplots(1,2,figsize=(10.6,7.6),gridspec_kw={'width_ratios':[1.6,1]},layout='constrained')
for panel,limits,title in [(ax,(38.5,64,-1,37),'J15 至 U5  ·  RX1 全路径'),(sub,(53,60,28,36),'DSP 端放大')]:
    panel.set_aspect('equal')
    panel.set_title(title,fontproperties=font,pad=11)
    panel.set_xlim(*limits[:2]);panel.set_ylim(*limits[2:])
    panel.set_xlabel('X (mm)');panel.set_ylabel('Y (mm)')
    panel.grid(alpha=.14)
    for state,c,s,label in [(False,'#ccd5dc',4,'移除的地孔'),(True,'#007e86',10,'保留的地孔')]:
        pts=[(float(v['x_mm']),float(v['y_mm'])) for v in vias if v['net']=='GND' and v['keep']==state]
        panel.scatter(*zip(*pts),s=s if panel==ax else s*3,color=c,label=label,lw=0,zorder=3)
    for p in sh.get_parts(trace):
        panel.fill(*p.exterior.xy,facecolor='#c65128',edgecolor='none',zorder=4)
    panel.scatter(*zip(*[dsp[n] for n in ['D3','C1']]),s=16 if panel==ax else 142,c='#007e86',ec='#23415b',lw=.6,zorder=5,label='DSP 参考地球')
    panel.scatter(*zip(*[(float(v['x_mm']),float(v['y_mm'])) for v in vias if v['net'] in nets]),s=36 if panel==ax else 70,c='#ee683c',ec='black',lw=.7,label='RX1 信号孔',zorder=5)
    panel.scatter([p.x for p in jgrounds],[p.y for p in jgrounds],s=26,marker='s',color='#253753',label='J15 地脚')
for n,dx,dy in [('D2',-.65,1.15),('D1',1,1),('D3',-1.6,.2),('C1',1.1,-.8)]:
    x,y=dsp[n]
    sub.annotate(n,(x,y),(x+dx,y+dy),arrowprops={'arrowstyle':'-','color':'#475868'},bbox=dict(facecolor='white',edgecolor='none'),zorder=6)
sub.legend(loc='upper center',bbox_to_anchor=(.5,-.14),prop=font,frameon=False,ncol=2)
fig.savefig(base/'via_selection.png',dpi=145)
