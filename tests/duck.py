"""Exercise DuckStation on its own X server, without touching the desktop or existing saves."""
import argparse, contextlib, os, pathlib, subprocess, signal, shutil, time
from PIL import Image
from Xlib import X, XK, display
from Xlib.ext import xtest

Path = pathlib.Path
ROOT=Path(__file__).resolve().parents[1]
KEYS={"Cross":"x","Circle":"z","Square":"a","Triangle":"s","Start":"Return","Select":"v",
      "Up":"Up","Down":"Down","Left":"Left","Right":"Right","L1":"q","L2":"1","R1":"w","R2":"2"}

def wait(seconds):
    """Ignore external pauses while the test and its emulator are suspended."""
    stamp=os.environ.get("PE_PAUSE_NS")
    if not stamp:
        time.sleep(seconds)
        return
    def active():
        return time.monotonic_ns()-int(Path(stamp).read_text())
    end=active()+round(seconds*1e9)
    while (remaining:=end-active())>0:time.sleep(remaining/1e9)

def stop(proc):
    if proc.poll() is None:
        os.killpg(proc.pid, signal.SIGTERM)
        try: proc.wait(timeout=4)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.wait()

@contextlib.contextmanager
def launch(game=None, *, slug='probe', speed=1, interpreter=False, state=None, renderer="Software"):
    if renderer not in ("Software","Vulkan"):raise ValueError("Unknown test renderer")
    base=ROOT/'.tmp'/'duck'
    app=Path(os.environ.get('DUCKSTATION',base/'DuckStation.AppImage'))
    bios=Path(os.environ.get('PS1_BIOS',base/'scph5501.bin'))
    profile=base/slug
    cfg=profile/'duckstation'
    out=profile/'captures'
    for path in (cfg/'bios',out,profile/'runtime',profile/'home',profile/'cache'):
        path.mkdir(exist_ok=True,parents=True,mode=0o700)
    shutil.copyfile(bios,cfg/'bios'/'scph5501.bin')
    options=f"""[Main]
SettingsVersion = 3
NoDesktopFile = true
SetupWizardIncomplete = false
ConfirmPowerOff = false
SaveStateOnExit = false
PauseOnFocusLoss = false
StartFullscreen = true
EmulationSpeed = {speed}
[GPU]
Renderer = {renderer}
[Display]
ShowOSDMessages = false
ShowSpeed = {str(bool(os.environ.get("PE_SPEED"))).lower()}
OptimalFramePacing = false
SkipPresentingDuplicateFrames = true
VSync = false
[CPU]
ExecutionMode = {"Interpreter" if interpreter else "Recompiler"}
[CDROM]
ReadSpeedup = {4 if os.environ.get('PE_FAST_CD') else 1}
SeekSpeedup = {4 if os.environ.get('PE_FAST_CD') else 1}
[Audio]
Backend = Null
Muted = true
[BIOS]
PathNTSCU = scph5501.bin
TTYLogging = true
[Logging]
LogToConsole = true
LogLevel = Info
[AutoUpdater]
CheckAtStartup = false
[Hotkeys]
SaveGameState1 = Keyboard/F1
LoadGameState1 = Keyboard/F2
ToggleFastForward = Keyboard/Tab
TogglePause = Keyboard/Space
FrameStep = Keyboard/Period
[Pad1]
Type = DigitalController
"""
    for button,k in KEYS.items():
        options+=f"{button} = Keyboard/{k.upper() if len(k)==1 else k}\n"
    (cfg/'settings.ini').write_text(options)
    env=os.environ|dict(HOME=str(profile/'home'),XDG_DATA_HOME=str(profile/'data'),
        XDG_RUNTIME_DIR=str(profile/'runtime'),XDG_CONFIG_HOME=str(profile),
        XDG_CACHE_HOME=str(profile/'cache'),QT_QPA_PLATFORM='xcb',LIBGL_ALWAYS_SOFTWARE='1')
    with contextlib.ExitStack() as stack:
        logfile=stack.enter_context((profile/'run.log').open('wb'))
        reader,writer=os.pipe()
        x=subprocess.Popen(['Xvfb','-displayfd',str(writer),'-screen','0','640x480x24','-nolisten','tcp','-noreset'],
            stdout=logfile,stderr=logfile,env=env,start_new_session=True,pass_fds=(writer,))
        stack.callback(stop,x)
        os.close(writer)
        with os.fdopen(reader) as number:
            env['DISPLAY']=':'+str(int(number.readline()))
        d=display.Display(env['DISPLAY'])
        stack.callback(d.close)
        cmd=[str(app),'-batch','-fastboot','-nogui','-fullscreen','-earlyconsole']
        if state: cmd+=['-statefile',str(Path(state).resolve())]
        cmd+=['--',str(Path(game).resolve())] if game else ['-bios']
        em=subprocess.Popen(cmd,stdout=logfile,stderr=subprocess.STDOUT,env=env,cwd=profile,start_new_session=True)
        stack.callback(stop,em)
        root=d.screen().root
        def execute(step):
            if em.poll() is not None:
                raise RuntimeError(f"DuckStation quit. See {logfile.name}")
            if step.startswith('@'):
                shot=root.get_image(0,0,640,480,X.ZPixmap,0xffffffff)
                pic=Image.frombytes('RGB',(640,480),shot.data,'raw','BGRX')
                pic.save(out/(step[1:]+'.png'))
                return pic
            if step.replace('.','',1).isdigit():
                wait(float(step))
                return
            for win in root.query_tree().children:
                if win.get_attributes().map_state==X.IsViewable and win.get_geometry().width>=500:
                    win.set_input_focus(X.RevertToParent, X.CurrentTime)
                    d.sync()
            key,_,duration=step.partition(':')
            keys=[d.keysym_to_keycode(XK.string_to_keysym(KEYS.get(k,k))) for k in key.split('+')]
            if any(k==0 for k in keys):raise ValueError(step)
            for k in keys:xtest.fake_input(d,X.KeyPress,k)
            d.sync()
            wait(float(duration or .09))
            for k in reversed(keys):xtest.fake_input(d,X.KeyRelease,k)
            d.sync()
            wait(.14)
        yield execute

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--game')
    p.add_argument('--slug',default='probe')
    p.add_argument('--speed',type=float,default=1)
    p.add_argument('--interpreter',action='store_true')
    p.add_argument('--state')
    p.add_argument('steps',nargs='*')
    args=vars(p.parse_args())
    steps=args.pop('steps') or ['4','@boot']
    with launch(**args) as execute:
        for step in steps: execute(step)

