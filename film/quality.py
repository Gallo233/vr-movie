"""Decode every stereo frame and flag discontinuities for a full-size visual review."""
import argparse
import json
import heapq
from pathlib import Path
import subprocess

import numpy as np

TILE=128
EYE_REGIONS=((0.28,0.39),(0.50,0.51),(0.73,0.64))


def audit_filter(w,h):
    # Crop before scaling or grayscale conversion. Each tile therefore
    # represents native source pixels, including on the 8192-wide master.
    points=[(eye,u,v) for eye in (0,1) for u,v in EYE_REGIONS]
    wide=TILE*len(points)
    feeds=''.join(f'[s{i}]' for i in range(len(points)))
    graph=[f'[0:v:0]split={len(points)+1}[overview]{feeds}',
           f'[overview]scale={w}:{h}:flags=area,format=gray,pad={wide}:{h}:0:0[top]']
    for i,(eye,u,v) in enumerate(points):
        graph.append(f'[s{i}]crop={TILE}:{TILE}:iw*{(eye+u)/2}-{TILE//2}:ih*{v}-{TILE//2},format=gray[t{i}]')
    tiles=''.join(f'[t{i}]' for i in range(len(points)))
    graph.extend([f'{tiles}hstack=inputs={len(points)}[tiles]','[top][tiles]vstack=inputs=2[out]'])
    return ';'.join(graph),wide,h+TILE


def cadence(movie,ffprobe,fps,count):
    command=[str(ffprobe),'-v','error','-select_streams','v:0','-show_packets',
             '-show_entries','packet=pts_time','-of','csv=p=0',str(movie)]
    rows=subprocess.check_output(command,encoding='utf-8').splitlines()
    stamps=np.array([float(row.split(',')[0]) for row in rows if row.strip()])
    if len(stamps)!=count:
        raise ValueError(f'Timestamp count differs from requested frame count: {len(stamps)} / {count}')
    # The native MKV uses a 10 µs timestamp tick. MP4 uses 1/90000.
    error=abs(stamps-stamps[0]-np.arange(count)/fps)
    return float(error.max())


def audio_lengths(movie,ffmpeg):
    lengths={}
    for track,channels in enumerate((10,2)):
        cmd=[str(ffmpeg),'-hide_banner','-loglevel','error','-xerror','-i',str(movie),
             '-map',f'0:a:{track}','-f','s16le','pipe:1']
        with subprocess.Popen(cmd,stdout=subprocess.PIPE) as decoder:
            size=sum(len(block) for block in iter(lambda:decoder.stdout.read(524288),b''))
            if decoder.wait() or size%(channels*2):
                raise ValueError(f'Incomplete audio stream {track}')
        lengths[str(channels)]=size//(channels*2)
    return lengths


