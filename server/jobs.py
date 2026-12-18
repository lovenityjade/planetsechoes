"""Capability-protected temporary jobs, owned by one private service process."""
import asyncio,contextlib,fcntl,hashlib,json,os,re,secrets,shutil,sys,time
from dataclasses import dataclass,field
from pathlib import Path
from engine.settings import canonical
from psx.merge import SIZES,DIGESTS

ROOT=Path(__file__).resolve().parents[1]
DOWNLOAD_SECONDS=24*60*60
IDLE_SECONDS=60*60
CHUNK_BYTES=8*1024**2
PART=re.compile(r"bytes ([0-9]{1,10})-([0-9]{1,10})/([0-9]{1,10})")
AUTH=re.compile(r"Bearer ([a-zA-Z0-9_-]{43})")
HASH=re.compile(r"[0-9a-f]{64}")
DEFAULT_MEDIA=tuple(zip(SIZES,DIGESTS,strict=True))

class JobError(Exception):
    def __init__(self,status,message):
        self.status=status
        self.message=message

def private_write(path,content):
    scratch=path.with_suffix(".new")
    with scratch.open("w",encoding="utf8") as out:out.write(canonical(content))
    os.chmod(scratch,0o600)
    scratch.replace(path)

@dataclass(eq=False)
class Job:
    path:Path
    expires:float
    seed_hash:str
    received:set=field(default_factory=set)
    stage:str="upload"
    progress:int=0
    phase:str="waiting"
    report:dict=field(default_factory=dict)
    offsets:dict=field(default_factory=dict)
    digests:dict=field(default_factory=dict)
    owner:str|None=None
    writers:dict=field(default_factory=dict)
    readers:set=field(default_factory=set)
    runner:asyncio.Task|None=None
    closed:bool=False

    def view(self):
        return {"phase":self.phase,"stage":self.stage,"progress":self.progress,
                "received":sorted(self.received),"expires":int(self.expires),
                "offsets":dict(self.offsets),"hash":self.seed_hash,"report":self.report}

    def persist(self):
        if not self.closed:private_write(self.path/"job.json",self.view())

async def worker(job):
    env=os.environ|{"PYTHONDONTWRITEBYTECODE":"1"}
    env.setdefault("TMPDIR",str(ROOT/".tmp"))
    env.setdefault("XDG_CACHE_HOME",str(ROOT/".tmp/cache"))
    proc=await asyncio.create_subprocess_exec(sys.executable,"-m","server.worker",str(job.path),
        stdout=asyncio.subprocess.PIPE,cwd=ROOT,env=env)
    report=None
    try:
        async for line in proc.stdout:
            item=json.loads(line)
            job.progress=item["progress"]
            job.stage=item["stage"]
            if "report" in item:report=item["report"]
        rc=await proc.wait()
        if rc or not report:raise RuntimeError("Build failed")
        return report
    finally:
        if proc.returncode is None:
            with contextlib.suppress(ProcessLookupError):proc.terminate()
            try:await asyncio.wait_for(proc.wait(),timeout=3)
            except asyncio.TimeoutError:
                with contextlib.suppress(ProcessLookupError):proc.kill()
                await proc.wait()

