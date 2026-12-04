"""Local VR180 production entry point. See film/README.md for commands."""
import argparse
from contextlib import contextmanager,nullcontext
from dataclasses import dataclass
from fractions import Fraction
import errno
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import time
import urllib.request
import wave


ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / 'output'
BLEND = ROOT / 'CosmicOdyssey.blend'
SPEC = json.loads((ROOT / 'timeline.json').read_text(encoding='utf-8'))
SHOTS = SPEC['shots']
CROP = '0000000000000000000000004000000040000000'
MKV_HASH = '4d14b615819d2e106893d68114e45f7bbe8092dcb4c7c3599a0c0a52313321a9'


@dataclass(frozen=True)
class Profile:
    eye: int
    fps: int
    samples: int
    proof: bool = False


PROFILES = {'master': Profile(4096, 90, 80), '6k90': Profile(3072, 90, 80),
            '8k60': Profile(4096, 60, 80), '6k60': Profile(3072, 60, 80),
            'review': Profile(640, 24, 12, True)}


def run(*args, env=None):
    subprocess.run([str(arg) for arg in args], check=True, env=env)


def capture(*args):
    return subprocess.check_output([str(arg) for arg in args], encoding='utf-8', errors='replace')


def save_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name+'.partial')
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
    tmp.replace(path)


def find_tool(name):
    override = os.environ.get('VR_'+name.upper())
    found = shutil.which(override or name)
    if found:
        return Path(found).resolve()
    if override and Path(override).is_file():
        return Path(override).resolve()
    if name == 'blender':
        install = Path(os.getenv('ProgramFiles', '/opt'))/'Blender Foundation'
        choices = sorted(install.glob('Blender */blender.exe'), reverse=True)
        if choices:
            return choices[0]
    if name == 'mkvmerge':
        portable = ROOT/'cache/tools/mkvtoolnix/mkvmerge.exe'
        if portable.is_file():
            return portable
        if os.name == 'nt':
            folder = portable.parents[1]
            folder.mkdir(parents=True, exist_ok=True)
            archive = folder/'mkvtoolnix-104.7z'
            url = 'https://mkvtoolnix.download/windows/releases/104.0/mkvtoolnix-64-bit-104.0.7z'
            if not archive.is_file():
                urllib.request.urlretrieve(url, archive)
            with archive.open('rb') as f:
                if hashlib.file_digest(f, 'sha256').hexdigest() != MKV_HASH:
                    raise ValueError('MKVToolNix archive checksum mismatch')
            run('tar.exe', '-xf', archive, '-C', folder)
            return portable
    raise FileNotFoundError(f'Install {name} or set VR_{name.upper()} to its executable.')


def blender_python():
    if os.environ.get('VR_BLENDER_PYTHON') and os.environ.get('VR_OCIO_CONFIG'):
        return Path(os.environ['VR_BLENDER_PYTHON']), Path(os.environ['VR_OCIO_CONFIG'])
    install = find_tool('blender').parent
    for config in sorted(install.glob('*/datafiles/colormanagement/config.ocio'), reverse=True):
        bin_dir = config.parents[2]/'python/bin'
        choices = list(bin_dir.glob('python.exe')) or sorted(bin_dir.glob('python3.*'))
        if choices:
            return choices[0], config
    raise FileNotFoundError('Set VR_BLENDER_PYTHON and VR_OCIO_CONFIG for this Blender installation.')


def blender(script, *args, project=True, cpu_preparation=None):
    cmd = [find_tool('blender'), '-b']
    if project:
        cmd.append(BLEND)
    threads=int(os.environ.get('VR_BLENDER_THREADS','12'))
    if threads<1:
        raise ValueError('VR_BLENDER_THREADS must be positive')
    cpu=os.environ.get('VR_BLENDER_DEVICE','').casefold()=='cpu'
    cmd += ['-t',str(threads),'--python-exit-code','3']
    if cpu and cpu_preparation is not None:
        cmd += ['-P',ROOT/cpu_preparation]
    cmd += ['-P',ROOT/script]
    if args:
        cmd += ['--', *args]
    # A CPU Cycles worker can still feed the native NVENC encoder. Scope the
    # CUDA mask to Blender so the subsequent FFmpeg process sees the GPU.
    render_env = None
    if cpu:
        render_env = dict(os.environ, CUDA_VISIBLE_DEVICES='-1')
    run(*cmd, env=render_env)


