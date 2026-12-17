import subprocess
import tempfile
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]


class DecoderMatrixTests(unittest.TestCase):
    def test_zigzag_input_becomes_raster_using_independent_diagonal_oracle(self):
        code = r'''
#include "decoder-mpeg2-matrix.h"
#include <cassert>
int main() {
    uint8_t source[64], destination[66];
    for (unsigned i=0;i<64;i++) source[i]=i;
    for (auto &value:destination) value=255;
    mpeg2_matrix_to_raster(destination+1,source);
    unsigned index=0;
    for (int diagonal=0;diagonal<=14;diagonal++) {
        int lo=diagonal>7 ? diagonal-7 : 0;
        int hi=diagonal<7 ? diagonal : 7;
        if (diagonal%2) {
            for (int y=lo;y<=hi;y++) assert(destination[1+y*8+diagonal-y]==index++);
        } else {
            for (int y=hi;y>=lo;y--) assert(destination[1+y*8+diagonal-y]==index++);
        }
    }
    assert(index==64 && destination[0]==255 && destination[65]==255);
}
'''
        with tempfile.TemporaryDirectory() as temporary:
            path=Path(temporary)
            (path/'check.cpp').write_text(code)
            subprocess.run(['c++','-std=c++17','-Wall','-Wextra','-Werror','-I',str(ROOT/'debian'),str(path/'check.cpp'),'-o',str(path/'check')],check=True,capture_output=True)
            subprocess.run([str(path/'check')],check=True,timeout=5)
