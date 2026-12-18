/* Echoes is a native Triangle submenu. All map simulation lives in Session. */
#include "menu.h"
#include "roster.h"

typedef struct {
    u16 na,nr,nc,ni,nh,nb,ng,mode;
    u16 areas,rooms,checks,tokens,bosses,goals,seal,required;
    u32 world,options;
} Header;
typedef struct {u16 name,origin;u8 x,y;u16 room,first;u8 nr,nc,glitch,pad,needs[6];} Area;
typedef struct {u32 atlas;u16 name,id,first;u8 nc,area,x,y;u16 camera;} Room;
typedef struct {s16 m[10];int tr[3];s16 zoom,x,y,w,h;u8 left,top,width,height;} Camera;
_Static_assert(sizeof(Camera)==48,"camera ABI");
typedef struct {u16 name,bit;u8 x,y,kind,area,needs[4];} Check;
typedef struct {u16 name,bit,icon,pad;} Token;
typedef struct {u16 name,bit;} Boss;
typedef struct {u16 name,area,bit,npc,source[3],target[3];} Goal;
_Static_assert(sizeof(Header)==40 && sizeof(Area)==20 && sizeof(Room)==16 && sizeof(Check)==12,"tracker ABI");
enum {MAP,ITEMS,CREW,BOSSES,GOALS,HELP,TABS};
enum {CLOSED,OPEN,PARTIAL,TRICK,FIGHT,SHOP,DONE,SEEN,UNDISCOVERED};
typedef struct {
    int tab,row[TABS],depth,zoom,here,loan,filter,detail,delay,px,py;
    u32 current;
    u8 owned[96],seen[64];
    int attached,screen,choice,world,group,proposed[3],slot,available[10],size;
} Session;

#define BASE ((const u8*)0x801d8000)
#define H (*(const Header*)BASE)
#define A ((const Area*)(BASE+H.areas))
#define RM ((const Room*)(BASE+H.rooms))
#define C ((const Check*)(BASE+H.checks))
#define T ((const Token*)(BASE+H.tokens))
#define B ((const Boss*)(BASE+H.bosses))
#define G ((const Goal*)(BASE+H.goals))
#define S (*(Session*)0x801e7000)
#define ROW S.row[S.tab]
#define ALLMAPS (H.mode&1)
#define MINI (H.mode&2)
static int readflag(int bit){return (SAVE[bit>>3]>>(bit&7))&1;}
static int clamp(int n,int limit){return n<0?0:n>limit?limit:n;}
static int cycle(int n,int size){return size?(n%size+size)%size:0;}
static void label(int x,int y,u16 off,int color){draw(x,y,BASE+off,color);}
static void sync_items(void){
    for(int i=0;i<H.ni+H.nh;i++)S.owned[i]=readflag(T[i].bit);
    S.loan=0;
}
static void marker(int x,int y,int state,int selected) {
    static const u32 rgb[]={0x3533e6,0x41d431,0x1ad9ff,0xf043c0,0x238fff,0xf5aa30,0x777777,0xf1eeee,0xe5df45};
    int r=selected?4:3;
    rect(x-r+1,y-r+1,r*2-1,r*2-1,rgb[state]);
    rect(x-r,y-r,2*r+1,2*r+1,0);
    if(selected)rect(x-5,y-5,11,11,0xfaffff);
}
static int enabled(int t) {
    if(t==MAP)return ALLMAPS||(MINI&&!S.world);
    if(t==CREW)return H.mode&4;
    if(t==BOSSES)return (H.mode&8)&&H.nb;
    if(t==ITEMS)return H.ni;
    return 1;
}


static int missing(const u8 *need,int n) {
    for(int i=0;i<n&&need[i]!=255;i++) if(!S.owned[need[i]])return need[i];
    return -1;
}
static int status(int n){
    const Check *c=&C[n];
    if(readflag(c->bit))return DONE;
    if(missing(c->needs,4)>=0)return CLOSED;
    const Area *a=&A[c->area];
    if(missing(a->needs,6)>=0)return (a->glitch&1)?TRICK:CLOSED;
    if(S.seen[n>>3]&(1<<(n&7)))return SEEN;
    if(c->kind==2||c->kind==8)return FIGHT;
    if(c->kind==4)return SHOP;
    return OPEN;
}
static int aggregate(int start,int count,int *won){
    int open=0,closed=0,done=0,other=0;
    for(int i=start;i<start+count;i++){
        int v=status(i);
        switch(v){
            case DONE:done++;break;
            case CLOSED:closed++;break;
            case OPEN:open++;break;
            default:other=v;break;
        }
    }
    if(won)*won=done;
    if(done==count)return DONE;
    if(closed+done==count)return CLOSED;
    if(closed)return PARTIAL;
    return open?OPEN:other;
}

