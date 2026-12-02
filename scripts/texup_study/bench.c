#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <dirent.h>
#include <psprecomp/render.h>
#include "filters.h"
static double now(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec*1e3+t.tv_nsec/1e6;}
int main(int argc,char**argv){
  if(argc<5){fprintf(stderr,"bench <algo> <factor> <indir> <outdir>\n");return 2;}
  int algo=psp_tex_upscale_parse(argv[1]);int f=atoi(argv[2]);
  DIR*d=opendir(argv[3]);struct dirent*de;double tot=0;int n=0;
  while((de=readdir(d))){ if(strlen(de->d_name)!=20||strcmp(de->d_name+16,".png"))continue;
    char p[600];snprintf(p,sizeof p,"%s/%s",argv[3],de->d_name);
    uint32_t*px;int w,h;if(psp_tex_png_read(p,&px,&w,&h))continue;
    uint32_t*o=malloc((size_t)w*f*h*f*4);double t=now();
    int rc=psp_tex_upscale(algo,px,w,h,f,o);double ms=now()-t;
    snprintf(p,sizeof p,"%s/%s",argv[4],de->d_name);psp_tex_png_write(p,o,w*f,h*f);
    printf("T %s %d %d %.3f %d\n",de->d_name,w,h,ms,rc);tot+=ms;n++;free(o);free(px);}
  printf("TOTAL %d textures %.1f ms\n",n,tot);return 0;}
