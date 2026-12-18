"""Short-lived offline worker for a single private upload directory."""
import os
from pathlib import Path
import json,shutil,sys
from engine.settings import parse_envelope,canonical
from psx.build import build,package

def run(folder:Path):
    request=folder/"config.json"
    seed,options=parse_envelope(json.loads(request.read_bytes()))
    request.unlink()
    originals=folder/"discs"
    sources=[originals/f"{n}.bin" for n in (1,2,3)]
    previous=None
    def progress(step,fraction):
        nonlocal previous
        pair=step,int(fraction*100)
        if pair!=previous:
            print(canonical({"stage":pair[0],"progress":pair[1]}),flush=True)
            previous=pair
    output=folder/"build"
    package_tmp=folder/"download.zip.part"
    try:
        report=build(sources,output,seed,options,progress)
    finally:
        progress("erase",.95)
        shutil.rmtree(originals)
    progress("erased",.95)
    package(output,package_tmp,progress)
    os.replace(package_tmp,folder/"download.zip")
    shutil.rmtree(output)
    summary={key:report[key] for key in ("hash","sha256","sectors","checks","version")}
    print(canonical({"stage":"complete","progress":100,"report":summary}),flush=True)

if __name__=="__main__":
    os.umask(0o077)
    run(Path(sys.argv[1]))
