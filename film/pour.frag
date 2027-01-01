#version 330
uniform int mat;
uniform vec3 eye,offset;
uniform vec2 res;
uniform sampler2D panel,paper,mirrorTex,grain;
uniform float t,light,bright,cut,raw,ar,lift,fill;
uniform bool mir;
in vec3 p,n,q;
out vec4 outCol;
float sat(float f){return clamp(f,0.,1.);}
float bell(float x){return exp(-x*x);}
float strip(float x,float width,float blur){return 1.-smoothstep(width,width+blur,abs(x));}
float hash(vec2 p){vec3 h=fract(vec3(p.xyx)*.1031);h+=dot(h,h.yzx+33.33);return fract((h.x+h.y)*h.z);}
vec3 cool=vec3(.84,.93,1.),warm=vec3(1.,.91,.79);
void main(){
 vec3 V=normalize(eye-p);vec3 N=normalize(n); if(dot(N,V)<0.)N*=-1.;
 vec3 R=reflect(-V,N);float f=pow(1.-sat(dot(N,V)),4.);
 vec3 h=R+.0030*(p-vec3(0.,52.,66.));
 float a=h.x+h.z*.23+.045*h.y-.15*light;
 float b=h.y+.21*h.x-.13*light;
 float c=h.z-.26*h.y;
 float key=smoothstep(.26,.94,dot(N,vec3(-.81,.54,.21)));
 float side=smoothstep(.16,.91,dot(N,vec3(.87,.44,-.26)));
 float band=strip(a+.61,.12,.25)*.64+strip(a-.38,.036,.13)*.8+strip(c+.19,.09,.18)*.34;
 float spec=strip(a+.55,.04,.033)+.9*strip(a-.44,.023,.015)+.6*strip(c-.24,.032,.02);
 vec2 st=(q.xz+q.y*vec2(.72,-.68))*vec2(.018,.017);
 float noise=texture(grain,st).x-.5;
 float gr=hash(gl_FragCoord.xy)-.5;
 vec3 col=vec3(.08);float alpha=1.;
 if(mat<=10){
  float under=smoothstep(0.,14.,p.y);
  float edge=abs(N.y);
  float rim=smoothstep(.52,1.,edge);
  float sheen=.17+.215*(.5+.5*N.y)+.14*abs(N.x)+key*.4+.16*side;
  float right=bell((h.x-.86)*5.)*.74;
  float fall=bell((p.y-122.)*.0105);
  float flash=bell((p.x*.012-p.y*.007+p.z*.006-.43-light)*2.7);
  float rimLight=strip(b-.69,.02,.105)+.75*strip(b+.47,.015,.07);
  vec3 ref=cool*(band+right+.3*rimLight+1.*key)+warm*.53*side;
  col=vec3(.045,.047,.051)*(.76+under*.55)+vec3(.065,.071,.078)*sheen+
      (.092+.073*fall+.165*flash)*ref + (f*.46+.032)*spec*cool + (.064+.34*flash)*f+
      vec3(.06)*rimLight*(.4+flash)+noise*.04;
  col*=.56+.51*smoothstep(-.18,.72,h.x*.35-h.z*.24+h.y*.16+.35+.24*light);
  float val=smoothstep(.0,1.,raw);
  if(mat==6||mat==7||mat==8||mat==9||mat==10)val=1.;
  if(mat==7 && cut>-59.){
    vec2 dist=p.xz-vec2(clamp(p.x,-46.,cut),91.);
    if(length(dist)<6.09) discard;
  }
  if(val>.001){
   float brush=.018*sin(q.y*125.)+.017*noise;
   vec3 silver=(.21+sheen*.31+flash*.16+spec*.066+noise*.055+brush)*vec3(.94,.97,1.)+.255*ref;
   if(mat==9||mat==8)silver=(.24+spec*.42+band*.24+brush+.45*key+.09*flash)*cool*(mat==8?.76:1.1);
   if(mat==10)silver=vec3(.56+.38*sin(q.x*8.+t*16.));
   if(mat==7 && cut>-59.) {
    float e=length(p.xz-vec2(cut,91.));
    silver*=.93-.29*bell(e/10.)-.31*smoothstep(94.,123.,p.z);
   }
   col=mix(col,silver,val);
  }
  if(mat==3)col=col*.44+vec3(.012);
  if(mat==4)col=col*.154;
  if(mat==2){
   col*=.95;
   col*=.56+.44*smoothstep(.0,2.6,abs(length(q.xz-vec2(0.,51.05))-3.6));
  }
  if(mat==1){
    float sm=min(abs(length(q.xz-vec2(0.,47.25))-3.5),abs(length(q.xz-vec2(0.,54.85))-3.5));
    col*=.29+.71*smoothstep(.0,.31,sm);
  }
  if(mat==0) col*=1.-.43*bell((q.y-20.65)*3.);
 }else if(mat==11){
  vec2 uv=(q.xz-vec2(0.,124.))/vec2(100.,20.)+.5;
  float glint=strip(a+.53,.05,.021)+.6*strip(a-.59,.03,.1)+.36*strip(c+.38,.067,.012)+.35*strip(b-.69,.16,.06);
  float edge=1.-smoothstep(.977,1.,abs(N.y));
  float fl=.15+1.05*f;
  col=vec3(.016,.021,.025)+cool*fl*(.096*band+.42*glint+.035);
  col+=edge*(vec3(.047,.054,.06)+cool*(.27*band+.45*glint+.1*spec+.148*strip(b,.58,.21)+.22*f));
  if(N.y>.99){
   float stripe=(q.x*.69+q.z*.67-45.)*.009-ar;
   float roll=.24*bell(stripe*3.)+.14*strip(stripe,.119,.11)+.046*strip(stripe-.12,.012,.025);
   col+=roll*mix(vec3(.78,.85,.95),vec3(.99,.95,.89),smoothstep(-.16,.23,stripe));
   vec4 ref=texture(mirrorTex,gl_FragCoord.xy/res);
   col=col*(1.-ref.a*.47)+ref.rgb*(.084+.24*f);
   if(uv.x>0. &&uv.y>0.&&uv.x<1.&&uv.y<1.){
     vec3 pixels=texture(panel,uv).rgb;
     col+=bright*pixels*vec3(.99,1.,1.);
   }
  }
 }else if(mat==12){
  vec2 uv=vec2(q.x/80.+.5,1.-q.y/125.);
  vec3 ink=texture(paper,clamp(uv,.0,1.)).rgb;
  if(q.z<47.5)ink=vec3(.87,.86,.81);
  float zip=1.-.19*strip(q.y-116.,.2,.65)-.15*strip(q.y-113.7,.23,.67);
  col=ink*(.39+.55*max(.0,dot(N,vec3(-.45,.62,.72)))+.44*side+.17*key+noise*.06)*zip;
  col+=.12*f*cool;
  col*=.58+.42*smoothstep(0.,14.,q.y);
 }else if(mat==13 || mat==17){
  vec3 tint=mat==13?vec3(1.,.975,.929):vec3(.86,.802,.69);
  float da=.27+.55*max(0.,dot(N,vec3(-.54,.61,.57)))+.27*side+.25*key+.15*max(0.,N.y);
  col=tint*(da+.04*noise)+.07*cool*band;
  if(mat==13)col+=.13*spec+.16*f;
  col*=.67+.33*smoothstep(15.,93.,q.y);
  if(mat==13){
    float up=smoothstep(2.,18.,q.y);
    float grad=smoothstep(-1.,1.,dot(N,normalize(vec3(-.65,.56,.58))));
    vec3 glaze=tint*(.49+.46*grad+.055*N.y+.1*key+.096*side+.032*noise);
    glaze+=.063*band+.018*spec+.083*f;
    col=(.938*glaze+.062*col)*(.63+.37*up);
    if(q.y<=7.02 && dot(N,vec3(0.,1.,0.))<-.1)col*=.53;
    if(q.y>8. && q.y<16.) col*=.81+.15*smoothstep(21.,51.,length(q.xz-vec2(0.,47.55)));

    col+=.033*vec3(1.,.98,.96)*strip(a+.62,.059,.19);
  }
  if(mat==17)col*=.55+.45*smoothstep(67.,102.,q.y);
 }else if(mat==14){
   float r=length(q.xz-vec2(0.,47.55));
   float ripple=.5+.5*sin(r*1.38-17.*t);
   col=mix(vec3(.13,.068,.042),vec3(.42,.25,.14),sat(noise+.48+.15*sin(r*.32+t)))+.16*ripple*exp(-r*.11);
 }else if(mat==15){
   float edge=strip(q.y-75.1,.016,.65);
   col=vec3(.068,.022,.009)+vec3(.52,.205,.042)*pow(sat(.55*N.x+.34+f*.4),3.)+vec3(.18,.078,.02)*edge;
   if(N.y>.87){
      float r=length(q.xz-vec2(0.,47.55));
      float wave=sin(1.5*r-17.*t)*exp(-r*.097);
      col=vec3(.204,.083,.028)+.036*band+.12*strip(a+wave*.46-.31,.025,.074)+.083*wave+noise*.028;
    }
 }else if(mat==16||mat==18){
   float line=strip(a+.6,.045,.082)*.81+strip(a-.57,.012,.055)*.73+.49*strip(a-.82,.103,.25)+.38*strip(c+.16,.043,.036)+.29*strip(b-.67,.042,.068);
   float lip=bell((q.y-98.5)*.9)+bell((q.y-1.8)*.43);
   float handle=smoothstep(43.,55.,q.x)*smoothstep(17.,30.,q.y);
   float ground=bell((q.y-17.)*.10);
   float speck=sat(line+.68*f+.31*lip+.22*handle);
   col=vec3(.029,.035,.04)+cool*(.84*line+.28*lip+.28*f)+.18*warm*band;
   col+=cool*(.27*handle+.043*ground);
   alpha=sat(.067+(.68+.32*smoothstep(5.,28.,q.y))*speck-.1*smoothstep(8.,70.,q.y));
   if(mat==16){col=mix(vec3(.245,.115,.043),vec3(.62,.36,.22),line+.25);alpha=.88;}
 }
 if(mat==19 || mat==20){
  vec2 cent=vec2(0.,47.55)+vec2(9.7*cos(t*2.95),8.*sin(t*2.95));
  if(mat==20){
    vec2 x=q.xz-cent;
    float r=length(x);
    float m=length(q.xz-vec2(0.,47.55));
    vec2 u=q.xz-vec2(.5*sin(x.y+t),1.5*cos(t+q.x*.33))*.19;
    float rip=sin(1.44*r-20.*t+.08*sin(x.x*.81))+.28*sin(2.45*r-t*15.);
    float h=texture(grain,(u*.05+t*.026)/8.).r;
    float hs=texture(grain,(u.yx*.085-t*.021)/14.).r;
    float co=smoothstep(28.,36.,m+.65*h);
    float fo=smoothstep(.39,.7,(.54*h+.4*hs+.06*noise)+.41*co-.36*exp(-r*.084));
    float a=atan(x.y,x.x);
    vec3 C=mix(vec3(.12,.041,.019),vec3(.34,.16,.064),.64+.19*noise+.14*hs);
    C=mix(C,vec3(.77,.486,.26),.65*fo*(1.+.37*noise));
    float l=smoothstep(.76,1.1,rip);
    C+=(vec3(.98,.9,.76)*(.47*l+.18*rip)*(.21+.75*bell((a-1.68)*1.7)+.59*bell((a+.84)*1.59))*exp(-.076*r));
    C*=.62+.38*smoothstep(1.,5.,r);
    vec2 bc=u*1.44;
    vec2 cell=floor(bc);
    float g=hash(cell);
    float dd=length(fract(bc)-.5-.18*vec2(hash(cell+2.)-.5,hash(cell+7.)-.5));
    float B=smoothstep(.59,.88,g)*strip(dd,.31*g,.075);
    C=C*(1.-.5*B)+vec3(.88,.72,.53)*B*smoothstep(.13,.34,dd);
    C+=.49*B*bell(length(fract(bc)-vec2(.38,.64))*12.);
    col=C;
  }else{
    float f=sin(3.7*q.y*20.+t*22.);
    float nx=N.x+f*.021;
    float rib=.91*strip(nx+.57,.051,.19)+.38*strip(nx-.13,.08,.13)+.26*strip(nx+.17,.01,.065)+.94*strip(nx-.72,.05,.11);
    col=vec3(.21,.19,.175)+cool*(rib+.16*f*nx+.37*pow(abs(nx),4.));
    alpha=.82;
  }
 }
 if(mir && p.y<21.74)discard;
 outCol=vec4(col+gr*.006,alpha);
}