class Registry:
    def __init__(self,base,*,media=DEFAULT_MEDIA,generate=worker,clock=time.time,max_jobs=4,
                 cleanup_interval=15,max_active=None,chunk_size=CHUNK_BYTES,chunk_hashes=None):
        self.base=Path(base).resolve()
        if self.base==ROOT or self.base.is_relative_to(ROOT/"web"):
            raise ValueError("Use a directory outside the public site")
        self.base.mkdir(mode=0o700,parents=True,exist_ok=True)
        os.chmod(self.base,0o700)
        self.build=generate
        self.clock=clock
        self.media=media
        self.jobs={}
        self.capacity=max_jobs
        self.active_limit=max_active or max_jobs
        self.chunk_size=chunk_size
        self.chunk_hashes=chunk_hashes
        if chunk_hashes is not None:
            for (size,_),parts in zip(media,chunk_hashes,strict=True):
                if (len(parts)!=(size+chunk_size-1)//chunk_size
                    or not all(HASH.fullmatch(x) for x in parts)):
                    raise ValueError("Invalid disc verification manifest")
        self.interval=cleanup_interval
        self.slots=asyncio.Semaphore(1)

    async def start(self):
        self.lock=os.open(self.base,os.O_RDONLY|os.O_DIRECTORY)
        try:
            fcntl.flock(self.lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            self.restore()
        except BaseException:
            os.close(self.lock)
            raise
        self.timer=asyncio.create_task(self.clean_loop())

    def restore(self):
        # Retain only finished downloads across restarts. An interrupted upload
        # or generation must never leave a forgotten copy of an input disc.
        for path in self.base.iterdir():
            if not HASH.fullmatch(path.name) or path.is_symlink() or not path.is_dir():continue
            try:
                doc=json.loads((path/"job.json").read_bytes())
                if (doc["phase"]=="ready" and doc["expires"]>self.clock()
                    and re.fullmatch("[0-9A-F]{8}",doc["hash"])
                    and {x.name for x in path.iterdir()}=={"job.json","download.zip"}
                    and (path/"download.zip").is_file() and not (path/"download.zip").is_symlink()
                    and not (path/"job.json").is_symlink()):
                    job=Job(path,doc["expires"],doc["hash"],phase="ready",report=doc["report"],
                            stage="complete",progress=100,received={1,2,3})
                    self.jobs[path.name]=job
                    continue
            except (OSError,ValueError,KeyError,TypeError):pass
            shutil.rmtree(path)

    async def finish(self):
        self.timer.cancel()
        with contextlib.suppress(asyncio.CancelledError):await self.timer
        for job in tuple(self.jobs.values()):
            if job.phase!="ready" or job.expires<=self.clock():await self.erase(job)
        os.close(self.lock)

    async def clean_loop(self):
        while True:
            await asyncio.sleep(self.interval)
            await self.collect()

    async def collect(self):
        for job in tuple(self.jobs.values()):
            if self.clock()>=job.expires:await self.erase(job)

    async def erase(self,job):
        if job.closed:return
        job.closed=True
        self.jobs.pop(job.path.name,None)
        for stream in (*job.writers.values(),*job.readers):stream.close()
        if job.runner and not job.runner.done():
            job.runner.cancel()
            with contextlib.suppress(asyncio.CancelledError):await job.runner
        if job.path.exists():shutil.rmtree(job.path)

    async def lookup(self,authorization):
        match=AUTH.fullmatch(authorization or "")
        key=hashlib.sha256(match[1].encode("ascii")).hexdigest() if match else ""
        job=self.jobs.get(key)
        if job and job.expires<=self.clock():
            await self.erase(job)
            job=None
        if not job:raise JobError(404,"Ce lien privé est inconnu, supprimé ou expiré.")
        return job

    async def create(self,config,seed_hash,owner=None):
        await self.collect()
        active=[j for j in self.jobs.values() if j.phase in ("waiting","building")]
        if owner and sum(j.owner==owner for j in active)>=2:
            raise JobError(429,"Deux transferts en cours. Termine ou supprime une partie avant de continuer.")
        if len(self.jobs)>=self.capacity or len(active)>=self.active_limit:
            raise JobError(503,"Toutes les places sont occupées. Réessaie plus tard.")
        needed=sum(v[0] for v in self.media)+2*900*1024**2
        if shutil.disk_usage(self.base).free<needed*(1+len(active)):
            raise JobError(507,"Espace insuffisant pour une nouvelle partie.")
        token=secrets.token_urlsafe(32)
        key=hashlib.sha256(token.encode("ascii")).hexdigest()
        path=self.base/key
        path.mkdir(mode=0o700)
        try:
            job=Job(path,self.clock()+IDLE_SECONDS,seed_hash,owner=owner)
            (path/"discs").mkdir(mode=0o700)
            private_write(path/"config.json",config)
            job.persist()
            self.jobs[key]=job
            return token,job
        except BaseException:
            shutil.rmtree(path)
            raise

    async def upload(self,job,n,length,source,content_range=None):
        if n not in (1,2,3):raise JobError(400,"Numéro de disque invalide.")
        if job.phase!="waiting" or n in job.received or n in job.writers:
            raise JobError(409,"Ce disque a déjà été reçu ou est en cours de transfert.")
        expected,checksum=self.media[n-1]
        offset=job.offsets.get(n,0)
        # Only accept contiguous, aligned chunks. Acknowledgements always point
        # at the next byte, even when a response was lost after the write.
        if content_range is not None:
            span=PART.fullmatch(content_range)
            if not span or int(span[3])!=expected:
                raise JobError(422,"Plage de transfert invalide.")
            if int(span[1])!=offset:
                raise JobError(409,"Vérifie la position du transfert.")
            required=min(self.chunk_size,expected-offset)
            if int(span[2])!=offset+required-1:
                raise JobError(422,"Plage de transfert invalide.")
        elif offset or self.chunk_hashes is not None:
            raise JobError(422,"Plage de transfert invalide.")
        else:
            # Legacy whole-track clients are supported on loopback only.
            required=expected
        if length!=str(required):raise JobError(422,f"Taille incorrecte pour le disque {n} US MODE2/2352.")
        path=job.path/"discs"/f"{n}.bin"
        total=0
        digest=job.digests[n].copy() if offset else hashlib.sha256()
        chunk=hashlib.sha256()
        committed=False
        try:
            with path.open("r+b" if offset else "xb") as stream:
                job.writers[n]=stream
                stream.seek(offset)
                async for block in source:
                    if job.closed:raise JobError(410,"Génération supprimée.")
                    total+=len(block)
                    if total>required:raise JobError(413,"Taille excessive.")
                    if block:job.expires=self.clock()+IDLE_SECONDS
                    stream.write(block)
                    digest.update(block)
                    if self.chunk_hashes is not None:chunk.update(block)
                if job.closed:raise JobError(410,"Génération supprimée.")
            if total!=required:raise JobError(422,"Plage de transfert invalide.")
            if self.chunk_hashes is not None and chunk.hexdigest()!=self.chunk_hashes[n-1][offset//self.chunk_size]:
                raise JobError(422,f"Le disque {n} ne correspond pas à la révision US attendue.")
            if offset+total==expected:
                if digest.hexdigest()!=checksum:
                    job.offsets.pop(n,None)
                    job.digests.pop(n,None)
                    offset=0
                    raise JobError(422,f"Le disque {n} ne correspond pas à la révision US attendue.")
                job.received.add(n)
                job.digests.pop(n,None)
            else:
                job.digests[n]=digest
            job.offsets[n]=offset+total
            committed=True
        finally:
            job.writers.pop(n,None)
            if not committed and not job.closed:
                if offset:os.truncate(path,offset)
                else:path.unlink(missing_ok=True)

    def queue(self,job):
        if job.phase!="waiting" or job.received!={1,2,3} or job.writers:
            raise JobError(409,"Trois disques distincts et vérifiés sont nécessaires.")
        job.phase="building"
        job.stage="queue"
        job.expires=self.clock()+IDLE_SECONDS
        job.persist()
        job.runner=asyncio.create_task(self.process(job))

    async def process(self,job):
        try:
            async with self.slots:
                report=await self.build(job)
                if not (job.path/"download.zip").is_file() or report["hash"]!=job.seed_hash:
                    raise RuntimeError("Build output mismatch")
            for item in job.path.iterdir():
                if item.name not in ("download.zip","job.json"):
                    if item.is_dir():shutil.rmtree(item)
                    else:item.unlink()
            job.report=report
            job.owner=None
            job.offsets.clear()
            job.expires=self.clock()+DOWNLOAD_SECONDS
            job.phase="ready"
            job.stage="complete"
            job.progress=100
            job.persist()
        except asyncio.CancelledError:raise
        except Exception:
            shutil.rmtree(job.path,ignore_errors=True)
            job.phase="failed"
            job.stage="failed"
            job.report={}
            job.expires=self.clock()+600