/* In a shuffled race, keep the origin and its access conditions visible.
   Never reveal the remote name, check count or entrance by color alone. */
static int unknown(const Area *a){
    int entry=a->glitch>>1;
    return entry&&!readflag((0xca4+150)*8+entry-1);
}
static int area_status(const Area *a){
    if(!unknown(a))return aggregate(a->first,a->nc,0);
    if(missing(a->needs,6)>=0)return (a->glitch&1)?TRICK:CLOSED;
    return UNDISCOVERED;
}
static const char *description(int status){
    static const char *const names[]={"Locked","Accessible","Some accessible","Glitch","Combat","Purchase","Complete","Seen","Unexplored"};
    return names[status];
}
/* The ledger ends with the cabins of the current layout. Keep this
   list out of the destination count, objective totals and race order. */
enum { CABINS=4 };
static int ship(void){
    return !S.world&&RM[S.here].area==255;
}
static int first_cabin(void){
    int i=H.nr;
    while(i&&RM[i-1].area==255)i--;
    return i;
}
static int active_room(void){
    if(S.depth==CABINS)return first_cabin()+S.detail;
    if(S.depth==3)return S.here;
    return A[S.row[MAP]].room+S.detail;
}
static int same_point(int current){
    for(int j=1;j<H.na;j++){
        int i=cycle(current+j,H.na);
        if(A[current].x==A[i].x && A[current].y==A[i].y)return i;
    }
    return current;
}
/* Skip transit screens and completed rooms. This only moves the map
   cursor. Restrict it to an already-open region, including in races. */
static void next_unfinished(void){
    const Area *a=&A[ROW];
    for(int j=1;j<a->nr;j++){
        int i=cycle(S.detail+j,a->nr);
        const Room *r=&RM[a->room+i];
        for(int k=0;k<r->nc;k++){
            if(!readflag(C[r->first+k].bit)){
                S.detail=i;
                S.filter=S.depth==1?0:k;
                return;
            }
        }
    }
}
static int menu_size(void) {
    switch(S.tab) {
        case MAP:if(S.depth==CABINS)return H.nr-first_cabin();
            if(S.depth==1)return A[S.row[MAP]].nr;
            if(S.depth>=2)return RM[active_room()].nc;
            return H.na;
        case ITEMS:return H.ni;
        case CREW:return H.nh;
        case BOSSES:return H.nb;
        case GOALS:return H.ng;
        default:return 2;
    }
}

static void fit(int x,int y,int width,u16 name,int color) {
    u8 trimmed[32];
    const u8 *src=BASE+name;
    int len=0,size=0;
    while(len<30 && src[len]!=255){
        u8 c=src[len];
        u8 advance=(*(const u8 *volatile*)0x800707c0)[c];
        size+=(advance&31)+(advance>>5);
        if(size>width)break;
        trimmed[len++]=c;
    }
    trimmed[len]=255;
    draw(x,y,trimmed,color);
}
static void line(int x,int y,int width,u16 name,int state,int sel) {
    fit(x+16,y,width-19,name,sel?YELLOW:state<0||state==DONE?GREY:WHITE);
    if(state>=0)marker(x+7,y+7,state,0);
    if(sel)rect(x,y,width,16,0x9a500e);
}

