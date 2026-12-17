"""Actual ARM64 FFmpeg filter graph with mocked VAAPI; never uses physical GPUs."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
ROOT=Path(__file__).resolve().parents[2]
WORK=ROOT/'build/vic-research/ffmpeg-20261116/candidate-final'
STAGE=ROOT/'build/vic-research/image/stage'
LIBS=STAGE/'usr/lib/jellyfin-ffmpeg/lib'
DRM=ROOT/'build/gpu-arm64-sysroot/root/usr/lib/aarch64-linux-gnu'
def qemu(binary):
    return ['qemu-aarch64','-L',str(STAGE),'-E','LD_LIBRARY_PATH='+str(LIBS)+':'+str(STAGE/'usr/lib/aarch64-linux-gnu'),str(binary)]
@unittest.skipUnless((WORK/'build/libavfilter/libavfilter.a').exists() and shutil.which('qemu-aarch64') and shutil.which('aarch64-linux-gnu-gcc'),'build isolated FFmpeg candidate first')
class FFmpegVicFilterTests(unittest.TestCase):
    def test_actual_filter_graph_copy_metadata_rejections_and_cleanup(self):
        self.assertEqual((WORK/'source/libavfilter/vf_scale_shield.c').read_bytes(),(ROOT/'debian/ffmpeg/vf_scale_shield.c').read_bytes())
        with tempfile.TemporaryDirectory() as tmp:
            exe=Path(tmp)/'check'
            cmd=['aarch64-linux-gnu-gcc','-std=c11','-O2','-D_POSIX_C_SOURCE=200809L',
                 '-I'+str(WORK/'build'),'-I'+str(WORK/'source'),'-I'+str(ROOT/'build/decoder-research/sysroot/root/usr/include'),
                 str(ROOT/'debian/ffmpeg/scale-shield-api-check.c'),'-o',str(exe)]
            cmd+=['-L'+str(WORK/'build'/x) for x in ('libavfilter','libswscale','libavutil')]
            cmd+=['-L'+str(LIBS),'-L'+str(DRM),'-lavfilter','-lswscale','-lavutil','-lva-drm','-lva','-ldrm','-lm','-pthread']
            subprocess.run(cmd,check=True,capture_output=True)
            subprocess.run(qemu(exe),check=True,capture_output=True,timeout=20)
    def test_actual_cli_filter_and_software_h264_encoder(self):
        ff=WORK/'build/ffmpeg'
        r=subprocess.run(qemu(ff)+['-hide_banner','-filters'],capture_output=True,text=True,check=True)
        self.assertIn('scale_shield',r.stdout)
        r=subprocess.run(qemu(ff)+['-nostdin','-hide_banner','-f','lavfi','-i','color=c=black:s=128x72:r=24','-frames:v','2','-threads','1','-filter_threads','1','-c:v','libx264','-preset','ultrafast','-f','null','-'],capture_output=True,text=True,timeout=20)
        self.assertEqual(r.returncode,0,r.stderr[-3000:])
        self.assertIn('frame I:',r.stderr)

    def test_ssh_harness_requires_explicit_hardware_opt_in(self):
        import sys
        args=[sys.executable,str(ROOT/'debian/test-ffmpeg-vic-ssh.py')]
        for key in ('host','identity','known-hosts','ffmpeg','driver','clip','output'):
            args+=['--'+key,'unused']
        r=subprocess.run(args,capture_output=True,text=True)
        self.assertEqual(r.returncode,2)
        self.assertIn('Hardware access requires --run-on-shield',r.stderr)
