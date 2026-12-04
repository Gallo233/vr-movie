"""Fetch two official OpenVDB levels from WDAS without unpacking a 3 GB archive."""
from pathlib import Path
import hashlib
import struct
from urllib.request import Request,urlopen
import zlib


ASSETS=Path(__file__).resolve().parent/'assets'
URL='https://assets.disneyanimation.com/wdas_cloud.zip'
FILES={'quarter':(2921144661,46539332,68366243),'half':(2553031298,361398215,491820521)}
CHECKSUM={'quarter':'279efd7566f4f8f3d05a1cb4529b7e903d64a6b4e91c2edce5824b9b5c9f722a',
          'half':'2e309dee0e0bef7d0c096b72174e3c593ed6cc400c3d3fec47e47878668bcc5f'}


def fetch(level):
    start,packed,raw=FILES[level]
    dest=ASSETS/f'cloud-{level}.vdb'
    if dest.is_file() and dest.stat().st_size==raw:
        with dest.open('rb') as existing:
            if hashlib.file_digest(existing,'sha256').hexdigest()==CHECKSUM[level]:
                return dest
    def request_range(a,b):
        response=urlopen(Request(URL,headers={'Range':f'bytes={a}-{b}','User-Agent':'VR180-Film/1.0'}),timeout=60)
        if response.status!=206 or not response.headers.get('Content-Range','').startswith(f'bytes {a}-{b}/'):
            response.close()
            raise ValueError('The WDAS server did not return the requested byte range')
        return response
    with request_range(start,start+511) as response:
        header=response.read()
    signature,_,_,method,_,_,crc,compressed,size,nlen,xlen=struct.unpack('<I5H3I2H',header[:30])
    if (signature,method,compressed,size)!=(0x04034b50,8,packed,raw):
        raise ValueError('WDAS archive manifest changed')
    name=header[30:30+nlen].decode()
    if name!=f'wdas_cloud/wdas_cloud_{level}.vdb':
        raise ValueError(name)
    position=start+30+nlen+xlen
    tmp=dest.with_suffix('.partial.vdb')
    decoder=zlib.decompressobj(-15)
    checksum=0
    with tmp.open('wb') as f:
        while position<start+30+nlen+xlen+packed:
            end=min(position+8*1024*1024,start+30+nlen+xlen+packed)-1
            for attempt in range(3):
                try:
                    with request_range(position,end) as response:
                        block=response.read()
                    if len(block)!=end-position+1:
                        raise OSError('Incomplete volume archive response')
                    break
                except OSError:
                    if attempt==2:
                        raise
            data=decoder.decompress(block)
            checksum=zlib.crc32(data,checksum)
            f.write(data)
            position=end+1
        tail=decoder.flush()
        f.write(tail)
        checksum=zlib.crc32(tail,checksum)
    if not decoder.eof or tmp.stat().st_size!=raw or checksum!=crc:
        raise ValueError('Cloud grid integrity check failed')
    with tmp.open('rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=CHECKSUM[level]:
            raise ValueError('Unexpected OpenVDB contents')
    tmp.replace(dest)
    print(dest.name,raw,CHECKSUM[level],flush=True)
    return dest


if __name__=='__main__':
    for name in FILES:
        fetch(name)