static int localx(int val,int off,int width){return 8+(val-off)*188/width;}
static int localy(int val,int off,int height){return 50+(val-off)*112/height;}
static void locate(void) {
    const Room *r=&RM[S.here];
    S.px=r->x; S.py=r->y;
    if(!r->camera)return;
    const Camera *a=r->camera==0xffff?
        (const Camera*)(SAVED_VRAM+2*MAP_BYTES-sizeof(Camera)):
        (const Camera*)(BASE+r->camera);
    int view[3];
    for(int i=0;i<3;i++){
        int t=0;
        for(int j=0;j<3;j++)t+=a->m[i*3+j]*(s16)VAL(0xca4+198+j*2);
        view[i]=a->tr[i]+(t>>12);
    }
    if(view[2]<=1||!a->w||!a->h)return;
    int x=(view[0]*a->zoom/view[2]-a->x)*(a->width-1)/a->w;
    int y=(view[1]*a->zoom/view[2]-a->y)*(a->height-1)/a->h;
    S.px=a->left+clamp(x,a->width-1);
    S.py=a->top+clamp(y,a->height-1);
}
static void chart(void) {
    const Area *a=A+S.row[MAP];
    const Room *r=&RM[active_room()];
    int selected=r->first+S.filter;
    int has=S.depth && r->nc;
    int here=S.depth&&MINI&&!S.world&&r==RM+S.here;
    u32 lba=S.depth?r->atlas:H.world;
    if(!lba)return;
    if(lba!=S.current){
        if(!S.current)transfer_texture(SAVED_VRAM,1);
        read_texture(lba);
        S.current=lba;
        if(here)locate();
    }
    int x=!S.depth?a->x:has?C[selected].x:here?S.px:r->x;
    int y=!S.depth?a->y:has?C[selected].y:here?S.py:r->y;
    int w=160>>S.zoom,h=112>>S.zoom;
    int u=clamp(x-(w>>1),160-w),v=clamp(y-(h>>1),112-h);
    if(here && S.px>=u && S.py>=v && S.px<u+w && S.py<v+h) {
        int hx=localx(S.px,u,w),hy=localy(S.py,v,h);
        rect(hx-1,hy-1,3,3,0xffffff);
        rect(hx-2,hy-2,5,5,0xff8011);
        rect(hx-3,hy-3,7,7,0);
    }
    if(has||!S.depth)marker(localx(x,u,w),localy(y,v,h),has?status(selected):area_status(a),1);
    int k=S.depth?r->nc:H.na;
    for(int i=0;i<k;i++){
        int xx,yy,state;
        if(!S.depth){
            const Area *t=&A[i];
            xx=t->x; yy=t->y;
            state=area_status(t);
            if(state==DONE&&!t->nc)continue;
        } else {
            const Check *c=&C[r->first+i];
            xx=c->x; yy=c->y;
            state=status(r->first+i);
        }
        if(xx==x&&yy==y)continue;
        if(xx>=u&&xx<u+w&&yy>=v&&yy<v+h)marker(localx(xx,u,w),localy(yy,v,h),state,0);
    }
    map_texture(8,50,188,112,u,v,w,h);
}

static void map_screen(void) {
    const Area *a=A+S.row[MAP];
    const Room *r=&RM[active_room()];
    int cabins=S.depth==CABINS;
    int n=menu_size(),row=S.depth==0?ROW:(S.depth==1||cabins)?S.detail:S.filter;
    int first=row/8*8,done=0;
    int start=S.depth?r->first:a->first,count=S.depth?r->nc:a->nc;
    int hidden=!S.depth&&unknown(a);
    int state=hidden?area_status(a):aggregate(start,count,&done),lock=missing(a->needs,6);
    if(S.depth>=2&&count){
        state=status(start+S.filter);
        int need=missing(C[start+S.filter].needs,4);
        if(need>=0)lock=need;
    }
    chart();
    fit(10,30,137,S.depth?r->name:hidden?a->origin:a->name,CYAN);
    if(hidden)text(148,30,"???",WHITE);
    else if(!cabins)digits(148,30,done,count,WHITE);
    if(cabins)text(10,165,"Highwind",CYAN);
    else if(!hidden&&!count)text(10,165,"No checks",GREY);
    else if(lock>=0&&state==CLOSED) {
        text(10,165,"Need",RED);
        fit(55,165,113,T[lock].name,WHITE);
    } else if(!hidden&&!S.depth&&a->name!=a->origin){
        text(10,165,"Via",YELLOW);
        fit(39,165,126,a->origin,WHITE);
    } else text(10,165,description(state),state==CLOSED?RED:state==DONE?GREY:WHITE);
    digits(169,165,1<<S.zoom,-1,CYAN);
    text(182,165,"x",CYAN);
    text(212,30,cabins?"Cabins":S.depth==0?"Destinations":S.depth==1?"Areas":"Checks",CYAN);
    if(n)digits(308,30,row+1,n,WHITE);
    for(int i=first;i<first+8&&i<n;i++) {
        int state;u16 name;
        if(!S.depth){
            state=area_status(A+i);name=unknown(A+i)?A[i].origin:A[i].name;
        }else if(S.depth==1||cabins){
            const Room *t=&RM[(cabins?first_cabin():a->room)+i];
            state=t->nc?aggregate(t->first,t->nc,0):-1; name=t->name;
        }else{
            state=status(r->first+i);name=C[r->first+i].name;
        }
        line(209,49+(i-first)*16,149,name,state,row==i);
    }
    if(!n)text(214,60,"No checks here",GREY);
    window(0,26,204,160);
    window(203,26,161,160);
    text(10,190,cabins?"Arrows  Browse     Square  Here     L2 / R2  Zoom":
         !S.depth&&same_point(ROW)!=ROW?"Select  Next here     O  Open     L2 / R2  Zoom":
         S.depth==1?"Select  Next pending    O  Open    L2 / R2  Zoom":
         !S.depth?((MINI||ship())&&!S.world?"O  Open     Square  Here     L2 / R2  Zoom":"O  Open     L2 / R2  Zoom"):
         S.depth==3?"O  Mark seen     L2 / R2  Zoom":"Select  Next pending    O  Seen    L2 / R2  Zoom",WHITE);
}


