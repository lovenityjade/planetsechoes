/* Retail main-menu callbacks, replacing just the party switcher's slot. */
#pragma once
enum { DASHBOARD, TRACKER, FORMATION, CONFIRM_RETURN };
enum { BATTLES=TABS, LINK, PARTY, SUSPEND, AUTOSAVE, RESCUE, ACTIONS };
#define HAS(mask) (H.options&(mask))
#define CAPACITY (H.options&3)
#define SOUND(id) VOID(0x8001fa28,int)(id)
#define HAND(x,y) VOID(0x8001eb2c,int,int)(x,y)
#define TRANSITION (*(volatile int*)0x80062df8)
#define DEST (*(volatile int*)0x80062fc0)
#define BACKBUFFER (*(volatile int*)0x80062f58)
#define RETURN EV[95]

static int ship(void){
    return !S.world&&(VAL(0xca4+184)==72||VAL(0xca4+184)==74);
}

static int available(int choice){
    if(choice<TABS)return enabled(choice);
    if(choice==BATTLES)return HAS(16);
    if(choice==PARTY)return HAS(4)&&(HAS(8)||ship());
    if(choice==SUSPEND)return HAS(64)&&!S.world&&(HAS(128)||ship());
    if(choice==AUTOSAVE)return HAS(4096);
    return choice==LINK||choice==RESCUE;
}

static void choose(int step){
    do S.choice=cycle(S.choice+step,ACTIONS);while(!available(S.choice));
}

void submenu_init(void){
    init();
    S.attached=1;
    /* The requested destination is zero while a field is stationary.
       Detect the resident world overlay by its US header instead. */
    S.world=(*(volatile u32*)0x800a0000)==0x2057454e;
    if(S.world)S.depth=0;
    if(HAS(1024)&&EV[90]<ACTIONS)S.choice=EV[90];
    if(!available(S.choice))choose(1);
}

static void leave(int close){
    /* The retail menu can still call submenu_frame during its fade.
       Never draw the atlas again after returning the borrowed VRAM. */
    if(S.screen==TRACKER&&S.tab==MAP)S.screen=DASHBOARD;
    restore_texture();
    if(HAS(1024))EV[90]=S.choice;
    SOUND(4);
    if(close)DEST=2;
    VOID(0x8002305c,int,int)(5,0);
    VOID(0x8002120c,int)(0);
}

static void title(const char *name){
    text(12,7,name,WHITE);
    label(188,7,H.seal,CYAN);
    window(0,3,278,26);
}

static void dashboard(void){
    static const char *const names[]={"Map tracker","Key items","Characters","Bosses",
        "Objectives","Map key","Encounters","Web tracker","Party","Suspend",
        "Auto Save","Rescue"};
    static const char *const help[]={
        "View the world, then open an area and its checks.",
        "Try a key item to see which routes would open.",
        "See the crew you have found so far.",
        "Track guardians defeated on this journey.",
        "Check progress and where to report each goal.",
        "Learn the symbols and colors on the map.",
        "Toggle ordinary encounters. Bosses stay active.",
        "Send progress to a local emulator log.",
        "Choose your leader and active companions.",
        "Save once in file 15 and end this session.",
        "Save progress at safe stops on card 1, file 15.",
        "Return to the Highwind if you get stuck."
    };
    title("Planet's Echoes");
    int y=32;
    for(int i=0;i<ACTIONS;i++){
        if(!available(i))continue;
        int selected=i==S.choice;
        if(selected)HAND(5,y+2);
        text(30,y,names[i],selected?YELLOW:WHITE);
        if(i==BATTLES||i==LINK||i==AUTOSAVE){
            int on=EV[i==BATTLES?176:234]&(i==AUTOSAVE?2:1);
            int error=i==AUTOSAVE&&(EV[234]&8);
            text(127,y,error?"!":on?"On":"Off",error?YELLOW:on?GREEN:WHITE);
        }
        y+=14;
    }
    window(0,28,165,158);
    if(S.world)text(178,35,"World Map",CYAN);
    else fit(178,35,169,RM[S.here].name,CYAN);
    text(178,58,"Checks",WHITE);
    digits(260,58,VAL(0xca4+102),H.nc,WHITE);
    text(178,77,"Reports",WHITE);
    digits(260,77,EV[178],H.required,EV[178]>=H.required?GREEN:YELLOW);
    int area=RM[S.here].area;
    if(HAS(32)&&!S.world&&area!=255){
        const Area *a=A+area;
        int left=0;
        for(int j=a->first;j<a->first+a->nc;j++)if(C[j].kind==1&&!readflag(C[j].bit))left++;
        text(178,96,"Chests left",WHITE);
        digits(260,96,left,-1,left?WHITE:GREEN);
    }
    text(178,123,"Final report",CYAN);
    text(178,142,HAS(2048)?"Final battle":HAS(256)?"Black Materia":"Finish the game",WHITE);
    text(178,161,H.mode&32?"Glitch":"Glitchless",WHITE);
    window(164,28,200,158);
    text(10,190,S.choice==AUTOSAVE&&(EV[234]&8)?
        "Check card 1. Select to retry at next stop.":help[S.choice],WHITE);
    text(10,206,"O  Select       X  Back       Start  Exit",CYAN);
    window(0,185,364,39);
}

static void prepare(void){
    S.screen=FORMATION;
    S.group=S.slot=S.size=0;
    unsigned mask=living();
    if(SECRET&&!(FALLEN&1024))mask|=1024;
    for(int i=0;i<=10;i++)if(mask&(1u<<i))S.available[S.size++]=i;
    for(int i=0;i<3;i++)S.proposed[i]=255;
}

