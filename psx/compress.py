"""Fast packing with independent decompression checks for the PS1 dictionary format."""
import ctypes as ct
import struct
from .disc import engine
def decompress(data):
    cap=max(1024,len(data)*10)
    buf=ct.create_string_buffer(cap)
    lib=engine()
    lib.pe_decompress.argtypes=[ct.c_char_p,ct.c_int,ct.c_void_p,ct.c_int]
    lib.pe_decompress.restype=ct.c_int
    size=lib.pe_decompress(bytes(data),len(data),buf,cap)
    if size<0:raise ValueError("Corrupt LZSS stream")
    return bytearray(buf.raw[:size])

def compress(data,verify=True):
    raw=bytes(data)
    cap=len(raw)+(len(raw)+7)//8
    buf=ct.create_string_buffer(cap)
    lib=engine()
    lib.pe_compress.argtypes=[ct.c_char_p,ct.c_int,ct.c_void_p,ct.c_int]
    lib.pe_compress.restype=ct.c_int
    size=lib.pe_compress(raw,len(raw),buf,cap)
    if size<0:raise ValueError("LZSS encoding failed")
    result=buf.raw[:size]
    if verify and decompress(result)!=raw:raise ValueError("LZSS verification failed")
    return struct.pack("<I",size)+result

def unpack(blob):
    size=struct.unpack_from("<I",blob)[0]
    if size+4>len(blob):raise ValueError("Truncated LZSS stream")
    return decompress(blob[4:size+4])
