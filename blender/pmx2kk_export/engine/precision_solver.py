"""Small positive-definite box QP, with a projected-gradient convergence check."""
import numpy as np

def box_quadratic(a,b,low,high,penalty,initial):
    h=a.T@a+np.diag(penalty**2);g=a.T@b;x=np.clip(initial,low,high).copy()
    for _ in range(300):
        gradient=h@x-g
        blocked=((x<=low+1e-9)&(gradient>=0))|((x>=high-1e-9)&(gradient<=0))|(high-low<1e-10)
        free=np.flatnonzero(~blocked)
        if not len(free) or np.max(abs(gradient[free]))<1e-11:break
        d=np.zeros(len(x));d[free]=np.linalg.solve(h[np.ix_(free,free)],-gradient[free])
        # A reduced Newton step may point outwards at an active bound whose
        # gradient points inwards. Use a feasible scaled gradient in that case.
        outward=((x<=low+1e-9)&(d<0))|((x>=high-1e-9)&(d>0))
        if outward.any():
            d=-gradient/np.maximum(np.diag(h),1e-12);d[blocked]=0
            d[((x<=low+1e-9)&(d<0))|((x>=high-1e-9)&(d>0))]=0
        positive=d>1e-15;negative=d<-1e-15
        alpha=min(1.,np.min((high[positive]-x[positive])/d[positive],initial=1.),np.min((low[negative]-x[negative])/d[negative],initial=1.))
        denom=d@h@d
        if denom>0:alpha=min(alpha,max(0.,-(gradient@d)/denom))
        if alpha<=1e-12:break
        x=np.clip(x+alpha*d,low,high)
    return x
