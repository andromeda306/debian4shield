import subprocess
import tempfile
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]


class PoweroffCandidateTests(unittest.TestCase):
    def test_actual_patched_callback_with_mock_regmap(self):
        source = ROOT/'build/shutdown-research/kernel-candidate/source/drivers/mfd/max77620.c'
        if not source.is_file():
            self.skipTest('Optional poweroff source not prepared')
        text = source.read_text()
        begin = text.index('static bool max77620_darcy_poweroff(')
        end = text.index('static int max77620_probe(', begin)
        code = r'''
#include <assert.h>
#include <stdbool.h>
#include <string.h>
#define NOTIFY_DONE 0
#define MAX77620_REG_ONOFFCNFG1 0x41
#define MAX77620_REG_ONOFFCNFG2 0x42
#define MAX77620_ONOFFCNFG1_SFT_RST 0x80
#define MAX77620_ONOFFCNFG2_SFT_RST_WK 0x80
#define dev_emerg(...) ((void)0)
struct max77620_chip { void *dev; void *rmap; };
struct sys_off_data { void *cb_data; };
static bool darcy;
static int count, fail_at, registers[3], masks[3], values[3];
static bool of_machine_is_compatible(const char *s) {
 assert(!strcmp(s,"nvidia,p2894-0050-a04")); return darcy;
}
static int regmap_update_bits(void *rmap,int reg,int mask,int value) {
 (void)rmap; assert(count<3); registers[count]=reg;masks[count]=mask;values[count]=value;
 ++count;return count==fail_at ? -5 : 0;
}
'''+text[begin:end]+r'''
int main(void) {
 struct max77620_chip chip={0};struct sys_off_data data={.cb_data=&chip};
 darcy=true;count=0;fail_at=0;max77620_pm_power_off(&data);
 assert(count==2 && registers[0]==0x42 && registers[1]==0x41);
 assert(masks[0]==0x80 && values[0]==0 && masks[1]==0x80 && values[1]==0x80);
 count=0;fail_at=1;max77620_pm_power_off(&data);assert(count==1);
 count=0;fail_at=2;max77620_pm_power_off(&data);assert(count==2);
 darcy=false;count=0;fail_at=0;max77620_pm_power_off(&data);
 assert(count==1 && registers[0]==0x41 && values[0]==0x80);
 return 0;
}
'''
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            (path/'check.c').write_text(code)
            subprocess.run(['cc','-Wall','-Wextra','-Werror',str(path/'check.c'),'-o',str(path/'check')],check=True,capture_output=True)
            subprocess.run([str(path/'check')],check=True,timeout=5)


if __name__ == '__main__':
    unittest.main()