static void lists(void) {
    int size=menu_size(),start=ROW/8*8;
    int offset=S.tab==CREW?H.ni:0;
    int goals=S.tab==GOALS,boss=S.tab==BOSSES;
    text(11,31,boss?"Guardians":goals?"Objectives":offset?"Recruited":"Inventory",CYAN);
    digits(147,31,ROW+1,size,WHITE);
    for(int k=start;k<start+8&&k<size;k++){
        int n=k+offset;
        int ok=goals?readflag(G[k].bit):boss?readflag(B[k].bit):S.owned[n];
        int state=ok?OPEN:CLOSED;
        if(!boss&&!goals&&readflag(T[n].bit)!=ok)state=TRICK;
        line(8,49+(k-start)*16,191,goals?G[k].name:boss?B[k].name:T[n].name,state,k==ROW);
    }
    if(goals){
        const Goal *g=&G[ROW];
        int yes=readflag(g->bit);
        text(215,34,yes?"Approved":"Report to",yes?GREEN:CYAN);
        label(215,52,g->npc,WHITE);
        label(215,70,g->area,YELLOW);
        int ready=1;
        for(int j=0;j<3&&g->source[j];j++){
            int value=VAL(g->source[j]),need=g->target[j];
            text(215,97+16*j,g->source[1]?(g->source[j]==0xca4+100?"Crew":g->source[j]==0xca4+102?"Checks":"Bosses"):"Progress",GREY);
            digits(284,97+16*j,value,need,value>=need?GREEN:WHITE);
            if(value<need)ready=0;
        }
        if(ready&&!yes)text(215,153,"Ready to report",GREEN);
        text(10,190,"Approved",WHITE);
        digits(90,190,SAVE[0xca4+178],H.required,GREEN);
        text(153,190,"Last report earns reward",YELLOW);
    } else if(boss){
        int total=0;
        for(int i=0;i<H.nb;i++)total+=readflag(B[i].bit);
        text(215,40,"Defeated",CYAN);
        digits(215,64,total,H.nb,YELLOW);
        text(215,100,"This guardian",WHITE);
        int yes=readflag(B[ROW].bit);
        text(215,122,yes?"Defeated":"At large",yes?GREEN:RED);
        text(10,190,"Only guardian battles appear here.",WHITE);
    } else {
        int n=offset+ROW,yes=readflag(T[n].bit);
        text(215,36,"In game",CYAN);
        text(215,55,yes?"Found":"Missing",yes?GREEN:GREY);
        text(215,85,"On the map",CYAN);
        text(215,104,S.owned[n]?"Found":"Missing",S.owned[n]?GREEN:GREY);
        text(215,142,S.loan?"Simulation":"Live",S.loan?PURPLE:GREEN);
        if(S.loan)digits(317,142,S.loan,-1,WHITE);
        text(10,190,enabled(MAP)?"O  Toggle     Triangle  Reset     Square  Map":"O  Toggle     Triangle  Reset",WHITE);
    }
    window(0,26,207,160);window(206,26,158,160);
}

static void help(void){
    text(14,35,"Map key",CYAN);
    for(int i=0;i<8;i++){
        int x=i<4?12:192,y=58+(i%4)*18;
        marker(x+4,y+7,i,0);
        text(x+16,y,description(i),WHITE);
    }
    if(H.na&&(A[0].glitch>>1)){
        marker(16,143,UNDISCOVERED,0);
        text(28,136,"Visit a route to reveal its destination.",WHITE);
    }else text(12,136,"Purple items are simulated. Exit to reset.",WHITE);
    text(12,155,"Only a report to the contact counts.",WHITE);
    text(14,190,H.mode&32?"Glitch":"Glitchless",CYAN);
    label(178,190,H.seal,WHITE);
    digits(277,190,VAL(0xca4+102),H.nc,YELLOW);
    window(0,26,364,160);
}

