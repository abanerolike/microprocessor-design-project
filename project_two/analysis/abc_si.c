/* Independent re-implementation from the paper's equations only.
   Three phase wires (a, b, c) in volts, amperes, henry, farad; stationary frame; continuous controller; RK4.
   Gains are the SI values of Westman and Hadidi Table A1, so no per-unit conversion of the gains is used. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#define NS 26
static const double PI=3.14159265358979323846;
static double L1=30e-6,R1=0.1e-3,Cf=1.9e-3,L2=132e-6,R2=3.7e-3;
static double KPI=0.05,KII=2.5,KPV=10,KIV=1000,W1=2500,W2=100,DP=0.01,DQ=0.05;
static double SB=1e6,VLL=480,F0=60,H=3.3,D=2,RD=0.05,K=0.3,TG=3,SSYS=80;
static double P0=0.9,r=0.1,trip=3.3,cap=1.0,SCR=5; static int meth,nomw; static double kg,whold; static int held;
static double VP,IP,WB,LG,RG,imax,Pg0,down=1e9; static int coupled,flt=-1; static double shed,ptrip;
typedef struct{double pg,mag,w,wth;}out;
/* meth: 0 SAT, 1 FB (kg = ks), 2 hold the droop speed while limited, 3 unsaturated-minus-saturated power fed back (kg),
   4 threshold virtual impedance (kg), 5 FB with the sign of the measured power (kg). 2, 3 and 4 are simple versions made for this comparison.
   flt = 1 passes the correction signal of 1, 3 and 5 through one more 100 rad/s low-pass filter, flt = 0 uses it directly. */
static void park(const double*x,double th,double*d,double*q){double s=2*PI/3;
  *d=2./3*(x[0]*cos(th)+x[1]*cos(th-s)+x[2]*cos(th+s)); *q=-2./3*(x[0]*sin(th)+x[1]*sin(th-s)+x[2]*sin(th+s));}
static void f(const double*y,double*dy,out*o){
  const double*i1=y,*vc=y+3,*i2=y+6; const double*i1f=y+9,*vcf=y+11,*i2f=y+13,*uv=y+15,*ui=y+17;
  double Pf=y[19],Qf=y[20],th=y[21],tg=y[22],x=y[23],pm=y[24],s=2*PI/3;
  double w=1+DP*(P0-Pf/SB), Vr=VP*(1-DQ*Qf/SB);
  double wd=nomw?1:w, vid=0,viq=0;
  if(meth==4){double i=hypot(i1f[0],i1f[1])/IP,z=kg*fmax(i-1,0)*VP/IP; vid=z*(i1f[0]-5*i1f[1]); viq=z*(i1f[1]+5*i1f[0]);}
  double ed=Vr-vid-vcf[0],eq=-viq-vcf[1];
  double id=KPV*ed+uv[0]-wd*WB*Cf*vcf[1]+i2f[0], iq=KPV*eq+uv[1]+wd*WB*Cf*vcf[0]+i2f[1];
  double m=hypot(id,iq),lim=imax*IP,k=m>lim?lim/m:1,ld=k*id,lq=k*iq;
  double sig=0; if(meth==1)sig=fmax(m-lim,0)/IP; if(meth==5)sig=(Pf>0?1:-1)*fmax(m-lim,0)/IP;
  if(meth==3)sig=1.5*(vcf[0]*(id-ld)+vcf[1]*(iq-lq))/SB;
  double wth=w-kg*(flt?y[25]:sig); if(meth==2&&held)wth=whold;
  double vd=vcf[0]+KPI*(ld-i1f[0])+ui[0]-wd*WB*L1*i1f[1], vq=vcf[1]+KPI*(lq-i1f[1])+ui[1]+wd*WB*L1*i1f[0];
  double pg=0;
  for(int n=0;n<3;n++){double sh=-s*n; double v1=vd*cos(th+sh)-vq*sin(th+sh), vg=VP*cos(tg+sh);
    dy[n]=(v1-vc[n]-R1*i1[n])/L1; dy[3+n]=(i1[n]-i2[n])/Cf; dy[6+n]=(vc[n]-vg-(R2+RG)*i2[n])/(L2+LG); pg+=vg*i2[n];}
  double a,b; park(i1,th,&a,&b); dy[9]=W1*(a-i1f[0]); dy[10]=W1*(b-i1f[1]);
  park(vc,th,&a,&b); dy[11]=W1*(a-vcf[0]); dy[12]=W1*(b-vcf[1]);
  park(i2,th,&a,&b); dy[13]=W1*(a-i2f[0]); dy[14]=W1*(b-i2f[1]);
  dy[15]=KIV*ed+KIV/KPV*(ld-id); dy[16]=KIV*eq+KIV/KPV*(lq-iq);
  dy[17]=KII*(ld-i1f[0]); dy[18]=KII*(lq-i1f[1]);
  double P=1.5*(vcf[0]*i2f[0]+vcf[1]*i2f[1]),Q=1.5*(vcf[1]*i2f[0]-vcf[0]*i2f[1]);
  dy[19]=W2*(P-Pf); dy[20]=W2*(Q-Qf); dy[25]=W2*(sig-y[25]); dy[21]=WB*wth; dy[22]=WB*(1+x);
  dy[23]=coupled?(pm-ptrip/SSYS-D*x+r*(pg-Pg0)/SB+shed)/(2*H):0;
  double dpm=coupled?(-K/RD*x-pm)/TG:0; if((pm>=cap/SSYS&&dpm>0)||(pm<=-down/SSYS&&dpm<0))dpm=0; dy[24]=dpm;
  if(o){o->pg=pg;o->mag=m/IP;o->w=w;o->wth=wth;}
}
static void rk(double*y,double h){double a[NS],b[NS],c[NS],d[NS],t[NS];f(y,a,0);
  for(int i=0;i<NS;i++)t[i]=y[i]+h/2*a[i]; f(t,b,0); for(int i=0;i<NS;i++)t[i]=y[i]+h/2*b[i]; f(t,c,0);
  for(int i=0;i<NS;i++)t[i]=y[i]+h*c[i]; f(t,d,0); for(int i=0;i<NS;i++)y[i]+=h/6*(a[i]+2*b[i]+2*c[i]+d[i]);}
