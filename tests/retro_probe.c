/* Minimal software-only controller for the installed libretro PS1 cores.
 * One core per isolated process. Read-only RAM checks, no game files here.
 */
#include <libretro.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static char system_dir[4096], save_dir[4096];
static unsigned int held, width, height;
static enum retro_pixel_format format;
static unsigned char video[2048*1024*4];
static size_t audio_frames;
static bool environment(unsigned cmd,void *data) {
    switch(cmd) {
      case RETRO_ENVIRONMENT_GET_SYSTEM_DIRECTORY:
        *(const char**)data=system_dir;return true;
      case RETRO_ENVIRONMENT_GET_SAVE_DIRECTORY:
        *(const char**)data=save_dir;return true;
      case RETRO_ENVIRONMENT_GET_CAN_DUPE:
        *(bool*)data=true;return true;
      case RETRO_ENVIRONMENT_SET_PIXEL_FORMAT:
        format=*(enum retro_pixel_format*)data;
        return format==RETRO_PIXEL_FORMAT_RGB565||format==RETRO_PIXEL_FORMAT_XRGB8888||
               format==RETRO_PIXEL_FORMAT_0RGB1555;
      case RETRO_ENVIRONMENT_GET_VARIABLE_UPDATE:
        *(bool*)data=false;return true;
      case RETRO_ENVIRONMENT_SET_VARIABLES:
      case RETRO_ENVIRONMENT_SET_CONTROLLER_INFO:
      case RETRO_ENVIRONMENT_SET_INPUT_DESCRIPTORS:
      case RETRO_ENVIRONMENT_SET_SUPPORT_NO_GAME:
      case RETRO_ENVIRONMENT_SET_GEOMETRY:
      case RETRO_ENVIRONMENT_SET_SYSTEM_AV_INFO:
      case RETRO_ENVIRONMENT_SET_PERFORMANCE_LEVEL:
      case RETRO_ENVIRONMENT_GET_INPUT_BITMASKS:return true;
      case RETRO_ENVIRONMENT_GET_VARIABLE:
        ((struct retro_variable*)data)->value=NULL;return false;
      default:return false;
    }
}
static void poll_pad(void){}
static int16_t input(unsigned port,unsigned device,unsigned ix,unsigned id){
    if(port||device!=RETRO_DEVICE_JOYPAD||ix)return 0;
    if(id==RETRO_DEVICE_ID_JOYPAD_MASK)return (int16_t)held;
    return id<16?(held>>id)&1:0;
}
static void view(const void*frame,unsigned w,unsigned h,size_t pitch){
    if(!frame||frame==RETRO_HW_FRAME_BUFFER_VALID)return;
    if(!w||!h||w>2048||h>1024)abort();
    size_t step=w*(format==RETRO_PIXEL_FORMAT_XRGB8888?4:2);
    if(pitch<step)abort();
    height=h;width=w;
    for(unsigned i=0;i<h;i++)
        memcpy(video+step*i,(const unsigned char*)frame+pitch*i,step);
}
static void sample(int16_t l,int16_t r){
    if(l||r)audio_frames++;
}
static size_t samples(const int16_t *bytes,size_t frames){
    for(size_t i=0;i<frames;i++)sample(bytes[2*i],bytes[2*i+1]);
    return frames;
}

int start_game(const char* bios,const char* save,const char* path) {
    if(strlen(bios)>=sizeof(system_dir)||strlen(save)>=sizeof(save_dir))return 0;
    strcpy(system_dir,bios);
    strcpy(save_dir,save);
    retro_set_environment(environment);
    retro_set_video_refresh(view);
    retro_set_audio_sample(sample);
    retro_set_audio_sample_batch(samples);
    retro_set_input_poll(poll_pad);
    retro_set_input_state(input);
    retro_init();
    struct retro_game_info game={.path=path};
    struct retro_system_info system={0};
    retro_get_system_info(&system);
    fprintf(stderr,"Core %s %s\n",system.library_name,system.library_version);
    if(!retro_load_game(&game))return 0;
    retro_set_controller_port_device(0,RETRO_DEVICE_JOYPAD);
    return 1;
}
void play(unsigned mask,unsigned n){
    held=mask;
    for(unsigned i=0;i<n;i++)retro_run();
}
unsigned visible(void){return width|(height<<16);}
size_t audible(void){return audio_frames;}
const void *image_data(void){return video;}
int colors(void){return format;}
int peek(void *buf,unsigned address,unsigned length){
    size_t n=retro_get_memory_size(RETRO_MEMORY_SYSTEM_RAM);
    const void *src=retro_get_memory_data(RETRO_MEMORY_SYSTEM_RAM);
    if(!src||address>n||n-address<length)return 0;
    memcpy(buf,(const unsigned char*)src+address,length);
    return 1;
}
void stop_game(void){
    retro_unload_game();
    retro_deinit();
}