static void render(void) {
    static const char *const names[]={"Map","Items","Crew","Bosses","Goals","Help"};
    int x=9;
    for(int i=0;i<TABS;i++){
        if(!enabled(i))continue;
        text(x,6,names[i],S.tab==i?YELLOW:GREY);
        if(S.tab==i)rect(x-3,21,i==BOSSES?46:36,2,0x00ceff);
        x+=i==BOSSES?54:43;
    }
    if(S.loan&&!S.attached)text(318,6,"Sim",PURPLE);
    window(0,1,S.attached?278:364,26);
    if(S.tab==MAP)map_screen();
    else if(S.tab==HELP)help();
    else lists();
    text(10,206,S.loan?"L1 / R1  Tabs      X  Back      Simulation":"L1 / R1  Tabs       X  Back       Start  Exit",S.loan?PURPLE:CYAN);
    window(0,185,364,39);
}


static void here(void) {
    int a=RM[S.here].area;
    S.tab=MAP;
    if(a==255&&ALLMAPS){
        S.depth=CABINS;
        S.detail=S.here-first_cabin();
    }else if(!ALLMAPS){S.depth=3;}
    else{
        ROW=a;
        S.detail=S.here-A[a].room;
        S.depth=2;
    }
    S.filter=0;
}

static int input(int key,int arrows){
    if(key&START)return 0;
    if(key&CROSS){
        if(S.tab!=MAP||!S.depth||!ALLMAPS)return 0;
        S.depth=S.depth>=3?0:S.depth-1;
        if(!S.depth)S.detail=0;
        S.filter=0;
        return 1;
    }
    if(key&(L1|R1)){
        int step=key&L1?-1:1;
        do S.tab=cycle(S.tab+step,TABS);while(!enabled(S.tab));
        return 1;
    }
    if(key&TRIANGLE)sync_items();
    if(key&SQUARE&&enabled(MAP)){
        if(S.tab==MAP&&(MINI||ship())&&!S.world)here();
        else S.tab=MAP;
        return 1;
    }
    int size=menu_size();
    int delta=arrows&UP?-1:arrows&DOWN?1:arrows&RIGHT?8:arrows&LEFT?-8:0;
    if(S.tab==MAP) {
        if(key&R2)S.zoom=clamp(S.zoom+1,2);
        if(key&L2)S.zoom=clamp(S.zoom-1,2);
        if((key&SELECT)&&(S.depth==1||S.depth==2)){
            next_unfinished();
            return 1;
        }
        if(S.depth==CABINS){
            if(delta)S.detail=cycle(S.detail+(delta<0?-1:1),size);
        }else if(S.depth>=2){
            if((arrows&(LEFT|RIGHT))&&S.depth!=3){
                S.detail=cycle(S.detail+(arrows&LEFT?-1:1),A[ROW].nr);
                S.filter=0;
                size=menu_size();
            } else if(delta)S.filter=cycle(S.filter+delta,size);
            if(size&&key&CIRCLE){
                int id=RM[active_room()].first+S.filter;
                S.seen[id>>3]^=1<<(id&7);
            }
        } else {
            if(S.depth)S.detail=cycle(S.detail+delta,size);
            else{
                ROW=(key&SELECT)?same_point(ROW):cycle(ROW+delta,size);
                S.detail=0;
            }
            S.filter=0;
            if((key&CIRCLE)&&(S.depth||!unknown(A+ROW)))S.depth++;
        }
    } else {
        ROW=cycle(ROW+delta,size);
        if((S.tab==ITEMS||S.tab==CREW)&&key&CIRCLE){
            int n=ROW+(S.tab==CREW?H.ni:0);
            S.owned[n]^=1;
            S.loan+=S.owned[n]==readflag(T[n].bit)?-1:1;
        }
    }
    return 1;
}
static void init(void) {
    for(int i=0;i<(int)sizeof(Session);i++)((volatile u8*)&S)[i]=0;
    sync_items();
    for(int i=0;i<H.nr;i++) if(RM[i].id==VAL(0xca4+184))S.here=i;
    if(RM[S.here].area!=255)S.row[MAP]=RM[S.here].area;
    if(!ALLMAPS&&MINI)here();
    while(!enabled(S.tab))S.tab++;
}

static void restore_texture(void){
    if(!S.current)return;
    transfer_texture(SAVED_VRAM,0);
    S.current=0;
}

#include "echoes.h"

__attribute__((section(".entry"))) void entry(int arg) {
    (void)arg;
    init();
    setup();
    for(int n=0;;n^=1) {
        READ_PAD();
        if(S.delay<5)S.delay++;
        else if(!input(PRESSED,REPEAT))break;
        begin(n);
        render();
        present(n);
    }
    finish();
    restore_texture();
}
