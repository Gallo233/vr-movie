"""Original score and object-following sound design. Run with Blender's bundled Python."""
from pathlib import Path
import argparse
import json
import math
import wave

import numpy as np


ROOT=Path(__file__).resolve().parent
SPEC=json.loads((ROOT/'timeline.json').read_text(encoding='utf-8'))
RATE=48000
TAU=math.tau


def smooth(x):
    x=np.clip(x,0,1)
    return x*x*(3-2*x)


def gate(t,start,end,attack=2,release=2):
    return smooth((t-start)/attack)*smooth((end-t)/release)


def score(t):
    stereo=np.zeros((len(t),2))
    for idx,shot in enumerate(SPEC['shots']):
        a,b=shot['start'],shot['end']
        if t[-1]<a-2 or t[0]>b+2:
            continue
        f0=shot['chord'][0]
        env=gate(t,a-1.5,b+1.5,3,3)
        for i,f in enumerate(shot['chord']):
            phase=TAU*f*t
            # Principal, flute and celeste ranks, with independent slow beating.
            breath=0.84+0.16*np.sin(TAU*t*(0.037+i*0.009)+i)
            signal=(np.sin(phase)+0.30*np.sin(2*phase+0.21)+0.14*np.sin(3*phase-0.17)
                    +0.052*np.sin(5*phase+0.6)+0.17*np.sin(phase*1.0013+i))
            signal*=env*breath*(0.049 if i<2 else 0.035)
            pan=(-0.40,0.33,-0.23,0.45)[i]
            stereo[:,0]+=signal*math.sqrt((1-pan)/2)
            stereo[:,1]+=signal*math.sqrt((1+pan)/2)
        pedal=0.075*env*np.sin(TAU*f0*0.5*t)*(0.72+0.28*np.sin(t*0.21+idx))
        stereo+=pedal[:,None]
        # Sparse answering notes; three short reflections follow each strike.
        for j,offset in enumerate((3.2,8.7,15.0,23.5,30.6)):
            if a+offset>=b-1.4:
                continue
            f=shot['chord'][(j+idx)%4]*(2 if j%3 else 3)
            for delay,gain,pan in ((0,0.041,-0.18),(0.18,0.012,0.42),(0.37,0.006,-0.5)):
                age=t-(a+offset+delay)
                if age[-1]<0 or age[0]>9:
                    continue
                e=gate(age,0,9,0.025,2)*np.exp(-np.maximum(age,0)/1.8)
                strike=gain*e*(np.sin(TAU*f*age)+0.26*np.sin(TAU*2.01*f*age))
                stereo[:,0]+=strike*(1-pan)
                stereo[:,1]+=strike*(1+pan)
    return stereo


def map_source(t,keys):
    k=np.asarray(keys)
    dirs=np.stack([np.interp(t,k[:,0],k[:,i]) for i in range(1,4)],axis=1)
    return dirs/np.maximum(1e-9,np.linalg.norm(dirs,axis=1))[:,None]


def encode_source(tbe,stereo,sig,dirs):
    # Camera-relative axes in AmBiX are front, left, up. Convert SN3D second
    # order to the eight TBE components. Fixed stereo is appended separately.
    x,y,z=dirs.T
    c=0.488603; h=0.630783; k=math.sqrt(3)
    harmonics=(c,-c*y,c*x,c*z,-h*k*0.5*(x*x-y*y),-h*k*x*y,-h*k*y*z,h*k*z*x)
    for i,weight in enumerate(harmonics):
        tbe[:,i]+=sig*weight
    stereo[:,0]+=sig*np.sqrt(np.clip((1+y)*0.5,0,1))
    stereo[:,1]+=sig*np.sqrt(np.clip((1-y)*0.5,0,1))


def mechanical(t,name):
    if name=='courier':
        carrier=np.sin(TAU*81*t+0.19*np.sin(TAU*1.4*t))+0.36*np.sin(TAU*163.4*t)
        return 0.048*gate(t,2,71,6,5)*carrier*(0.56+0.44*np.exp(-((t-37)/7.1)**2))
    if name=='lift':
        a=t-72
        whine=np.sin(TAU*137*a+0.62*np.sin(TAU*17*a))+0.38*np.sin(TAU*281*a)
        teeth=(np.maximum(0,np.cos(TAU*2.12*a))**11)*np.sin(TAU*482*a)
        return gate(t,72,90,2.3,2.7)*(0.057*whine+0.033*teeth)
    if name=='engine':
        a=t-72
        bed=np.sin(TAU*36.7*a+0.9*np.sin(a*1.1))+0.57*np.sin(TAU*57.1*a)+0.23*np.sin(TAU*114.3*a)
        return 0.078*gate(t,72,91.3,5.0,3.0)*bed
    if name=='disk':
        bank=np.sin(TAU*39.0*t)+0.21*np.sin(TAU*79.4*t+0.75*np.sin(t))
        return 0.056*gate(t,126,162,7,5)*bank*(0.70+0.3*np.sin(t*0.63))
    return 0.052*gate(t,162,197.7,9,6)*(np.sin(TAU*69.30*t)+0.28*np.sin(TAU*139.1*t))


def pcm24(values):
    data=np.rint(np.clip(values,-1,1)*8388607).astype('<i4')
    return data.view('u1').reshape(-1,4)[:,:3].tobytes()


def generate(out,position_path):
    out.mkdir(parents=True,exist_ok=True)
    coords=json.loads(position_path.read_text(encoding='utf-8'))
    destinations=[out/'score-tbe.wav',out/'score-stereo.wav']
    temporary=[f.with_suffix('.partial.wav') for f in destinations]
    peak=0.0
    with wave.open(str(temporary[0]),'wb') as spatial, wave.open(str(temporary[1]),'wb') as regular:
        for writer,n in ((spatial,10),(regular,2)):
            writer.setparams((n,3,RATE,0,'NONE','not compressed'))
        length=SPEC['shots'][-1]['end']
        for sec in range(length):
            t=sec+np.arange(RATE)/RATE
            music=score(t)
            stereo=music.copy()
            tbe=np.zeros((RATE,10))
            tbe[:,8:]=music
            for name,keys in coords.items():
                if t[-1]<keys[0][0]-0.5 or t[0]>keys[-1][0]+1.4:
                    continue
                encode_source(tbe,stereo,mechanical(t,name),map_source(t,keys))
            envelope=(1.60*gate(t,0,length,1.9,4.5))[:,None]
            tbe*=envelope
            stereo*=envelope
            peak=max(peak,float(np.max(np.abs(tbe))),float(np.max(np.abs(stereo))))
            spatial.writeframesraw(pcm24(tbe))
            regular.writeframesraw(pcm24(stereo))
    if peak>=0.98:
        raise ValueError(f'Mix needs more headroom ({peak:.3f})')
    for src,dst in zip(temporary,destinations):
        src.replace(dst)
    print(f'Original score, 198 s at 48000 Hz. Peak {20*math.log10(peak):.1f} dBFS.')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--out',required=True,type=Path)
    p.add_argument('--positions',required=True,type=Path)
    args=p.parse_args()
    generate(args.out,args.positions)
