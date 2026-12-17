"""Complete local Main8 build/translation/command chain and hardware opt-in barrier."""
import contextlib,io,json,runpy,shutil,subprocess,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]
class HevcBringupTests(unittest.TestCase):
 def test_live_harness_refuses_implicit_hardware_access(self):
  argv=['test-hevc-one-frame-ssh.py']
  for key in ('host','identity','known-hosts','build','reference','output'):argv+=['--'+key,'unused']
  with patch.object(sys,'argv',argv),patch('subprocess.run',side_effect=AssertionError('No implicit SSH')),contextlib.redirect_stderr(io.StringIO()) as error:
   with self.assertRaises(SystemExit) as raised:runpy.run_path(str(ROOT/'debian/test-hevc-one-frame-ssh.py'),run_name='__main__')
  self.assertEqual(raised.exception.code,2);self.assertIn('requires --run-on-shield',error.getvalue())
 @unittest.skipUnless(shutil.which('qemu-aarch64') and shutil.which('aarch64-linux-gnu-g++'),'ARM64 tools required')
 def test_real_4k_picture_buffers_and_vic_build(self):
  fixtures=ROOT/'build/hevc-priority-20261117/fixtures-4k-idr'
  base=ROOT/'build/hevc-priority-20261117'
  if not (fixtures/'FIXTURES.json').exists():self.skipTest('Reviewed 4K fixture unavailable')
  with tempfile.TemporaryDirectory(dir=ROOT/'build') as tmp:
   out=Path(tmp)
   commands=[
    ['prepare-hevc-picture.py','--four-k','--fixture',str(fixtures/'first-main8.hevc'),'--sysroot',str(ROOT/'build/vic-research/image/stage'),'--output',str(out/'syntax')],
    ['build-hevc-4k.py','--parent',str(base/'one-frame-hevc-status-fixed'),'--base-picture',str(base/'picture-check-192/arm64.bin'),'--base-syntax',str(base/'picture-input-192'),'--syntax',str(out/'syntax'),'--output',str(out/'binary')],
    ['check-hevc-command.py','--four-k','--build',str(out/'binary'),'--output',str(out/'commands')],
    ['build-hevc-vic-frame.py','--parent',str(out/'binary'),'--output',str(out/'vic')],
   ]
   for command in commands:subprocess.run(['python3',str(ROOT/'debian'/command[0])]+command[1:],check=True,capture_output=True,timeout=120)
   receipt=json.loads((out/'binary/BUILD.json').read_text())
   self.assertEqual(receipt['workspace']['total_bytes'],18411520)
   self.assertFalse(receipt['hardware_jobs'])
   commands=json.loads((out/'commands/COMMAND.json').read_text())
   self.assertEqual(len(commands['rows']),10)
 @unittest.skipUnless(shutil.which('qemu-aarch64') and shutil.which('aarch64-linux-gnu-g++'),'ARM64 tools required')
 def test_real_fixture_translation_build_and_mock_faults(self):
  stage=ROOT/'build/vic-research/image/stage'
  if not (stage/'usr/lib/jellyfin-ffmpeg/ffmpeg').exists():self.skipTest('Reviewed sysroot unavailable')
  with tempfile.TemporaryDirectory(dir=ROOT/'build') as tmp:
   p=Path(tmp)
   commands=[['prepare-hevc-fixtures.py','--sysroot',str(stage),'--size','192',str(p/'fixtures')],['prepare-hevc-picture.py','--fixture',str(p/'fixtures/first-main8.hevc'),'--sysroot',str(stage),'--output',str(p/'syntax')],['check-hevc-picture.py','--input',str(p/'syntax'),'--output',str(p/'picture')],['build-hevc-one-frame.py','--picture',str(p/'picture'),'--syntax',str(p/'syntax'),'--output',str(p/'binary')],['check-hevc-command.py','--build',str(p/'binary'),'--output',str(p/'commands')]]
   for command in commands:subprocess.run(['python3',str(ROOT/'debian'/command[0])]+command[1:],check=True,capture_output=True,timeout=120)
   reference_commands=[
    ['prepare-hevc-ip.py','--fixtures',str(p/'fixtures'),'--picture',str(p/'picture'),'--sysroot',str(stage),'--output',str(p/'ip')],
    ['build-hevc-first-ip.py','--parent',str(p/'binary'),'--plan',str(p/'ip'),'--output',str(p/'ip-binary')],
    ['check-hevc-command.py','--first-ip','--build',str(p/'ip-binary'),'--output',str(p/'ip-command')],
    ['prepare-hevc-reference-sequence.py','--ip-plan',str(p/'ip'),'--base-picture',str(p/'picture/arm64.bin'),'--output',str(p/'sequence')],
    ['build-hevc-reference-sequence.py','--parent',str(p/'ip-binary'),'--plan',str(p/'sequence'),'--output',str(p/'sequence-binary')],
    ['check-hevc-command.py','--reference-sequence','--build',str(p/'sequence-binary'),'--output',str(p/'sequence-command')],
   ]
   for command in reference_commands:subprocess.run(['python3',str(ROOT/'debian'/command[0])]+command[1:],check=True,capture_output=True,timeout=120)
   main10_commands=[
    ['prepare-hevc-picture.py','--main10','--fixture',str(p/'fixtures/first-main10.hevc'),'--sysroot',str(stage),'--output',str(p/'main10-syntax')],
    ['prepare-hevc-main10.py','--base-syntax',str(p/'syntax'),'--base-picture',str(p/'picture/arm64.bin'),'--syntax',str(p/'main10-syntax'),'--output',str(p/'main10-plan')],
    ['build-hevc-main10.py','--parent',str(p/'binary'),'--plan',str(p/'main10-plan'),'--output',str(p/'main10-binary')],
    ['check-hevc-command.py','--main10','--build',str(p/'main10-binary'),'--output',str(p/'main10-command')],
   ]
   for command in main10_commands:subprocess.run(['python3',str(ROOT/'debian'/command[0])]+command[1:],check=True,capture_output=True,timeout=120)
   main10=json.loads((p/'main10-plan/MAIN10.json').read_text())
   self.assertEqual((main10['byte_pitch'],main10['firmware_pixel_stride'],main10['output']),(512,256,'P010'))
   sequence=json.loads((p/'sequence/SEQUENCE.json').read_text())
   self.assertEqual(sequence['frames'],8);self.assertFalse(sequence['hardware_jobs'])
   self.assertEqual(sequence['metadata'][2]['reference_slots'],[1,0])
   for index in range(2):
    for kind in ('picture','slice'):self.assertEqual((p/'sequence'/f'{kind}-{index}.bin').read_bytes(),(p/'ip'/f'{kind}-{index}.bin').read_bytes())
   fixture=json.loads((p/'fixtures/FIXTURES.json').read_text());self.assertEqual(fixture['rows'][0]['stream']['width'],192)
   syntax=json.loads((p/'syntax/SYNTAX.json').read_text());self.assertEqual(syntax['firmware_skip_length'],0)
   commands=json.loads((p/'commands/COMMAND.json').read_text());self.assertFalse(commands['hardware_jobs']);self.assertEqual(len(commands['rows']),10)
   # The actual executable must refuse before opening DRM unless opted in.
   run=subprocess.run(['qemu-aarch64','-L','/usr/aarch64-linux-gnu','-E','LD_LIBRARY_PATH='+str(ROOT/'build/gpu-arm64-sysroot/root/usr/lib/aarch64-linux-gnu'),str(p/'binary/hevc-one-frame'),'--run-one-main8'],capture_output=True,text=True,timeout=10)
   self.assertEqual(run.returncode,64);self.assertIn('Explicit one-job opt-in required',run.stderr)
