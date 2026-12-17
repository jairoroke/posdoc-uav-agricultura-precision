import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import rcParams
rcParams['mathtext.fontset']='custom'
rcParams['mathtext.rm']='Liberation Sans'
rcParams['mathtext.it']='Liberation Sans:italic'
rcParams['mathtext.bf']='Liberation Sans:bold'
rcParams['mathtext.sf']='Liberation Sans'
rcParams['font.family']='Liberation Sans'
Q=r'\qquad\qquad'
E={
'image31':r'$\mathrm{IoU}(A,B)=\dfrac{|A\cap B|}{|A\cup B|}$',
'image32':r'$P=\dfrac{TP}{TP+FP}'+Q+r'R=\dfrac{TP}{TP+FN}'+Q+r'F_1=\dfrac{2\,P\,R}{P+R}=\dfrac{2\,TP}{2\,TP+FP+FN}$',
'image33':r'$\mathrm{AP}=\dfrac{1}{101}\Sigma_{r\,\in\,\{0,\;0.01,\;\ldots,\;1\}}\,p_{\mathrm{interp}}(r),'+Q+r'p_{\mathrm{interp}}(r)=\max_{\tilde{r}\,\geq\,r}\;p(\tilde{r})$',
'image34':r'$\mathrm{mAP@0.5}=\dfrac{1}{K}\Sigma_{k=1}^{K}\mathrm{AP}_k(0.5)'+Q+r'\mathrm{mAP@[0.5:0.95]}=\dfrac{1}{K}\Sigma_{k=1}^{K}\dfrac{1}{10}\Sigma_{t\,\in\,T}\mathrm{AP}_k(t)$',
'image35':r'$\mathrm{Exactitud}=\dfrac{\Sigma_c\,n_{cc}}{N}'+Q+r'F_{1,\,\mathrm{macro}}=\dfrac{1}{C}\Sigma_{c=1}^{C}F_{1,\,c}'+Q+r'\mathrm{Especificidad}=\dfrac{TN}{TN+FP}$',
'image36':r'$\kappa_w=1-\dfrac{\Sigma_{i,j}\,w_{ij}\,O_{ij}}{\Sigma_{i,j}\,w_{ij}\,E_{ij}},'+Q+r'w_{ij}=\dfrac{(i-j)^2}{(k-1)^2},'+Q+r'E_{ij}=O_{i\cdot}\;O_{\cdot j}$',
'image37':r'$I_j=100\,\dfrac{d_j}{n_j}'+Q+r'\mathrm{MAE}=\dfrac{1}{n}\Sigma_{j=1}^{n}\left|\hat{I}_j-I_j\right|'+Q+r'R^2=1-\dfrac{\Sigma_j\,(I_j-\hat{I}_j)^2}{\Sigma_j\,(I_j-\bar{I})^2}$',
}
import re
E={k:re.sub(r'(\\Sigma_\{[^{}]*\}\^\{[^{}]*\})',r'\1\\,',v) for k,v in E.items()}
E={k:re.sub(r'(\\Sigma_\{t\\,\\in\\,T\})',r'\1\\,',v) for k,v in E.items()}
for k,s in E.items():
    fig=plt.figure(figsize=(0.01,0.01))
    fig.text(0,0,s,fontsize=9)
    fig.savefig(k+'.png',dpi=300,bbox_inches='tight',pad_inches=0.02,facecolor='white')
    plt.close(fig)
print('ok')
