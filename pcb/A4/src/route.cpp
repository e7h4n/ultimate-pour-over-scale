// Float 33 deterministic rectilinear/octilinear grid router. Input mm, output center lines.
#include <bits/stdc++.h>
using namespace std;
constexpr double step=.05,via=.19;
int W,H,M,L;
inline int id(double x,double y,int l){return l*M+int(round(y/step))*W+int(round(x/step));}
inline int ix(int a){return a%W;}inline int iy(int a){return a%M/W;}inline int layer(int a){return a/M;}
double X(int a){return ix(a)*step;} double Y(int a){return iy(a)*step;}
struct Cell{
 int owner=-999;short d=900,d2=900;
 int get(int n) const{return owner==n?d2:d;}
 void put(int n,int v){
  if(n==owner){if(v<d)d=v;return;}
  if(v<d){d2=d;d=v;owner=n;}else d2=min<int>(d2,v);
 }
};
struct Pad{int n,l; double x,y,w,h; string name;};
struct Line{int n,l;double x,y,u,v,w;};
vector<Cell> obs,holes;
vector<unsigned char> padMask;
vector<Line> traces;
vector<vector<Pad>> pins;
vector<string> nets;
vector<int> planes;
vector<vector<int>> planepts;
vector<int> dista,parent,tag;
int iteration=0;
int special=-1;
struct Cost{int cost,d,j;bool operator<(const Cost &b)const{return cost==b.cost?d<b.d:cost>b.cost;}};
void rect(int net,int l,double x,double y,double a,double b,double u,double v,double r,bool track,bool isp=false){
 const double slack=.79+r;
 int x0=max(0,int((min(x,u)-a-slack)/step)),x1=min(W-1,int((max(x,u)+a+slack)/step)+1);
 int y0=max(0,int((min(y,v)-b-slack)/step)),y1=min(H-1,int((max(y,v)+b+slack)/step)+1);
 double dx=u-x,dy=v-y,dd=dx*dx+dy*dy;
 for(int j=y0;j<=y1;j++)for(int i=x0;i<=x1;i++){
  double vx=i*step-x,vy=j*step-y;
  if(track&&dd>0){double t=clamp((vx*dx+vy*dy)/dd,0.,1.);vx-=t*dx;vy-=t*dy;}
  else {vx=max(0.,abs(vx)-a);vy=max(0.,abs(vy)-b);}
  double d=sqrt(vx*vx+vy*vy)-r;
  if(d>.78)continue;
  int p=j*W+i, value=int(floor(d*1000+.00001));
  if(net==-1)value-=150;
  for(int k=(l<0?0:l);k<(l<0?L:l+1);k++)obs[p+k*M].put(net,value);
  holes[p].put(net,value);
  if(isp&&d<.17)padMask[p]=max<int>(padMask[p],(l<0||net<0)?2:1);
  if(track&&l==-1&&d<.225)padMask[p]=2;
 }
}
void addline(Line t,bool log=true){
 if(log)traces.push_back(t);
 rect(t.n,t.l,t.x,t.y,0,0,t.u,t.v,t.w/2,true);
 if(t.l<0&&t.n>0&&planes[t.n])planepts[t.n].push_back(id(t.x,t.y,0));
}
int metric(int a,int b){
 int x=abs(ix(a)-ix(b)),y=abs(iy(a)-iy(b));
 return 10*max(x,y)+4*min(x,y);
}
int orderid=0;
bool solve(int n,vector<int>&sources,Pad goal,double width,bool plane,bool force,int tight=0){
 bool clocked=nets[n].rfind("RAD",0)==0||nets[n].rfind("TF",0)==0;
 int attempt=++iteration;
 int wid=int(round(width*500)),clear=wid+105;
 int target=id(goal.x,goal.y,max(goal.l,0));
 priority_queue<Cost> pq;
 auto heuristic=[&](int p){return plane?0:(metric(p,target)+(layer(p)!=goal.l?260:0));};
 for(int a:sources){
  if(obs[a].get(n)<clear)continue;
  dista[a]=0;tag[a]=attempt;parent[a]=-1;pq.push({heuristic(a),0,a});
 }
 const int offs[]={1,-1,W,-W,W+1,W-1,-W+1,-W-1};
 int count=0,best=-1,lim=INT_MAX;
 while(!pq.empty()){
  auto [cost,d,a]=pq.top();pq.pop();if(d!=dista[a])continue;
  if(d>=lim&&plane)break;
  if(++count>(plane?10000:990000))break;
  int l=layer(a),p=a%M;
  if(!plane&&(a==target||(goal.l<0&&a%M==target%M))){best=a;break;}
  if(plane){
   if(tight==0&&holes[p].get(n)>=295&&padMask[p]<2&&(!planes[n]||planes[n]==1||(planes[n]==4&&X(p)>.75&&X(p)<15.15&&Y(p)>4.6&&Y(p)<31.7)||(planes[n]==2&&X(p)>28.4&&X(p)<54.6&&Y(p)>11.9&&Y(p)<32.1)||(planes[n]==3&&X(p)>30.4&&X(p)<57.6&&Y(p)<10.8))){
    int pen=(padMask[p]?285:0)+(holes[p].get(n)<350?14:0);
    if(d+pen<lim){lim=d+pen;best=a;}
   }
   if(tight&&find(planepts[n].begin(),planepts[n].end(),p)!=planepts[n].end()){best=a;break;}
  }
  if(ix(a)<1||ix(a)>=W-1||iy(a)<1||iy(a)>=H-1)continue;
  for(int k=0;k<8;k++){
   int b=a+offs[k];
   int cap=obs[b].get(n);
   if(cap<clear)continue;
   int bend=(parent[a]==-1||a-parent[a]==offs[k]||layer(parent[a])!=l)?0:23;
   int score=d+(k<4?10:14)+bend+(cap<clear+23?2:0);
   if(!plane&&l>=2)score+=1;
   if(clocked && l==0 && X(b)>36.0 && X(b)<37.4 && Y(b)>21.1 && Y(b)<29.4)score+=70;
   // Discourage passing signals underneath the precision bridge filters or across the DSI launch.
   if(l==0&&X(b)>47&&X(b)<60&&Y(b)>23.3&&Y(b)<27.65)score+=35;
   if(X(b)<14.8&&Y(b)>4.8&&nets[n].rfind("A",0)!=0&&nets[n].rfind("IN",0)!=0&&nets[n].rfind("P",0)!=0&&nets[n].rfind("N",0)!=0)score+=4;
   if(tag[b]==attempt&&dista[b]<=score)continue;
   parent[b]=a;tag[b]=attempt;dista[b]=score;
   int hh=heuristic(b);pq.push({score+(force?hh:hh*13/10),score,b});
  }
  if(!plane&&obs[a].get(n)>=clear&&holes[p].get(n)>=295&&padMask[p]<2){
   for(int k=0;k<L;k++)if(l!=k){
    int b=p+k*M;if(obs[b].get(n)<clear)continue;int score=d+((nets[n]=="XN"||nets[n]=="XP"||nets[n].rfind("LX",0)==0||nets[n].rfind("SW",0)==0)?2500:(clocked?640:330))+(padMask[p]?450:0);
    if(tag[b]==attempt&&dista[b]<=score)continue;
    parent[b]=a;tag[b]=attempt;dista[b]=score;pq.push({score+heuristic(b),score,b});
   }
  }
 }
 if(best<0)return false;
 if(plane&&!tight)addline({n,-1,X(best),Y(best),X(best),Y(best),2*via});
 int to=best;
 for(int a=best;a>=0;){
  sources.push_back(a);
  int b=parent[a];if(b<0)break;
  if(layer(a)!=layer(b)){
   addline({n,-1,X(a),Y(a),X(a),Y(a),2*via});
   for(int i=0;i<L;i++)sources.push_back(a%M+i*M);
   to=b;
  }else if(parent[b]<0||a-b!=b-parent[b]){
   addline({n,layer(a),X(to),Y(to),X(b),Y(b),width});to=b;
  }
  a=b;
 }
 return true;
}
int errors=0;
void route(int n,double width){
 auto pp=pins[n];if(pp.empty())return;
 if(planes[n]){
  stable_sort(pp.begin(),pp.end(),[](auto&a,auto&b){return a.w*a.h<b.w*b.h;});
  for(auto&pin:pp){
   if(pin.l<0)continue;
   vector<int> pts={id(pin.x,pin.y,pin.l)};bool linked=false;
   double w=min(width,max(.12,min(pin.w,pin.h)));
   int nearest=9999;for(auto q:planepts[n])nearest=min(nearest,metric(pts[0],q));
   if(nearest<=170)linked=solve(n,pts,pin,w,true,0,1) && true;
   if(!linked)for(double t:{w,.18,.12,.1})if(t<=w&&solve(n,pts,pin,t,true,0)){linked=true;break;}
   if(!linked)linked=solve(n,pts,pin,.1,true,1,1);
   if(!linked){errors++;cerr<<"plane miss "<<nets[n]<<" "<<pin.name<<" at "<<pin.x<<","<<pin.y<<endl;}
  }
  return;
 }
 if(pp.size()<2)return;
 vector<int> seeds;
 auto seed=[&](Pad a){for(int i=0;i<L;i++)if(a.l==i||a.l<0)seeds.push_back(id(a.x,a.y,i));};
 seed(pp.front());pp.erase(pp.begin());
 while(!pp.empty()){
  int near=INT_MAX,index=-1;
  for(int i=0;i<(int)pp.size();i++)for(int p:seeds){
   int score=metric(p,id(pp[i].x,pp[i].y,0))+(pp[i].l<0||layer(p)==pp[i].l?0:200);
   if(score<near){near=score;index=i;}
  }
  auto goal=pp[index];bool done=false;
  for(double t:{width,.35,.25,.18,.14,.115,.1}){
   if(t>width)continue;
   for(int l=0;l<L;l++)if(goal.l<0||l==goal.l){
    Pad g=goal;if(goal.l<0&&l>0)continue;
    if(solve(n,seeds,g,t,false,t==.1)){done=true;break;}
   }
   if(done)break;
  }
  if(!done){errors++;cerr<<"miss "<<nets[n]<<" "<<goal.name<<" at "<<goal.x<<","<<goal.y<<" from "<<X(seeds[0])<<","<<Y(seeds[0])<<endl;}
  seed(goal);pp.erase(pp.begin()+index);
 }
}
void escape(){
 for(int k=0;k<3;k++)for(int n=1;n<(int)nets.size();n++){
  if(nets[n]=="XP"||nets[n]=="XN"||nets[n]=="CK_N"||nets[n]=="CK_P"||nets[n]=="D0_N"||nets[n]=="D0_P")continue;
  for(auto& p:pins[n]){
   bool u=p.name.rfind("U1.",0)==0,j=p.name.rfind("J1.",0)==0,other=p.name.rfind("U8.",0)==0;
   if(!(k==0?u:k==1?j:other)||p.w>1||p.h>1||p.l<0)continue;
   if(other&&(planes[n]||nets[n]=="SYS"||nets[n]=="CELL"||nets[n]=="VBUS"))continue;
   int num=stoi(p.name.substr(3));
   double dx=0,dy=0;
   if(j)dx=p.x<60.6?-1:1;
   else if(p.w>p.h)dx=p.x<(u?42:42)?-1:1;
   else dy=p.y<(u?25.85:5.1)?-1:1;
   int start=id(p.x,p.y,p.l);bool found=false;
   for(int dir:{num%2?1:-1,num%2?-1:1}){
    if(j)dir=((num-1)/2%2?-1:1)*(dir);
    for(int delta:{0,1,-1,2,-2}){
     double off=(u?.6:j?.49:.59)*dir;
     int end=id(p.x+off*dx+delta*step*dy,p.y+off*dy+delta*step*dx,p.l);
     if(holes[end%M].get(n)<295||padMask[end%M]>=2)continue;
     double width=.105;
     bool ok=true;
     for(int i=0;i<=20;i++)if(obs[id((X(start)*i+X(end)*(20-i))/20,(Y(start)*i+Y(end)*(20-i))/20,p.l)].get(n)<162)ok=false;
     if(!ok)continue;
     addline({n,p.l,X(start),Y(start),X(end),Y(end),width});
     addline({n,-1,X(end),Y(end),X(end),Y(end),.38});
     p.l=-1;p.x=X(end);p.y=Y(end);found=true;break;
    }
    if(found)break;
   }
   if(!found)cerr<<"no via "<<p.name<<" "<<nets[n]<<endl;
  }
 }
}
int main(){
 double w,h;int N;cin>>w>>h>>L>>N;W=round(w/step)+1;H=round(h/step)+1;M=W*H;
 obs.resize(M*L);holes.resize(M);padMask.resize(M);dista.resize(M*L);parent.resize(M*L);tag.resize(M*L);
 pins.resize(N);planes.resize(N);nets.resize(N);planepts.resize(N);
 for(int i=0;i<N;i++){int n;cin>>n>>nets[i]>>planes[i];}
 char c;
 while(cin>>c){
  if(c=='p'){
   Pad p;cin>>p.n>>p.l>>p.x>>p.y>>p.w>>p.h>>p.name;
   rect(p.n,p.l,p.x,p.y,p.w/2,p.h/2,p.x,p.y,0,false,true);
   if(p.n>0&&p.name!="U6.4"&&p.name!="U6.3"&&!(p.name=="U9.15"&&p.w<.3))pins[p.n].push_back(p);
  }else if(c=='s'){
   Line t;cin>>t.n>>t.l>>t.x>>t.y>>t.u>>t.v>>t.w;addline(t,false);
  }else if(c=='n'){
   int n;double w;cin>>n>>w;
   if(orderid++==0&&L==4)escape();route(n,w);
  }
 }
 for(auto t:traces)cout<<nets[t.n]<<" "<<t.l<<" "<<t.x<<" "<<t.y<<" "<<t.u<<" "<<t.v<<" "<<t.w<<"\n";
 cerr<<"segments "<<traces.size()<<" errors "<<errors<<" time "<<clock()/1e6<<endl;
}