/* HP and name are in the first 68 bytes for both the live record and
   whichever record is currently displaced by the secret guest. */
static const Record *record(int id){
    if(id==GUEST_ID?(displaced()==0):displaced()==(unsigned)id+1)
        return (const Record*)extra(0);
    return (const Record*)&HEROES[slot_for(id)];
}

static void formations(void){
    title("Party");
    int first=S.group>7?S.group-7:0;
    for(int i=first;i<=S.size&&i<first+8;i++){
        int y=38+(i-first)*18;
        if(i==S.group)HAND(4,y+2);
        if(i==S.size){
            text(30,y,"Confirm",S.slot?YELLOW:GREY);
            continue;
        }
        int id=S.available[i],color=WHITE;
        for(int j=0;j<S.slot;j++)if(S.proposed[j]==id)color=GREEN;
        const Record *r=record(id);
        draw(30,y,r->label,color);
        text(105,y,"Lv",CYAN);
        digits(127,y,r->level,-1,color);
    }
    window(0,28,165,158);
    text(177,35,"Active party",CYAN);
    digits(303,35,S.slot,CAPACITY,YELLOW);
    for(unsigned j=0;j<CAPACITY;j++){
        int y=58+40*j,id=S.proposed[j];
        if(id==255){
            text(180,y,j==(unsigned)S.slot?"Select member":"---",GREY);
            continue;
        }
        const Record *r=record(id);
        draw(180,y,r->label,WHITE);
        text(180,y+15,"HP",CYAN);
        digits(205,y+15,r->hp,r->maxhp,WHITE);
    }
    window(164,28,200,158);
    text(10,190,"Choose in order, then select Confirm.",WHITE);
    text(10,206,"O  Add       X  Undo / Back       Start  Exit",CYAN);
    window(0,185,364,39);
}

static void change_party(int key,int move){
    if(key&CROSS){
        if(S.slot)S.proposed[--S.slot]=255;
        else S.screen=DASHBOARD;
        SOUND(4);
    }else if(move){
        S.group=cycle(S.group+move,S.size+1);
        SOUND(0);
    }else if(key&CIRCLE){
        if(S.group==S.size){
            if(!S.slot){SOUND(3);return;}
            int change=MEMBER(0)!=S.proposed[0];
            restore_members();
            for(int i=0;i<3;i++)MEMBER(i)=S.proposed[i];
            EV[180]=S.slot;
            place_members();
            if(!S.world){
                for(int i=0;i<3;i++)EV[248+i]=MEMBER(i)==255?254:MEMBER(i);
                RETURN|=change?10:2;
            }
            S.screen=DASHBOARD;
            SOUND(1);
            /* Let the game reload the new leader's model and portraits. */
            leave(1);
            return;
        }
        if((unsigned)S.slot>=CAPACITY){SOUND(3);return;}
        int id=S.available[S.group];
        for(int i=0;i<S.slot;i++)if(S.proposed[i]==id){SOUND(3);return;}
        S.proposed[S.slot++]=id;
        if((unsigned)S.slot==CAPACITY||S.slot==S.size)S.group=S.size;
        else S.group++;
        SOUND(1);
    }
}

static void rescue_prompt(void){
    title("Rescue");
    text(36,73,"Return to the Highwind?",YELLOW);
    text(36,96,"You keep your progress.",WHITE);
    text(36,114,"No rewards or healing are granted.",WHITE);
    text(36,147,"O  Return to ship         X  Cancel",CYAN);
    window(22,62,316,108);
}

static void control(int key,int arrows){
    if(key&START){leave(1);return;}
    int move=arrows&UP?-1:arrows&DOWN?1:0;
    if(S.screen==CONFIRM_RETURN){
        if(key&CROSS){S.screen=DASHBOARD;SOUND(4);}
        else if(key&CIRCLE){RETURN|=16;leave(1);}
        return;
    }
    if(S.screen==TRACKER){
        if(!input(key,arrows)){
            S.screen=DASHBOARD;
            sync_items();
            SOUND(4);
        }else if(key&(CIRCLE|SQUARE|L1|R1|L2|R2|SELECT|TRIANGLE))SOUND(1);
        else if(move)SOUND(0);
    }else if(S.screen==FORMATION)change_party(key,move);
    else if(key&CROSS)leave(0);
    else if(move){choose(move);SOUND(0);}
    else if((key&CIRCLE)||((S.choice==BATTLES||S.choice==LINK||S.choice==AUTOSAVE)&&(key&(LEFT|RIGHT)))){
        SOUND(1);
        switch(S.choice){
            case BATTLES:
                EV[176]^=1;
                if(S.world)*(volatile u32*)0x80116280=EV[176]&1;
                else RETURN|=1;
                break;
            case LINK:EV[234]=(EV[234]^1)|4;break;
            case AUTOSAVE:
                if(EV[234]&8)EV[234]=(EV[234]&~8)|6;
                else EV[234]=(EV[234]^2)|4;
                break;
            case RESCUE:S.screen=CONFIRM_RETURN;break;
            case PARTY:prepare();break;
            case SUSPEND:RETURN|=4;leave(1);break;
            default:S.tab=S.choice;S.screen=TRACKER;break;
        }
    }
}

void submenu_frame(int frame){
    (void)frame;
    int ready=TRANSITION==0;
    VOID(0x800230c4,int)(BACKBUFFER);
    if(ready)control(PRESSED,REPEAT);
    if(S.screen==TRACKER)render();
    else if(S.screen==FORMATION)formations();
    else if(S.screen==CONFIRM_RETURN)rescue_prompt();
    else dashboard();
}
