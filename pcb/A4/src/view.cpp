#include <cmath>
#include <algorithm>
#include <vector>
#include <cstdint>
#include <iostream>
using namespace std;
// Orthographic CAD rasterizer. Vertex coordinates in pixels, z toward viewer. RGB and z-buffer shading.
extern "C" void raster(int w,int h,int n,float *v,int32_t *f,uint8_t *c,float *dep,uint8_t *img,float px) {
 vector<float> norm(w*h,1);
 for(int i=0;i<n;i++){
  auto a=v+f[3*i]*3,b=v+f[3*i+1]*3,d=v+f[3*i+2]*3;
  float u=b[0]-a[0],r=b[1]-a[1],s=d[0]-a[0],t=d[1]-a[1];
  float D=u*t-r*s; if(abs(D)<.00001)continue;
  float dx=((b[2]-a[2])*t-(d[2]-a[2])*r)/D,dy=(-(b[2]-a[2])*s+(d[2]-a[2])*u)/D;
  float light=(.34*dx+.55*dy+.78)/sqrt(1+dx*dx+dy*dy);
  int x1=max(0,int(ceil(min({a[0],b[0],d[0]})))),x2=min(w-1,int(max({a[0],b[0],d[0]})));
  int y1=max(0,int(ceil(min({a[1],b[1],d[1]})))),y2=min(h-1,int(max({a[1],b[1],d[1]})));
  for(int y=y1;y<=y2;y++)for(int x=x1;x<=x2;x++){
   float X=x-a[0],Y=y-a[1],U=(X*t-Y*s)/D,V=(Y*u-X*r)/D;
   if(U<-.000001||V<-.000001||U+V>1.000001)continue;
   int k=y*w+x; float z=a[2]+dx*X+dy*Y;
   if(z<dep[k])continue;
   dep[k]=z; norm[k]=.60+.55*max(.0f,light);
   for(int j=0;j<3;j++)img[k*4+j]=c[i*3+j];
   img[k*4+3]=255;
  }
 }
 vector<vector<pair<int,int>>> off(12);
 for(int m=0;m<12;m++)for(float l=1;l<px*7;l*=1.7){
  float a=m*M_PI/6+.193+l*.115;
  off[m].push_back({round(l*cos(a)),round(l*sin(a))});
 }
 for(int y=0;y<h;y++)for(int x=0;x<w;x++){
  int k=y*w+x;if(!img[k*4+3])continue;
  float occ=0;
  for(auto &q:off){
   float best=0;
   for(auto [i,j]:q){
    if((unsigned)(y+j)>=h||(unsigned)(x+i)>=w)break;
    float dz=dep[k+i+j*w]-dep[k]-.02f*px;
    if(dz>0)best=max(best,dz/sqrt(dz*dz+i*i+j*j));
   }
   occ+=best;
  }
  float gain=norm[k]*(1-.054*occ);
  for(int j=0;j<3;j++)img[k*4+j]=clamp(int(6+img[k*4+j]*gain),0,255);
 }
}