def digest(paths, salt=''):
    h = hashlib.sha256(salt.encode())
    for p in paths:
        h.update(p.name.encode())
        with p.open('rb') as file:
            for chunk in iter(lambda: file.read(2**20), b''):
                h.update(chunk)
    return h.hexdigest()


@contextmanager
def job_lock(path,wait=False):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('a+b') as f:
        if os.name == 'nt':
            import msvcrt
            if f.tell()==0:
                f.write(b'0')
                f.flush()
            f.seek(0)
            while True:
                try:
                    msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                    break
                except OSError as e:
                    if e.errno not in (errno.EACCES,errno.EAGAIN,errno.EDEADLK):
                        raise
                    if not wait:
                        raise RuntimeError(f'Another job is using {path.parent}') from e
                    time.sleep(0.5)
        else:
            import fcntl
            fcntl.flock(f.fileno(),fcntl.LOCK_EX|(0 if wait else fcntl.LOCK_NB))
        # This workstation can stay unattended for a multi-day native render.
        # Hold system idle sleep on this thread; ordinary screen timeout still
        # works and the OS releases the request if the render exits or crashes.
        if os.name=='nt':
            import ctypes
            set_state=ctypes.windll.kernel32.SetThreadExecutionState
            previous=set_state(0x80000001)
        try:
            yield
        finally:
            if os.name=='nt' and previous:
                set_state(previous)


def probe(path):
    return json.loads(capture(find_tool('ffprobe'), '-v','error','-show_streams',
                              '-show_format','-of','json',path))


def check_video(path, prof, frames, final=False):
    info=probe(path)
    video=next(s for s in info['streams'] if s['codec_type']=='video')
    expected=('h264','yuv420p') if prof.proof else ('hevc','yuv420p10le')
    if (video['codec_name'],video['pix_fmt'])!=expected or (video['width'],video['height'])!=(2*prof.eye,prof.eye):
        raise ValueError(f'{path.name}: unexpected video format')
    if abs(float(Fraction(video['r_frame_rate']))-prof.fps)>0.01:
        raise ValueError(f'{path.name}: wrong frame cadence {video["r_frame_rate"]}')
    if video.get('nb_frames','N/A') not in ('N/A',None):
        count=int(video['nb_frames'])
    else:
        count=int(capture(find_tool('ffprobe'),'-v','error','-select_streams','v:0','-count_packets',
                          '-show_entries','stream=nb_read_packets','-of','csv=p=0',path).strip().split(',')[0])
    if count!=frames:
        raise ValueError(f'{path.name}: got {count} frames, expected {frames}')
    if final:
        if abs(float(info['format']['duration'])-frames/prof.fps)>0.00012:
            raise ValueError('Container duration differs from the render timeline')
        audio=[(s['codec_name'],s['channels']) for s in info['streams'] if s['codec_type']=='audio']
        if audio!=[('opus',10),('aac',2)]:
            raise ValueError(f'Unexpected audio streams: {audio}')
        track=json.loads(capture(find_tool('mkvmerge'), '--ui-language','en','-J',path))['tracks'][0]['properties']
        if track.get('stereo_mode')!=1 or track.get('projection_type')!=1 or track.get('projection_private','').lower()!=CROP:
            raise ValueError(f'Invalid Matroska VR180 projection in {path}')
    return info


def scene_checks(folder):
    signature=digest([BLEND,ROOT/'check_scene.py',ROOT/'timeline.json'])
    check=folder/'checks'
    state=check/'signature.json'
    with job_lock(check/'generation.lock',wait=True):
        if not state.is_file() or json.loads(state.read_text())!=signature or not all((check/f).is_file() for f in ('directions.json','geometry.json')):
            blender('check_scene.py',check)
            save_json(state,signature)
    return check


