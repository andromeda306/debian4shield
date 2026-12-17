"""Reconstruct GPT in sparse regular files, never a physical disk."""
import copy,struct,subprocess,sys,tempfile,unittest,zlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from shield_build.gpt_repair import header,make_header,plan

class GptRepairTests(unittest.TestCase):
    def fixture(self):
        self.disk_bytes=1024**3;last=self.disk_bytes//512-1
        template=bytearray(512);template[:8]=b'EFI PART';struct.pack_into('<II',template,8,0x10000,92);template[56:72]=bytes(range(16))
        empty=bytes(16384);primary=make_header(template,1,last,2,last-33,empty);backup=make_header(template,last,1,last-32,last-33,empty)
        mbr=bytearray(512);mbr[510:]=b'\x55\xaa';mbr[450]=0xee
        prefix=bytes(mbr)+primary+empty+bytes(65536-17408)
        entry=bytearray(16384);entry[:16]=bytes.fromhex('45b021b9f01dc341af444c6f280d3fae');entry[16:32]=bytes(range(16));struct.pack_into('<QQ',entry,32,2048,34815);entry[56:76]='darcy-root'.encode('utf-16le')
        source_header=make_header(template,1,65535,2,65502,entry)
        image=bytes(mbr)+source_header+entry+bytes(65536-17408)
        root=bytearray(65536);root[1080:1082]=b'\x53\xef'
        return [self.disk_bytes,prefix,backup,empty,empty,image,bytes(root),bytes(root)]

    def test_restored_both_tables_pass_independent_sfdisk_and_preserve_root_and_mbr(self):
        values=self.fixture();record,ranges=plan(*values)
        self.assertEqual(record['total_write_bytes'],33792)
        with tempfile.TemporaryDirectory() as temp:
            disk=Path(temp)/'disk.img'
            with disk.open('wb') as f:f.truncate(self.disk_bytes)
            with disk.open('r+b') as f:
                f.write(values[1]);f.seek(self.disk_bytes-512);f.write(values[2]);f.seek(record['root_offset']);f.write(values[6])
                f.seek(record['root_offset']+record['root_bytes']-16);f.write(b'R'*16)
                for _,offset,before,after in ranges:
                    f.seek(offset);self.assertEqual(f.read(len(before)),before);f.seek(offset);f.write(after)
                f.seek(0);self.assertEqual(f.read(512),values[1][:512]);f.seek(record['root_offset']);self.assertEqual(f.read(65536),values[6]);f.seek(record['root_offset']+record['root_bytes']-16);self.assertEqual(f.read(16),b'R'*16)
            check=subprocess.run(['sfdisk','--verify',str(disk)],capture_output=True,text=True)
            self.assertEqual(check.returncode,0,check.stdout+check.stderr)
            self.assertEqual(header(ranges[-1][3])['alternate'],self.disk_bytes//512-1)

    def test_refuses_changed_root_nonempty_table_bad_crc_and_wrong_geometry(self):
        for kind in ('root','nonempty','crc','geometry'):
            with self.subTest(kind=kind):
                values=self.fixture()
                if kind=='root':values[6]=b'X'+values[6][1:]
                elif kind=='nonempty':values[3]=b'X'+values[3][1:]
                elif kind=='crc':values[2]=b'BAD PART'+values[2][8:]
                else:values[0]+=512
                with self.assertRaises(ValueError):plan(*values)
