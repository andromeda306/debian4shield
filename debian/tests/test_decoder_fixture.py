import json,shutil,subprocess,tempfile,unittest
from pathlib import Path
from shield_build.decoder_fixture import review
ROOT=Path(__file__).resolve().parents[2]
class DecoderFixtureTests(unittest.TestCase):
    def metadata(self):
        return dict(streams=[dict(codec_name='mpeg2video',pix_fmt='yuv420p',field_order='progressive',width=716,height=236,nb_read_packets='8',nb_read_frames='8')],frames=[dict(width=716,height=236,interlaced_frame=0,repeat_pict=0,pict_type='I' if i==0 else 'P',key_frame=1 if i==0 else 0) for i in range(8)])
    def test_packet_frame_and_capture_budget(self):
        info=review(self.metadata())
        self.assertEqual(info['packets'],8)
        self.assertEqual(info['raw_bytes'],2027712)
        self.assertEqual(info['expected_macroblocks'],675)
    def test_rejects_unbounded_or_unsupported_metadata(self):
        for frames in (0,17,8.5,True,None):
            with self.assertRaises(ValueError):review(self.metadata(),frames)
        for field,value in [('nb_read_packets','13'),('nb_read_frames','13'),('nb_read_frames',None),('nb_read_packets',8.9),('codec_name','hevc'),('pix_fmt','yuv422p'),('field_order','tt'),('width',717),('height',4096)]:
            info=self.metadata();info['streams'][0][field]=value
            with self.assertRaises(ValueError):review(info)
        for field,value in [('interlaced_frame',1),('repeat_pict',1),('width',718),('pict_type','?'),('key_frame',0)]:
            info=self.metadata();info['frames'][0][field]=value
            with self.assertRaises(ValueError):review(info)
        info=self.metadata();info['streams'][0].update(width=1024,height=1024)
        for f in info['frames']:f.update(width=1024,height=1024)
        with self.assertRaises(ValueError):review(info)
    def test_real_qemu_preparation_has_exact_whole_input_count(self):
        source=ROOT/'build/decoder-research/fate-source-review-20261114/matrixbench_mpeg2.lq1.mpg'
        stage=ROOT/'build/remediated-20261113/stage'
        if not source.is_file() or not (stage/'usr/lib/jellyfin-ffmpeg/ffprobe').is_file() or not shutil.which('qemu-aarch64'):
            self.skipTest('Optional staged ARM64 CPU tools and reviewed sample unavailable')
        with tempfile.TemporaryDirectory(dir=ROOT/'build') as directory:
            output=Path(directory)/'fixture'
            run=subprocess.run(['python3',str(ROOT/'debian/prepare-decoder-fixture.py'),str(source),str(output),'--rootfs',str(stage)],capture_output=True,text=True,timeout=60)
            self.assertEqual(run.returncode,0,run.stderr)
            receipt=json.loads((output/'FIXTURE.json').read_text())
            self.assertEqual(receipt['packets'],8);self.assertEqual(receipt['frames'],8)
            self.assertEqual((output/'cpu.nv12').stat().st_size,2027712)
            self.assertFalse(receipt['hardware_tested'])