def audio(check, cache):
    expected=SHOTS[-1]['end']*48000
    sig=digest([ROOT/'sound.py',ROOT/'timeline.json',check/'directions.json'])
    cache=cache/sig[:16]
    files=[cache/'score-tbe.wav',cache/'score-stereo.wav']
    mark=cache/'signature.json'
    with job_lock(cache/'generation.lock',wait=True):
        if mark.is_file() and json.loads(mark.read_text())==sig and all(f.is_file() for f in files):
            with wave.open(str(files[0])) as tbe, wave.open(str(files[1])) as stereo:
                if all(w.getnframes()==expected and w.getframerate()==48000 and w.getnchannels()==n
                       for w,n in [(tbe,10),(stereo,2)]):
                    return files
        run(blender_python()[0],ROOT/'sound.py','--out',cache,'--positions',check/'directions.json')
        save_json(mark,sig)
    return files


def interval(args, prof):
    shots=[s for s in SHOTS if args.shot is None or s['id']==args.shot]
    low=shots[0]['start']*prof.fps
    high=shots[-1]['end']*prof.fps
    a=low if args.start is None else Fraction(args.start)*prof.fps
    b=high if args.end is None else Fraction(args.end)*prof.fps
    if int(a)!=a or int(b)!=b or not low<=a<b<=high:
        raise ValueError('Absolute time range must lie inside the selected shot and on an output frame boundary.')
    return int(a),int(b),shots


