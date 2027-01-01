#version 330
in vec2 uv;
out vec4 o;
uniform mat4 inv;
uniform vec3 eye;
uniform float floorAlpha,light,back;
float hash(vec2 p){vec3 h=fract(vec3(p.xyx)*.1031);h+=dot(h,h.yzx+33.33);return fract((h.x+h.y)*h.z);}
void main(){
 vec4 ray=inv*vec4(uv*2.-1.,0.,1.); vec3 D=normalize(ray.xyz/ray.w-eye);
 vec2 d=uv-vec2(.55+light*.21,.48);
 float g=back*(.019+.23*exp(-3.8*dot(d,d))+.055*exp(-8.*dot(d+vec2(.43,.02),d+vec2(.43,.02))));
 vec3 col=vec3(.93,.982,1.03)*g;
 if(D.y<0. &&floorAlpha>0.){
  vec3 P=eye-eye.y/D.y*D;
  vec2 e=P.xz-vec2(0.,62.);
  vec2 q=abs(e)-vec2(47.,64.);
  float dst=length(max(q,.0))+min(max(q.x,q.y),0.)-6.;
  vec2 dd=e-vec2(-138.+120.*light,-119.);
  float shadow=(.97-.68*exp(-max(0.,dst)*.071)-.26*exp(-max(0.,dst)*.017));
  vec3 floorCol=vec3(.92,.96,1.)*(.053+.26*exp(-dot(dd,dd)*.000012)+.045*exp(-dot(e,e)*.00003))*shadow;
  col=mix(col,floorCol,floorAlpha*exp(-dot(e,e)*.0000017));
 }
 o=vec4(col+(hash(gl_FragCoord.xy)-.5)*.008,1.);
}
