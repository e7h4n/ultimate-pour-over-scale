#version 330
in vec2 uv; out vec4 o;
uniform sampler2D scene,Z;
uniform vec2 res;
uniform float DOF,focus;
void main(){
 vec3 col=texture(scene,uv).rgb;
 float z=1./max(1.0001-texture(Z,uv).x,.00001);
 float blur=min(abs(1.-focus/z)*DOF,6.)*res.x/1080.;
 if(blur>.38){
   vec2 d=vec2(.9,0.);float W=1.;
   for(int i=1;i<=15;++i){
     d=mat2(-.73737,.67549,-.67549,-.73737)*d;
     vec2 delta=blur*sqrt(float(i)/15.)*d/res;
     col+=texture(scene,uv+delta).rgb;W+=1.;
   }
   col/=W;
 }
 vec2 p=uv-.5;
 col*=1.04-.54*dot(p,p);
 o=vec4(col,1.);
}
