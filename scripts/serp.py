import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Arc, FancyArrowPatch
from matplotlib import rcParams
rcParams.update({'font.family':'Liberation Sans','mathtext.fontset':'custom','mathtext.rm':'Liberation Sans','mathtext.it':'Liberation Sans:italic'})
NAV='#1f3a5f'; GR='#555555'; TE='#2a6f8f'
fig,ax=plt.subplots(figsize=(1430/200,740/200),dpi=200)
ax.set_xlim(0,1430);ax.set_ylim(710,0);ax.axis('off')
ax.add_patch(Rectangle((328,59),882,376,fc='#eaf2e4',ec=NAV,lw=2.2,zorder=1))
y=59+23.5
while y<435: ax.plot([328,1210],[y,y],color='#b9d6b0',lw=0.8,zorder=1.5); y+=47
for x0 in (622,675,728): ax.add_patch(Rectangle((x0,224),176,235,fc='#9fbfd0',ec='#7fa6bd',alpha=0.30,lw=1,zorder=2))
ax.add_patch(Rectangle((675,129),176,235,fc='#e7cf9e',ec='#d8b87a',alpha=0.45,lw=1.2,ls='--',zorder=2))
ys=[59,153,247,341,435]
for yy in ys: ax.plot([239,1298],[yy,yy],color=NAV,lw=2.2,zorder=3)
for a,b in ((59,153),(247,341)): ax.add_patch(Arc((239,(a+b)/2),94,94,theta1=90,theta2=270,color=NAV,lw=2.2,zorder=3))
for a,b in ((153,247),(341,435)): ax.add_patch(Arc((1298,(a+b)/2),94,94,theta1=-90,theta2=90,color=NAV,lw=2.2,zorder=3))
xs=[239+53*i for i in range(21)]
for yy in ys: ax.scatter(xs,[yy]*21,s=14,color='black',zorder=4)
for yy in (59,247,435): ax.annotate('',xy=(388,yy),xytext=(356,yy),arrowprops=dict(arrowstyle='-|>,head_width=0.3,head_length=0.6',color=NAV,lw=0,mutation_scale=16),zorder=5)
for yy in (153,341): ax.annotate('',xy=(1150,yy),xytext=(1182,yy),arrowprops=dict(arrowstyle='-|>,head_width=0.3,head_length=0.6',color=NAV,lw=0,mutation_scale=16),zorder=5)
def dbl(p,q,c): ax.annotate('',xy=q,xytext=p,arrowprops=dict(arrowstyle='<|-|>,head_width=0.18,head_length=0.35',color=c,lw=1.3,shrinkA=0,shrinkB=0,mutation_scale=8),zorder=6)
dbl((604,230),(604,452),TE); ax.text(585,388,'A',color=TE,fontsize=9,ha='center',va='center',zorder=7,bbox=dict(fc='white',ec='none',pad=1))
dbl((628,473),(793,473),TE); ax.text(710,489,'L',color=TE,fontsize=9,ha='center',va='center',zorder=7,bbox=dict(fc='white',ec='none',pad=1))
ax.plot([922,922],[436,466],color=GR,lw=1);ax.plot([975,975],[436,466],color=GR,lw=1)
dbl((924,459),(973,459),GR); ax.text(948,492,r'$d_F = L\,(1-f)$',color=GR,fontsize=9,ha='center',va='center')
dbl((1266,66),(1266,147),GR); ax.text(1160,105,r'$d_L = A\,(1-s)$',color=GR,fontsize=9,ha='center',va='center',bbox=dict(fc='white',ec='none',pad=1),zorder=7)
dbl((1215,35),(1292,35),GR); ax.text(1254,10,'L/2',color=GR,fontsize=8,ha='center',va='center')
ax.text(650,22,'Límite de la parcela (surcos paralelos a las líneas de vuelo)',color=NAV,fontsize=9,ha='center',va='center')
ax.add_patch(Rectangle((85,472),72,74,fc='white',ec=NAV,lw=2.2))
ax.text(121,509,'D/A',color=NAV,fontsize=8,fontweight='bold',ha='center',va='center')
ax.text(121,582,'zona de despegue\ny aterrizaje',color=NAV,fontsize=8,ha='center',va='center',linespacing=1.1)
ax.plot([80,126],[659,659],color=NAV,lw=2.2); ax.text(142,660,'ruta y sentido de vuelo',fontsize=9,va='center')
ax.scatter([103],[691],s=14,color='black'); ax.text(142,691,'punto de disparo',fontsize=9,va='center')
ax.add_patch(Rectangle((520,652),42,15,fc='#9fbfd0',ec='#7fa6bd',alpha=0.5)); ax.text(575,660,'huellas consecutivas (traslape frontal f)',fontsize=9,va='center')
ax.add_patch(Rectangle((520,684),42,15,fc='#e7cf9e',ec='#d8b87a',alpha=0.7,ls='--')); ax.text(575,691,'huella en la línea vecina (traslape lateral s)',fontsize=9,va='center')
fig.savefig('serp.png',dpi=200,facecolor='white',bbox_inches='tight',pad_inches=0.03)