def inspect(movie, ffmpeg, fps, start, count, output,ffprobe='ffprobe'):
    w,h=256,128
    filters,wide,tall=audit_filter(w,h)
    command=[str(ffmpeg),'-hide_banner','-loglevel','error','-xerror','-filter_complex_threads','2','-i',str(movie),
             '-filter_complex',filters,'-map','[out]','-an','-sn',
             '-fps_mode','passthrough','-pix_fmt','gray','-f','rawvideo','pipe:1']
    shots=json.loads(Path(__file__).with_name('timeline.json').read_text(encoding='utf-8'))['shots']
    boundaries={t*fps for shot in shots for t in [shot['start'],*shot.get('cuts',[])]}
    dark,flashes,imbalance=[],[],[]
    static=[]
    run_start=None
    previous=None
    previous_tiles=None
    details={s['id']:{'frames':0,'identical_to_previous_within_shot':0,
                      'edge_energy':np.zeros(2*len(EYE_REGIONS)),'largest_changes':[]} for s in shots}
    minimum=255
    maximum=0
    total=0
    binocular={s['id']:{'frames':0,'pixel_identical_at_analysis_size':0,'mean_abs_luma_difference':0.0} for s in shots}
    timestamp_error=cadence(movie,ffprobe,fps,count)
    with subprocess.Popen(command,stdout=subprocess.PIPE) as decode:
        while True:
            pixels=decode.stdout.read(wide*tall)
            if not pixels:
                break
            if len(pixels)!=wide*tall:
                raise ValueError('Truncated decoded frame')
            packed=np.frombuffer(pixels,np.uint8).reshape(tall,wide)
            data=packed[:h,:w]
            tiles=packed[h:].reshape(TILE,-1,TILE).transpose(1,0,2).astype(np.int16)
            left,right=np.hsplit(data,2)
            i=total+start
            name=next(s['id'] for s in shots if s['start']*fps<=i<s['end']*fps)
            detail=details[name]
            detail['frames']+=1
            detail['edge_energy']+=(abs(np.diff(tiles,axis=1)).mean(axis=(1,2))
                                    +abs(np.diff(tiles,axis=2)).mean(axis=(1,2)))*0.5
            if previous_tiles is not None and i not in boundaries:
                changes=abs(tiles-previous_tiles).mean(axis=(1,2))
                region=int(changes.argmax())
                peak=float(changes[region])
                detail['identical_to_previous_within_shot']+=int(peak==0)
                heapq.heappush(detail['largest_changes'],(round(peak,4),i,region))
                if len(detail['largest_changes'])>8:
                    heapq.heappop(detail['largest_changes'])
            previous_tiles=tiles
            metrics=binocular[name]
            metrics['frames']+=1
            metrics['pixel_identical_at_analysis_size']+=int(np.array_equal(left,right))
            metrics['mean_abs_luma_difference']+=float(np.abs(left.astype(np.int16)-right).mean())
            minimum=min(minimum,int(data.min()))
            maximum=max(maximum,int(data.max()))
            if max(left.max(),right.max())<6 or (left.max()<6)!=(right.max()<6):
                dark.append(i)
            if abs(float(left.mean())-float(right.mean()))>12:
                imbalance.append(i)
            if previous is not None:
                delta=float(np.mean(np.abs(data.astype(np.int16)-previous)))
                if i not in boundaries and delta>19:
                    flashes.append([i,round(delta,2)])
                if delta==0 and i not in boundaries:
                    if run_start is None:
                        run_start=i-1
                elif run_start is not None:
                    if i-run_start>=fps:
                        static.append([run_start,i-1])
                    run_start=None
            previous=data.astype(np.int16)
            total+=1
        if decode.wait():
            raise RuntimeError('FFmpeg detected a media decode error')
    if run_start is not None and start+total-run_start>=fps:
        static.append([run_start,start+total-1])
    binocular={k:v for k,v in binocular.items() if v['frames']}
    audio=audio_lengths(movie,ffmpeg)
    expected_audio=round((start+count)*48000/fps)-round(start*48000/fps)
    for metrics in binocular.values():
        metrics['mean_abs_luma_difference']=round(metrics['mean_abs_luma_difference']/metrics['frames'],5)
    native={}
    for name,detail in details.items():
        if detail['frames']:
            native[name]={'frames':detail['frames'],
                          'native_regions_all_identical_to_previous_within_shot':detail['identical_to_previous_within_shot'],
                          'mean_native_luma_edge_by_region':(detail['edge_energy']/detail['frames']).round(4).tolist(),
                          'largest_intra_shot_region_changes':[
                              {'frame':i,'region_index':r,'mean_abs_8bit_luma_change':d}
                              for d,i,r in sorted(detail['largest_changes'],reverse=True)]}
    report={'file':movie.name,'first_frame':start,'expected_frames':count,'decoded_frames':total,
            'fps':fps,'min_luma':minimum,'max_luma':maximum,'dark_frames':dark,
            'left_right_exposure_flags':imbalance,'large_intra_shot_changes':flashes,
            'unchanged_at_thumbnail_resolution':static,'analysis_size':[w,h],
            'native_pixel_checks':{'tile_pixels':[TILE,TILE],'order':'left eye then right eye',
                                   'region_centres_per_eye_from_top_left':EYE_REGIONS,'by_shot':native},
            'maximum_presentation_time_error_seconds':timestamp_error,'binocular_signal_by_shot':binocular,
            'expected_audio_samples_per_channel':expected_audio,'decoded_audio_samples_per_channel':audio}
    tmp=output.with_suffix('.partial.json')
    tmp.write_text(json.dumps(report,indent=2),encoding='utf-8')
    tmp.replace(output)
    if total!=count or dark or imbalance or timestamp_error>0.00012 or any(n!=expected_audio for n in audio.values()):
        raise ValueError(f'Frame audit needs attention: {output}')
    return report


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('movie',type=Path)
    p.add_argument('ffmpeg',type=Path)
    p.add_argument('fps',type=int)
    p.add_argument('first',type=int)
    p.add_argument('frames',type=int)
    p.add_argument('report',type=Path)
    p.add_argument('--ffprobe',default='ffprobe')
    a=p.parse_args()
    inspect(a.movie,a.ffmpeg,a.fps,a.first,a.frames,a.report,a.ffprobe)