def chunks(first, stop, shots, fps):
    # A second of stereo EXRs fits comfortably on the render host. Boundaries
    # are absolute so a completed excerpt is reusable in the full master.
    for shot in shots:
        cursor=max(first,shot['start']*fps)
        end=min(stop,shot['end']*fps)
        while cursor<end:
            nxt=min((cursor//fps+1)*fps,end)
            yield shot['id'],cursor,nxt
            cursor=nxt


def piece_path(folder, job):
    name,first,stop=job
    return folder/'segments'/f'{name}-{first:06d}-{stop:06d}.mp4'


def checked_piece(path, prof, count):
    if not path.exists():
        return False
    try:
        check_video(path,prof,count)
        return True
    except (OSError,ValueError,subprocess.CalledProcessError,StopIteration):
        return False


def inspection_complete(path,eye):
    try:
        with path.open('rb') as handle:
            if os.fstat(handle.fileno()).st_size<45:
                return False
            header=handle.read(24)
            handle.seek(-12,2)
            end=handle.read(12)
    except FileNotFoundError:
        return False
    return (header[:8]==bytes.fromhex('89504e470d0a1a0a') and header[12:16]==b'IHDR'
            and struct.unpack('>II',header[16:24])==(eye*2,eye)
            and end==bytes.fromhex('0000000049454e44ae426082'))


def render_status(folder,jobs,prof,dst):
    encoded=0;loose=0
    for job in jobs:
        shot,first,stop=job
        piece=piece_path(folder,job)
        if checked_piece(piece,prof,stop-first):
            encoded+=stop-first
            continue
        directory=folder/'frames'/piece.stem
        if not directory.is_dir():
            continue
        if prof.proof:
            found=sum(inspection_complete(directory/f'{shot}-{i:06d}.png',prof.eye) for i in range(first,stop))
        else:
            found=sum(all((directory/f'{shot}-{i:06d}_{eye}.exr').is_file() for eye in ('L','R')) for i in range(first,stop))
        # The writer can finish encoding and release these frames while a
        # status reader is counting. An encoded second takes precedence.
        if checked_piece(piece,prof,stop-first):
            encoded+=stop-first
        else:
            loose+=found
    state=folder/'progress.json'
    return {'scene':folder.name,'expected_pairs':sum(end-start for _,start,end in jobs),
            'pairs_in_checked_video_segments':encoded,'additional_stereo_pairs_on_disk':loose,
            'total_pairs_available':encoded+loose,'muxed_movie_exists':dst.is_file(),
            'output':str(dst),'last_render_state':json.loads(state.read_text(encoding='utf8')) if state.is_file() else None}


def render_frame_range(folder,prof,job,first,stop):
    frames=folder/'frames'/piece_path(folder,job).stem
    frames.mkdir(parents=True,exist_ok=True)
    preparation='measurements/horizon_integration.py' if job[0]=='horizon' and prof==PROFILES['master'] else None
    blender('render_frames.py','--shot',job[0],'--first',first,'--stop',stop,'--fps',prof.fps,'--eye',prof.eye,
            '--samples',prof.samples,'--out',frames,*(['--proof'] if prof.proof else []),cpu_preparation=preparation)
    return frames


def release_encoded_frames(folder,prof,job):
    """Release this segment's named intermediates after validating its encoded video."""
    name,first,stop=job
    frames=folder/'frames'/piece_path(folder,job).stem
    if not frames.is_dir():
        return
    suffixes=('.png',) if prof.proof else ('_L.exr','_R.exr')
    for i in range(first,stop):
        for suffix in suffixes:
            try:
                (frames/f'{name}-{i:06d}{suffix}').unlink(missing_ok=True)
            except PermissionError:
                pass  # An inspection process may still have the frame open.
    try:
        frames.rmdir()
    except OSError as error:
        if error.errno not in (errno.ENOENT,errno.ENOTEMPTY,errno.EEXIST,errno.EACCES):
            raise


def render_piece(folder, prof, job):
    name,first,stop=job
    dst=piece_path(folder,job)
    dst.parent.mkdir(parents=True,exist_ok=True)
    if checked_piece(dst,prof,stop-first):
        release_encoded_frames(folder,prof,job)
        return
    frames=render_frame_range(folder,prof,job,first,stop)
    ff=find_tool('ffmpeg')
    tmp=dst.with_suffix('.partial.mp4')
    if prof.proof:
        run(ff,'-hide_banner','-loglevel','error','-y','-framerate',prof.fps,'-start_number',first,
            '-i',frames/(name+'-%06d.png'),'-frames:v',stop-first,'-c:v','libx264','-preset','fast',
            '-crf','15','-g',prof.fps,'-bf','0','-vf','scale=out_color_matrix=bt709,format=yuv420p',
            '-color_primaries','bt709','-colorspace','bt709','-color_trc','iec61966-2-1',
            '-video_track_timescale','90000','-movflags','+faststart',tmp)
    else:
        py,ocio=blender_python()
        run(py,ROOT/'encode_frames.py','--shot',name,'--frames',frames,'--output',tmp,'--first',first,
            '--stop',stop,'--fps',prof.fps,'--eye',prof.eye,'--ocio',ocio,'--ffmpeg',ff)
    check_video(tmp,prof,stop-first)
    tmp.replace(dst)
    release_encoded_frames(folder,prof,job)


def chapter_time(seconds):
    ms=round(seconds*1000)
    return f'{ms//3600000:02d}:{ms//60000%60:02d}:{ms//1000%60:02d}.{ms%1000:03d}'


def pack(folder,jobs,prof,first,stop,dst,check):
    pieces=[piece_path(folder,j) for j in jobs]
    for p,j in zip(pieces,jobs):
        if not checked_piece(p,prof,j[2]-j[1]):
            raise ValueError(f'Missing or invalid rendered segment {p.name}')
    work=folder/f'pack-{first:06d}-{stop:06d}'
    work.mkdir(parents=True,exist_ok=True)
    inputs=work/'video.ffconcat'
    # Paths are generated locally and contain no user text.
    inputs.write_text('ffconcat version 1.0\n'+''.join(f"file '../segments/{p.name}'\n" for p in pieces),encoding='ascii')
    video=work/'joined.mp4'
    ff=find_tool('ffmpeg')
    run(ff,'-hide_banner','-loglevel','error','-y','-f','concat','-safe','0','-i',inputs,'-an',
        '-c:v','copy','-video_track_timescale','90000',video)
    check_video(video,prof,stop-first)
    wav=audio(check,folder.parent.parent/'audio')
    first_sample=round(Fraction(first*48000,prof.fps))
    end_sample=round(Fraction(stop*48000,prof.fps))
    cut=f'atrim=start_sample={first_sample}:end_sample={end_sample},asetpts=PTS-STARTPTS'
    sound=work/'tracks.mkv'
    # A one-frame 90 Hz excerpt needs separate first and last Opus packets
    # so Matroska readers apply both codec delay and end discard.
    opus_ms=10 if end_sample-first_sample<=648 else 20
    run(ff,'-hide_banner','-loglevel','error','-y','-i',wav[0],'-i',wav[1],
        '-filter_complex',f'[0:a]{cut}[spatial];[1:a]{cut}[stereo]','-map','[spatial]','-map','[stereo]','-c:a:0','libopus',
        '-mapping_family:a:0','255','-frame_duration:a:0',opus_ms,'-b:a:0','768k',
        '-c:a:1','aac','-b:a:1','320k',sound)
    from audio_padding import trim_aac,set_picture_duration
    trimmed=work/'tracks-trimmed.mka'
    trim_aac(sound,trimmed,end_sample-first_sample)
    chapters=work/'chapters.txt'
    lines=[]
    for s in SHOTS:
        if max(first,s['start']*prof.fps)<min(stop,s['end']*prof.fps):
            n=len(lines)//2+1
            lines.extend([f'CHAPTER{n:02d}='+chapter_time(max(0,s['start']-first/prof.fps)),
                          f'CHAPTER{n:02d}NAME='+s['title']])
    chapters.write_text('\n'.join(lines)+'\n',encoding='utf-8')
    dst.parent.mkdir(parents=True,exist_ok=True)
    tmp=dst.with_suffix('.partial.mkv')
    run(find_tool('mkvmerge'),'--ui-language','en','--quiet','-o',tmp,'--title',SPEC['title'],'--timestamp-scale','10000',
        '--disable-track-statistics-tags','--chapter-charset','UTF-8','--chapters',chapters,
        '--no-track-tags','--stereo-mode','0:1','--projection-type','0:1',
        '--projection-private','0:'+CROP,'--default-duration',f'0:{prof.fps}fps',video,
        '--track-name','0:FB360 TBE 8.2','--track-name','1:Stereo','--default-track-flag','0:1',
        '--default-track-flag','1:0','--no-track-tags',trimmed)
    set_picture_duration(tmp,Fraction(stop-first,prof.fps))
    check_video(tmp,prof,stop-first,True)
    tmp.replace(dst)
    return dst


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('assets','build','boards','preview','render','pack','verify','status'))
    parser.add_argument('--profile',choices=PROFILES)
    parser.add_argument('--shot',choices=[s['id'] for s in SHOTS])
    parser.add_argument('--start',help='Absolute inclusive start, in seconds or a fraction.')
    parser.add_argument('--end',help='Absolute exclusive end, in seconds or a fraction.')
    parser.add_argument('--cache',type=Path,default=ROOT/'cache/jobs')
    parser.add_argument('--file',type=Path,help='Matroska output or file to verify.')
    parser.add_argument('--priority',choices=[s['id'] for s in SHOTS],help='Render this shot first.')
    parser.add_argument('--inspect-at',type=int,action='append',default=[],metavar='SECOND',
                        help='Render this native stereo pair first and retain a review still. Repeatable.')
    parser.add_argument('--inspect-frame',type=int,action='append',default=[],metavar='FRAME',
                        help='Inspect this exact absolute, zero-based output frame. Repeatable.')
    args=parser.parse_args()
    OUTPUT.mkdir(parents=True,exist_ok=True)
    if args.action in ('assets','build','boards','render','preview'):
        from cloud_data import fetch
        for level in ('quarter','half'):
            fetch(level)
    if args.action=='assets':
        return
    if args.action=='build':
        blender('build_scene.py',project=False)
        return
    if args.action=='boards':
        blender('render_frames.py','--boards','--eye','1536','--samples','48','--out',OUTPUT/'boards')
        return
    profile=args.profile or ('review' if args.action=='preview' else 'master')
    prof=PROFILES[profile]
    first,stop,shots=interval(args,prof)
    inspection_frames=list(dict.fromkeys([t*prof.fps for t in args.inspect_at]+args.inspect_frame))
    if any(i<first or i>=stop for i in inspection_frames):
        parser.error('Inspection frame lies outside the selected interval.')
    tag='' if first==0 and stop==198*prof.fps else f'_{first:06d}-{stop:06d}'
    dst=(args.file or OUTPUT/f'CosmicOdyssey_{profile}{tag}_FB360_SBS_180.mkv').resolve()
    if args.action=='verify':
        info=check_video(dst,prof,stop-first,True)
        run(blender_python()[0],ROOT/'quality.py',dst,find_tool('ffmpeg'),prof.fps,first,stop-first,
            dst.with_suffix('.frames.json'),'--ffprobe',find_tool('ffprobe'))
        print(dst,info['format']['duration'],'seconds;',stop-first,'stereo frames')
        return
    assets=sorted(p for p in (ROOT/'assets').iterdir() if p.suffix.lower() in ('.jpg','.png','.hdr','.exr','.glb','.vdb','.npz'))
    dependencies=[BLEND,ROOT/'timeline.json',ROOT/'render_frames.py',ROOT/'encode_frames.py',*assets]
    snapshot={p:(p.stat().st_size,p.stat().st_mtime_ns) for p in dependencies}
    signature=digest(dependencies,
                     salt=repr(prof)+'-encoder-1')[:20]
    folder=args.cache.resolve()/profile/signature
    jobs=list(chunks(first,stop,shots,prof.fps))
    if args.action=='status':
        print(json.dumps(render_status(folder,jobs,prof,dst),indent=2,ensure_ascii=False))
        return
    # Immutable, validated segments can be packed into an excerpt while a
    # longer render continues in a different interval.
    with (nullcontext() if args.action=='pack' else job_lock(folder/'job.lock')):
        if args.action in ('render','preview'):
            from scene_versions import SET_ASSETS,identities,reuse
            scoped={name for group in SET_ASSETS.values() for name in group}
            common=[p for p in dependencies[2:] if p.name not in scoped]
            reusable=identities(BLEND,digest(common,salt=repr(prof)+'-encoder-1'))
            reuse(folder,reusable)
        check=scene_checks(OUTPUT)
        if args.action in ('render','preview'):
            for i in inspection_frames:
                if any(snapshot[p]!=(p.stat().st_size,p.stat().st_mtime_ns) for p in dependencies):
                    raise RuntimeError('Scene or asset changed during inspection. Restart for a fresh cache identity.')
                job=next(j for j in jobs if j[1]<=i<j[2])
                target=OUTPUT/'inspection'/signature/f'{job[0]}-{i:06d}.png'
                target.parent.mkdir(parents=True,exist_ok=True)
                if inspection_complete(target,prof.eye):
                    continue
                temp=target.with_suffix(f'.{os.getpid()}.partial.png')
                save_json(folder/'progress.json',{'scene':signature,'profile':profile,'inspection_frame':i,'inspection_second':i/prof.fps,
                          'master_frames':stop-first,'segments_in_run':len(jobs),'output':str(dst)})
                encoded=piece_path(folder,job)
                if checked_piece(encoded,prof,job[2]-job[1]):
                    run(find_tool('ffmpeg'),'-loglevel','error','-y','-i',encoded,'-vf',
                        f'select=eq(n\\,{i-job[1]})','-frames:v','1',temp)
                else:
                    frame_dir=render_frame_range(folder,prof,job,i,i+1)
                    if prof.proof:
                        shutil.copyfile(frame_dir/target.name,temp)
                    else:
                        py,ocio=blender_python()
                        run(py,ROOT/'encode_frames.py','--shot',job[0],'--frames',frame_dir,'--output',temp,
                            '--first',i,'--stop',i+1,'--fps',prof.fps,'--eye',prof.eye,'--ocio',ocio,
                            '--ffmpeg',find_tool('ffmpeg'),'--still')
                if not inspection_complete(temp,prof.eye):
                    raise ValueError(f'Incomplete native stereo inspection image {temp}')
                temp.replace(target)
            sequence=sorted(jobs,key=lambda j:j[0]!=args.priority) if args.priority else jobs
            for n,job in enumerate(sequence):
                if any(snapshot[p]!=(p.stat().st_size,p.stat().st_mtime_ns) for p in dependencies):
                    raise RuntimeError('Scene or asset changed during rendering. Restart for a fresh cache identity.')
                save_json(folder/'progress.json',{'scene':signature,'profile':profile,'current':job,
                          'completed_segments_in_run':n,'segments_in_run':len(jobs),'output':str(dst)})
                render_piece(folder,prof,job)
        with job_lock(folder/f'pack-{first:06d}-{stop:06d}.lock',wait=True):
            result=pack(folder,jobs,prof,first,stop,dst,check)
            if not prof.proof:
                run(blender_python()[0],ROOT/'quality.py',result,find_tool('ffmpeg'),prof.fps,first,stop-first,
                    result.with_suffix('.frames.json'),'--ffprobe',find_tool('ffprobe'))
        if args.action!='pack':
            save_json(folder/'progress.json',{'scene':signature,'profile':profile,'frames':stop-first,'output':str(result)})
        print('Verified',result,flush=True)


if __name__=='__main__':
    main()
