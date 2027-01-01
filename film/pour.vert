#version 330
in vec3 pos,normal;
uniform mat4 VP;
uniform sampler2D wall;
uniform vec3 offset,scale;
uniform int mat;
uniform float t,turn,fill;
out vec3 p,n,q;
void main(){
 vec3 v=pos; n=normal; q=pos;
 if(mat==10){
  float id=floor((pos.x+2.)/4.);
  float a=id*9.817;float b=fract(id*.618+2.45*t);float w=.62+.45*sin(id*43.4);
  v=vec3(cos(a)*(5.7+b*25.),(b*46.-b*b*45.)*w,sin(a)*(5.7+b*31.))+pos-vec3(id*4.,0.,0.);
  v.y-=1.3;
 }
 if(mat==8 || mat==9){
  mat2 r=mat2(cos(turn),sin(turn),-sin(turn),cos(turn));
  v.xz=r*v.xz;n.xz=r*n.xz;
 }
 if(mat==15){
  float yy=mix(3.35,fill,pos.y);

  float rr=textureLod(wall,vec2((yy+.5)*.01,.5),0.).x-.30;
  v.xz=vec2(0.,47.55)+pos.xz*rr;
  v.y=yy;q=v;q.y=normal.y>.5 ? 75.1 : 5.;
 }
 if(mat==16){
   v.x+=sin(t*11.+v.y*7.)*.18; v.z+=sin(t*13.-v.y*11.)*.125;
 }
 p=v*scale+offset;
 if(mat==19){
  vec2 cent=vec2(0.,47.55)+vec2(9.7*cos(t*2.95-v.y*.39),8.*sin(t*2.95-v.y*.39));
  p.xz=cent+v.xz*(1.94+.55*v.y+.058*cos(v.y*35.-17.*t));
 }
 if(mat==20) p.xz=vec2(0.,47.55)+(v.xz-vec2(0.,47.55))*1.009;

 gl_Position=VP*vec4(p,1.);
}
