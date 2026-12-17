"""Parse per-process diagnostic status; does not establish kernel health or conformance."""
import re

ROW=re.compile(r'^NVDEC_STATUS(?P<error>_ERROR)? correct=(\d+) expected=(\d+) errors=(\d+) status=([0-9a-fA-F]{8}) slice=([0-9a-fA-F]{8})$')

def summarize(text,expected_macroblocks,output_frames=8,max_decoded=16):
    if not 0<output_frames<=max_decoded or not 0<expected_macroblocks<=0xffffffff:
        raise ValueError('Invalid reviewed frame/macroblock budget')
    records=[]
    for line in text.splitlines():
        if not line.startswith('NVDEC_STATUS'):continue
        match=ROW.fullmatch(line)
        if not match:raise ValueError('Malformed firmware status trace')
        marker,correct,expected,errors,status,slice_error=match.groups()
        numbers=[int(correct),int(expected),int(errors),int(status,16),int(slice_error,16)]
        if any(n>0xffffffff for n in numbers):raise ValueError('Status value exceeds ABI width')
        good=(not marker and numbers[0]==numbers[1]==expected_macroblocks and not any(numbers[2:]))
        records.append(dict(correct=numbers[0],expected=numbers[1],errors=numbers[2],
                            error_status=numbers[3],slice_error=numbers[4],accepted=good))
        if len(records)>max_decoded:raise ValueError('Decode-call budget exceeded')
    if len(records)<output_frames:raise ValueError('Missing or incomplete diagnostic trace')
    return dict(scope='Firmware trace only; kernel health and codec conformance not certified',
                output_frames=output_frames,decode_calls=len(records),
                additional_decode_calls=len(records)-output_frames,
                all_reports_complete=all(r['accepted'] for r in records),records=records)
