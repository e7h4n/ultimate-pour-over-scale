"""Wire centerline control points in assembly XYZ (mm). Maintain two original nominal lengths."""
import numpy as np
from scipy.optimize import brentq
from scipy.interpolate import CubicSpline
def curve(q):
 t=np.r_[0,np.cumsum(np.linalg.norm(np.diff(q,axis=0),axis=1))]
 return CubicSpline(t,q)(np.linspace(0,t[-1],int(t[-1]*10+1)))
def length(P):return np.linalg.norm(np.diff(P,axis=0),axis=1).sum()
def bridge(i,d):
 if not i:
  q=[[8.6,-99,7.95],[8.68,-101.7,7.96],[8.25,-104.8,7.98],[6.3,-107.65,8.02],[3,-109.4,8.05],[-2.8,-109.85,8.08],[-9.7,-109.85,8.08],[-15.3,-109.65,8.1],[-19,-108.85,8.17],[-21.8,-106.45,8.49],[-22.78,-103.15,8.85],[-22.88,-99.4,9.22],[-22.85,-96.0,9.33]]+[[-23.1,-92.7+d*.27,9.91],[-24.65,-89+d*.68,10.34],[-28.5,-87.1+d,10.27],[-35,-86.75+d,9.5],[-41,-86.9+d,8.5],[-45.8,-88+d*.91,8.35],[-48.0,-90.6+d*.73,8.3],[-48.65,-94+d*.4,8.4],[-48.65,-99,9.3],[-48.65,-104,11.7],[-48.65,-107.65,13.46],[-48.58,-110.5,13.9],[-47.85,-112.88,13.95],[-46.25,-114.28,13.95],[-44.2,-114.7,13.95]]
 else:
  q=[[7.95,-99,10.75],[7.76,-101.4,10.7],[6.58,-104,10.54],[4.04,-106.09,10.28],[.45,-106.8,9.89],[-5,-106.95,8.72],[-10,-106.95,8.21],[-15,-106.83,8.05],[-18.1,-106.02,7.88],[-20.1,-103.67,7.76],[-20.55,-100.35,7.69],[-20.52,-96.5,7.72]]+[[-20.95,-92+d*.37,7.82],[-23.1,-87+d*.68,8.05],[-27.8,-84+d*.99,8.37],[-34.5,-83.55+d,8.65],[-41,-83.72+d,8.44],[-46.3,-84.95+d*.94,8.42],[-49.85,-88.4+d*.71,8.39],[-51.22,-93.0+d*.31,8.36],[-51.22,-99,8.52],[-51.22,-106,9.93],[-51.22,-113,11.19],[-51.22,-118.6,11.94],[-50.75,-122.5,12.7],[-49.3,-124.95,13.59],[-46.88,-126.32,13.95],[-44.2,-126.7,13.95]]
 return curve(q)
def free(i):
 f=lambda d:length(bridge(i,d))-[113.19,129.42][i]
 return bridge(i,brentq(f,-3,6))
def ntc(p):
 i=np.argmin(abs(np.r_[0,np.linalg.norm(np.diff(p,axis=0),axis=1).cumsum()]-51))
 q=curve([p[27],p[39],p[52],p[63],[-18.6,-45.79,9.35],[-20.5,-46.85,9.91],[-20.99,-49.66,10.1],[-20.92,-53.45,10.1],p[i],p[i+24]])
 a,j=[np.argmin(np.linalg.norm(q-z,axis=1)) for z in (p[52],p[i])]
 return np.r_[p[:52],q[a:j],p[i:]]
def rear(p,j):
 t=np.argmin(abs(p[:,1]+95.5))
 x=p[t,0];y=-97.34-1.05*j;u=-29.65-2*j;r=3.36
 theta=np.linspace(0,np.pi/2,55)
 # Two tangent quadrants with a straight section. Ramp upwards after clearing the guide.
 q=np.vstack((np.linspace(p[t,:2],[x,y],31)[:-1],np.c_[x+r-r*np.cos(theta),y-r*np.sin(theta)],
   np.linspace([x+r,y-r],[u-r,y-r],34)[1:-1],
   np.c_[u-r+r*np.sin(theta),y-2*r+r*np.cos(theta)],np.linspace([u,y-2*r],[u,-107.4],31)[1:]))
 arc=np.r_[0,np.linalg.norm(np.diff(q,axis=0),axis=1).cumsum()]
 tt=np.clip((arc-3.3)/(arc[-1]-3.3),0,1)
 return np.r_[p[:t],np.c_[q,p[t,2]+(15.12-p[t,2])*(3*tt**2-2*tt**3)]]
def speaker(p,j):
 x=20.1+.8*j;y=-112.55+1.1*j;u=42.55+2.5*j
 i=np.argmin(abs(p[:,1]+96.67))
 q=curve([p[i-1],p[i],[x,-101,8.38],[x,-106.5,8.65],[x+.65,y-1.8+4,9],[x+2.5,y+.45,9.3],[x+5,y,9.52],[33,y,9.6],[u-4,y,10.25],[u-1.8,y-.45,11.1],[u-.25,y-2.2,12.25],[u,y-4,12.82],[u,-117.95,13.65],[u,-120.25,15.33]])
 h=np.argmin(np.linalg.norm(q-p[i],axis=1))
 return np.r_[p[:i],q[h:]]