int main(int c,char**v){ /* meth gain P0 r mode(0 held,1 spec,2 spec with 2.0 pu allowed for the first 140 ms at the limit) h_us nominal_w trip_GW filter(0,1) governor_down_limit_GW */
  meth=atoi(v[1]);kg=atof(v[2]);P0=atof(v[3]);r=atof(v[4]);int mode=atoi(v[5]);double h=atof(v[6])*1e-6;nomw=c>7?atoi(v[7]):0;if(c>8)trip=atof(v[8]); flt=c>9?atoi(v[9]):meth==3; if(c>10)down=atof(v[10]);
  VP=VLL*sqrt(2./3);IP=SB/(1.5*VP);WB=2*PI*F0;double ZB=VLL*VLL/SB;LG=ZB/SCR/WB;RG=0.1*ZB/SCR;
  double y[NS]={0},dy[NS],a,b;for(int n=0;n<3;n++)y[3+n]=VP*cos(-2*PI/3*n);y[11]=VP;
  imax=1.2;int keep=meth;meth=0;long n=lround(4/h),m=0;double s=0;out o;
  for(long k=0;k<n;k++){if(k>=n-lround(.1/h)){f(y,dy,&o);s+=o.pg;m++;}rk(y,h);} Pg0=s/m;meth=keep;coupled=1;y[25]=0;
  double fr[7]={59,58.8,58.6,58.4,58.2,58,59},dl[7]={.1,.1,.1,.1,.1,.1,12},am[7]={.06,.06,.06,.06,.06,.05,.04},tm[7]={0},done[7]={0};
  double fmin=60,fmax_=60,pk=0,d0=y[21]-y[22],dmin=d0,dmax=d0,tl=NAN,trev=NAN,pmin=1e9,E=0,Eab=0,Trev=0,wdev=0,tover=0,pmn=0,tburst=NAN;double sg=Pg0<0?-1:1;n=lround(20/h);
  for(long k=0;k<n;k++){double t=k*h;ptrip=t>=1?trip:0;if(mode>=1&&t>=11)imax=1.0; if(mode==2){double b=t>=11?1.0:1.2; f(y,dy,&o); if(isnan(tburst)&&o.mag>b)tburst=t; imax=!isnan(tburst)&&t<tburst+0.14?2.0:b;}
    f(y,dy,&o); int lim=o.mag>imax; if(lim&&!held)whold=o.w; held=lim; if(meth==2)f(y,dy,&o);
    double x=60*(1+y[23]);
    if(t>=1){park(y,y[21],&a,&b);double i=hypot(a,b)/IP,d=y[21]-y[22],pg=r*o.pg/SB*SSYS;
      pk=fmax(pk,i);fmin=fmin<x?fmin:x;fmax_=fmax(fmax_,x);dmin=d<dmin?d:dmin;dmax=fmax(dmax,d);wdev=fmax(wdev,fabs(o.w-1));
      if(lim&&isnan(tl))tl=t-1; if(y[24]*SSYS<pmn)pmn=y[24]*SSYS; if(pg*sg<0){if(isnan(trev))trev=t-1;Trev+=h;Eab+=h*fabs(pg);} pmin=pg<pmin?pg:pmin;
      E+=h*(pg-r*Pg0/SB*SSYS); if(i>imax*1.005)tover+=h;}
    for(int j=0;j<7;j++)if(!done[j]){if(x<fr[j])tm[j]+=h;else tm[j]=0;if(tm[j]>=dl[j]-1e-12){done[j]=1;shed+=am[j];}}
    rk(y,h);}
  /* method,gain,P0,r,mode,fmin,UFLS,whole turns,phase swing deg,peak pu,over-limit s,first limit s,first reversal s,min grid GW,absorbed GWs,absorbing s,dE GWs,max droop speed deviation,fmax,filter,lowest governor GW; reversal = grid power against its pre-event sign */
  printf("%d,%g,%g,%g,%d,%.7f,%.2f,%d,%.3f,%.5f,%.5f,%.6f,%.6f,%.5f,%.4f,%.5f,%.4f,%.6f,%.6f,%d,%.4f\n",meth,kg,P0,r,mode,fmin,shed*80,(int)floor((dmax-dmin)/2/PI),(dmax-dmin)*180/PI,pk,tover,tl,trev,pmin,Eab,Trev,E,wdev,fmax_,flt,pmn);}
