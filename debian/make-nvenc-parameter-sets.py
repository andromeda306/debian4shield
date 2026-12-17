#!/usr/bin/env python3
"""Annex B SPS/PPS matching the fixed 256x256 Tegra210 picture setup words.

SPS word 0x14011542: profile 66, level 21, 4:2:0, POC type 0,
log2_max_frame_num_minus4 0, log2_max_poc_lsb_minus4 4, frame_mbs_only 1.
PPS words 0, 0x40: id 0, CAVLC, no ref overrides, QP/chroma offsets 0,
deblocking_filter_control_present 1.
"""
import sys

class Bits:
    def __init__(self): self.bits = []
    def u(self, n, v): self.bits += [(v >> (n - 1 - i)) & 1 for i in range(n)]
    def ue(self, v):
        v += 1; n = v.bit_length(); self.u(n - 1, 0); self.u(n, v)
    def se(self, v): self.ue(2 * v - 1 if v > 0 else -2 * v)
    def rbsp(self):
        self.u(1, 1)
        while len(self.bits) % 8: self.bits.append(0)
        raw = bytes(int(''.join(map(str, self.bits[i:i + 8])), 2) for i in range(0, len(self.bits), 8))
        out, zeros = bytearray(), 0
        for b in raw:
            if zeros >= 2 and b <= 3: out.append(3); zeros = 0
            out.append(b); zeros = zeros + 1 if b == 0 else 0
        return bytes(out)

sps = Bits()
sps.u(8, 66); sps.u(8, 0); sps.u(8, 21)          # profile, constraint flags, level
sps.ue(0)                                       # seq_parameter_set_id
sps.ue(0)                                       # log2_max_frame_num_minus4
sps.ue(0)                                       # pic_order_cnt_type
sps.ue(4)                                       # log2_max_pic_order_cnt_lsb_minus4
sps.ue(1); sps.u(1, 0)                          # max_num_ref_frames, gaps
sps.ue(15); sps.ue(15)                          # 16x16 macroblocks
sps.u(1, 1); sps.u(1, 1)                        # frame_mbs_only, direct_8x8_inference
sps.u(1, 0); sps.u(1, 0)                        # no cropping, no VUI
pps = Bits()
pps.ue(0); pps.ue(0)                            # pps id, sps id
pps.u(1, 0); pps.u(1, 0)                        # CAVLC, bottom_field_pic_order
pps.ue(0); pps.ue(0); pps.ue(0)                 # slice groups, l0/l1 defaults
pps.u(1, 0); pps.u(2, 0)                        # weighted pred/bipred
pps.se(0); pps.se(0); pps.se(0)                 # pic_init_qp/qs, chroma offset
pps.u(1, 1); pps.u(1, 0); pps.u(1, 0)           # deblock ctrl, constrained intra, redundant
sys.stdout.buffer.write(b'\0\0\0\1\x67' + sps.rbsp() + b'\0\0\0\1\x68' + pps.rbsp())
