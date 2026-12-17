"""Plan a four-range GPT reconstruction from verified image and captured sectors.

Pure regular-file preparation: never opens or writes a physical device.
"""
import hashlib,struct,zlib
SECTOR=512
ARRAY_BYTES=16384

def sha(data):return hashlib.sha256(data).hexdigest()
def header(data):
    if len(data)!=512 or data[:8]!=b'EFI PART':raise ValueError('Invalid GPT signature')
    size=struct.unpack_from('<I',data,12)[0]
    if not 92<=size<=512:raise ValueError('Invalid header size')
    clean=bytearray(data);expected=struct.unpack_from('<I',clean,16)[0];clean[16:20]=bytes(4)
    if zlib.crc32(clean[:size])!=expected:raise ValueError('Invalid header CRC')
    return dict(current=struct.unpack_from('<Q',data,24)[0],alternate=struct.unpack_from('<Q',data,32)[0],first=struct.unpack_from('<Q',data,40)[0],last=struct.unpack_from('<Q',data,48)[0],guid=data[56:72],entries=struct.unpack_from('<Q',data,72)[0],count=struct.unpack_from('<I',data,80)[0],size=struct.unpack_from('<I',data,84)[0],array_crc=struct.unpack_from('<I',data,88)[0])

def make_header(template,current,alternate,entries,last_usable,array):
    data=bytearray(template);struct.pack_into('<QQQQ',data,24,current,alternate,34,last_usable)
    struct.pack_into('<QIII',data,72,entries,128,128,zlib.crc32(array));data[16:20]=bytes(4)
    struct.pack_into('<I',data,16,zlib.crc32(data[:struct.unpack_from('<I',data,12)[0]]))
    header(data)
    return bytes(data)

def plan(disk_bytes,current_prefix,current_backup,current_entries,backup_entries,image_prefix,root_prefix,image_root_prefix):
    if disk_bytes%512 or disk_bytes<8*1024**2:raise ValueError('Unsupported disk geometry')
    last=disk_bytes//512-1
    if len(current_prefix)!=65536 or len(image_prefix)!=65536:raise ValueError('Expected captured prefixes')
    primary=current_prefix[512:1024];a=header(primary);b=header(current_backup);source=header(image_prefix[512:1024])
    if a['current']!=1 or a['alternate']!=last or a['entries']!=2 or b['current']!=last or b['alternate']!=1 or b['entries']!=last-32 or a['guid']!=b['guid']:raise ValueError('Unsupported current GPT layout')
    for record,array in ((a,current_entries),(b,backup_entries)):
        if record['count']!=128 or record['size']!=128 or len(array)!=ARRAY_BYTES or any(array) or zlib.crc32(array)!=record['array_crc']:raise ValueError('Repair only accepts verified empty GPT arrays')
    if source['entries']!=2 or source['count']!=128 or source['size']!=128:raise ValueError('Unexpected image table')
    array=image_prefix[1024:17408]
    if zlib.crc32(array)!=source['array_crc'] or not any(array[:16]) or any(array[128:]):raise ValueError('Exactly one verified image partition required')
    start,end=struct.unpack_from('<QQ',array,32)
    if start!=2048 or end<=start or end>=last-33 or array[56:128].decode('utf-16le').rstrip('\0')!='darcy-root':raise ValueError('Unexpected root geometry')
    if len(root_prefix)!=65536 or root_prefix!=image_root_prefix or root_prefix[1080:1082]!=b'\x53\xef':raise ValueError('Root prefix differs from image')
    # MBR is preserved. Refuse a layout without a protective partition.
    if current_prefix[510:512]!=b'\x55\xaa' or not any(current_prefix[446+i*16+4]==0xee for i in range(4)):raise ValueError('Protective MBR required')
    new_primary=make_header(primary,1,last,2,last-33,array)
    new_backup=make_header(primary,last,1,last-32,last-33,array)
    ranges=[('backup-entries.bin',(last-32)*512,backup_entries,array),('backup-header.bin',last*512,current_backup,new_backup),('primary-entries.bin',1024,current_entries,array),('primary-header.bin',512,primary,new_primary)]
    for _,offset,before,after in ranges:
        if len(before)!=len(after) or not (offset+len(after)<=start*512 or offset>(end+1)*512):raise ValueError('GPT write overlaps root')
    return dict(root_offset=start*512,root_bytes=(end-start+1)*512,root_prefix_sha256=sha(root_prefix),disk_bytes=disk_bytes,total_write_bytes=sum(len(r[3]) for r in ranges)),ranges
