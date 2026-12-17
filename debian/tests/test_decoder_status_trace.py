import unittest
from shield_build.decoder_status import summarize
class DecoderStatusTraceTests(unittest.TestCase):
    def row(self,correct=675,expected=675,errors=0,marker=''):
        return f'NVDEC_STATUS{marker} correct={correct} expected={expected} errors={errors} status=00000000 slice=00000000\n'
    def test_reordering_decode_calls_are_not_output_frames(self):
        result=summarize(self.row()*13,675)
        self.assertEqual(result['decode_calls'],13)
        self.assertEqual(result['output_frames'],8)
        self.assertEqual(result['additional_decode_calls'],5)
        self.assertTrue(result['all_reports_complete'])
    def test_error_marker_or_incomplete_progress_is_not_accepted(self):
        for row in (self.row(marker='_ERROR'),self.row(errors=1),self.row(correct=674),self.row(expected=674)):
            self.assertFalse(summarize(row*8,675)['all_reports_complete'])
    def test_absent_truncated_overflow_and_budget_excess_are_rejected(self):
        for text in ('',self.row()*7,'NVDEC_STATUS correct=bad',self.row()*17,self.row(correct=2**32)*8):
            with self.assertRaises(ValueError):summarize(text,675)
