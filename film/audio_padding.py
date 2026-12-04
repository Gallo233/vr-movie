"""Preserve AAC encoder end padding when passing PCM-derived tracks to MKVToolNix."""
from io import BytesIO
import struct
import zlib


INFO,TRACKS,CLUSTER=0x1549A966,0x1654AE6B,0x1F43B675
SEGMENT=0x18538067


def integer(reader,size=False):
    first=reader.read(1)
    if not first or first==b'\0':
        raise ValueError('Invalid EBML variable integer')
    width=9-first[0].bit_length()
    rest=reader.read(width-1)
    if len(rest)!=width-1:
        raise ValueError('Truncated EBML integer')
    value=int.from_bytes(first+rest,'big')
    if size:
        value^=1<<(7*width)
        if value==(1<<(7*width))-1:
            return None
    return value


def children(reader,start,end):
    pos=start
    while pos<end:
        reader.seek(pos)
        key=integer(reader)
        size=integer(reader,True)
        payload=reader.tell()
        stop=end if size is None else payload+size
        if stop>end:
            raise ValueError('EBML element exceeds parent')
        yield key,pos,payload,stop
        pos=stop


def element(key,data):
    width=max(1,((len(data)+1).bit_length()+6)//7)
    size=(len(data)|(1<<(7*width))).to_bytes(width,'big')
    return key.to_bytes((key.bit_length()+7)//8,'big')+size+data


def trim_aac(source,target,samples):
    # The FFmpeg intermediate is audio-only. Rebuild its last AAC block
    # with Matroska DiscardPadding; mkvmerge will create the final seek index.
    data=source.read_bytes()
    r=BytesIO(data)
    roots=list(children(r,0,len(data)))
    _,seg_start,seg_base,seg_end=next(e for e in roots if e[0]==SEGMENT)
    top=list(children(r,seg_base,seg_end))
    tracks=next(e for e in top if e[0]==TRACKS)
    aac=None
    for key,_,a,b in children(r,*tracks[2:]):
        if key!=0xAE:
            continue
        entries={k:data[c:d] for k,_,c,d in children(r,a,b)}
        if entries.get(0x86)==b'A_AAC':
            aac=int.from_bytes(entries[0xD7],'big')
    if aac is None:
        raise ValueError('Expected an AAC-LC fallback track')
    padding=(-samples)%1024
    if not padding:
        target.write_bytes(data)
        return
    delay_ns=round(padding*1000000000/48000)
    tail=element(0x75A2,delay_ns.to_bytes(max(1,(delay_ns.bit_length()+8)//8),'big',signed=True))
    replaced=None
    for key,cluster,base,end in reversed(top):
        if key!=CLUSTER:
            continue
        blocks=list(children(r,base,end))
        for block_key,start,a,b in reversed(blocks):
            if block_key not in (0xA0,0xA3):
                continue
            members=list(children(r,a,b)) if block_key==0xA0 else []
            payload=next(e[2] for e in members if e[0]==0xA1) if members else a
            r.seek(payload)
            if integer(r,True)!=aac:
                continue
            if members:
                group=b''.join(data[c:d] for k,c,_,d in members if k not in (0xBF,0x75A2))
            else:
                flag=r.tell()-payload+2
                packet=bytearray(data[a:b])
                packet[flag]&=0x7E
                group=element(0xA1,packet)
            updated=element(0xA0,group+tail)
            body=b''.join(updated if c==start else data[c:d] for k,c,_,d in blocks if k!=0xBF)
            replaced=(cluster,element(CLUSTER,body))
            break
        if replaced:
            break
    if replaced is None:
        raise ValueError('Could not identify the last AAC packet')
    with target.open('wb') as out:
        out.write(data[:seg_start])
        out.write(bytes.fromhex('1853806701ffffffffffffff'))
        for key,start,_,end in top:
            if key in (INFO,TRACKS,CLUSTER):
                out.write(replaced[1] if start==replaced[0] else data[start:end])


def set_picture_duration(path,seconds):
    # MKVToolNix counts the AAC priming packet in Segment Duration, even
    # when both playable audio streams end on the final picture sample.
    # The fixed-size Info field can be corrected without moving any block.
    with path.open('r+b') as f:
        end=f.seek(0,2)
        segment=next(v for v in children(f,0,end) if v[0]==SEGMENT)
        info=next(v for v in children(f,*segment[2:]) if v[0]==INFO)
        tags=list(children(f,*info[2:]))
        fields={key:(a,b) for key,_,a,b in tags}
        a,b=fields[0x2AD7B1]
        f.seek(a)
        scale=int.from_bytes(f.read(b-a),'big')
        a,b=fields[0x4489]
        f.seek(a)
        f.write(struct.pack({4:'>f',8:'>d'}[b-a],float(seconds)*1e9/scale))
        if 0xBF in fields:
            checksum=0
            for key,start,_,end in tags:
                if key!=0xBF:
                    f.seek(start)
                    checksum=zlib.crc32(f.read(end-start),checksum)
            f.seek(fields[0xBF][0])
            f.write(struct.pack('<I',checksum))
