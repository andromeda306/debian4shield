#!/usr/bin/env python3
"""Generate first-IDR VAAPI inputs from pinned FFmpeg's real header trace, host only."""
import argparse,hashlib,json,re,subprocess
from pathlib import Path
from hevc.plan import first_idr_payload
ROOT=Path(__file__).resolve().parents[1]
FIXTURE_SHA='10dad00bfd135b9efec433cd6ca89d8217650db8fbea22ba02e7f9537457fe74'
FFMPEG_SHA='8c8dec30164a279cbc53e2a25a0ef77fdc4d8df2c6b295ba282f838f885954f1'
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for key in ('fixture','sysroot','output'):p.add_argument('--'+key,type=Path,required=True)
 p.add_argument('--main10',action='store_true');p.add_argument('--four-k',action='store_true')
 a=p.parse_args();fixture=a.fixture.resolve(strict=True);stage=a.sysroot.resolve(strict=True);out=a.output.resolve()
 if any(not x.is_relative_to(ROOT/'build') for x in (fixture,stage,out)) or out.exists():p.error('Build inputs and fresh output required')
 ffmpeg=stage/'usr/lib/jellyfin-ffmpeg/ffmpeg';data=fixture.read_bytes()
 fixture_sha=('df297e5ce0d9da986101327bc5f0748fc4fccf52a90a51c3f2f3f7db7cc1484c' if a.main10 else '984a3b17622ffa0f935564d93ac505c50b53f71b95087426b6b5abd98be198ab') if a.four_k else 'ec447e5f157fcaea1dd03c697b92352e910665e4fd984b34cbe9209d1d1e230e' if a.main10 else FIXTURE_SHA
 if hashlib.sha256(data).hexdigest()!=fixture_sha or hashlib.sha256(ffmpeg.read_bytes()).hexdigest()!=FFMPEG_SHA:p.error('Unreviewed fixture or FFmpeg')
 payload,nals=first_idr_payload(data)
 command=['qemu-aarch64','-L',str(stage),'-E','LD_LIBRARY_PATH='+str(stage/'usr/lib/jellyfin-ffmpeg/lib')+':'+str(stage/'usr/lib/aarch64-linux-gnu'),str(ffmpeg),'-nostdin','-hide_banner','-i',str(fixture),'-map','0:v:0','-c:v','copy','-bsf:v','trace_headers','-f','null','-']
 result=subprocess.run(command,capture_output=True,text=True,timeout=30,check=True)
 values={};positions={}
 for line in result.stderr.splitlines():
  match=re.search(r'\]\s+(\d+)\s+(\S+)\s+([01]+)\s+=\s+(-?\d+)\s*$',line)
  if match:
   position,name,bits,value=match.groups();value=int(value)
   values.setdefault(name,set()).add(value);positions.setdefault(name,set()).add((int(position),len(bits)))
 def value(name):
  found=values.get(name,set())
  if len(found)!=1:raise ValueError('Missing/ambiguous field: '+name)
  return next(iter(found))
 # For this IDR the reference's skip window starts after slice_type and ends
 # immediately: no pic_output flag, separate colour plane, POC or RPS syntax.
 assert value('first_slice_segment_in_pic_flag')==1 and value('slice_type')==2
 assert value('output_flag_present_flag')==0 and value('chroma_format_idc')==1
 assert positions['slice_type']=={(19,3)} and all(pos==22 for pos,length in positions['slice_qp_delta'])
 fields={}
 direct=['pic_width_in_luma_samples','pic_height_in_luma_samples','bit_depth_luma_minus8','bit_depth_chroma_minus8','log2_min_luma_coding_block_size_minus3','log2_diff_max_min_luma_coding_block_size','max_transform_hierarchy_depth_inter','max_transform_hierarchy_depth_intra','init_qp_minus26','diff_cu_qp_delta_depth','pps_cb_qp_offset','pps_cr_qp_offset','log2_parallel_merge_level_minus2','num_ref_idx_l0_default_active_minus1','num_ref_idx_l1_default_active_minus1','num_short_term_ref_pic_sets','log2_max_pic_order_cnt_lsb_minus4','num_extra_slice_header_bits']
 for name in direct:fields['p.'+name]=value(name)
 fields['p.log2_min_transform_block_size_minus2']=value('log2_min_luma_transform_block_size_minus2')
 fields['p.log2_diff_max_min_transform_block_size']=value('log2_diff_max_min_luma_transform_block_size')
 fields['p.sps_max_dec_pic_buffering_minus1']=value('sps_max_dec_pic_buffering_minus1[0]')
 for name in ['chroma_format_idc','pcm_enabled_flag','scaling_list_enabled_flag','transform_skip_enabled_flag','amp_enabled_flag','strong_intra_smoothing_enabled_flag','sign_data_hiding_enabled_flag','constrained_intra_pred_flag','cu_qp_delta_enabled_flag','weighted_pred_flag','weighted_bipred_flag','transquant_bypass_enabled_flag','tiles_enabled_flag','entropy_coding_sync_enabled_flag','pps_loop_filter_across_slices_enabled_flag']:
  fields['p.pic_fields.bits.'+name]=value(name)
 for name in ['lists_modification_present_flag','long_term_ref_pics_present_flag','sps_temporal_mvp_enabled_flag','cabac_init_present_flag','output_flag_present_flag','dependent_slice_segments_enabled_flag','pps_slice_chroma_qp_offsets_present_flag','sample_adaptive_offset_enabled_flag','slice_segment_header_extension_present_flag']:
  fields['p.slice_parsing_fields.bits.'+name]=value(name)
 fields.update({'p.pic_fields.bits.NoPicReorderingFlag':1,'p.pic_fields.bits.NoBiPredFlag':1,'p.slice_parsing_fields.bits.IdrPicFlag':1,'p.slice_parsing_fields.bits.RapPicFlag':1,'p.slice_parsing_fields.bits.IntraPicFlag':1,'s.LongSliceFlags.fields.slice_type':2,'s.LongSliceFlags.fields.LastSliceOfPic':1,'s.LongSliceFlags.fields.slice_loop_filter_across_slices_enabled_flag':value('slice_loop_filter_across_slices_enabled_flag'),'s.slice_qp_delta':value('slice_qp_delta'),'s.slice_data_size':len(payload)-4,'s.slice_data_byte_offset':4,'syntax.deblocking_control_present':value('deblocking_filter_control_present_flag')})
 assert fields['syntax.deblocking_control_present']==0
 header='// Generated from the SHA-pinned synthetic fixture; no device access.\n'
 header+='static void fill_fixture(VAPictureParameterBufferHEVC &p,VASliceParameterBufferHEVC &s,ShieldHevcSyntax &syntax){\np={};s={};syntax={};p.CurrPic.picture_id=0;\nfor(auto &ref:p.ReferenceFrames){ref.picture_id=VA_INVALID_SURFACE;ref.flags=VA_PICTURE_HEVC_INVALID;}\n'
 header+='\n'.join(f'{name}={number};' for name,number in fields.items())+'\n}\n'
 out.mkdir(parents=True);(out/'fixture-picture.h').write_text(header);(out/'trace.log').write_text(result.stderr);(out/'slice.bin').write_bytes(payload)
 (out/'SYNTAX.json').write_text(json.dumps(dict(status='PASS_HOST_TRACE_ONLY',fixture_sha256=fixture_sha,ffmpeg_sha256=FFMPEG_SHA,fields=fields,firmware_skip_length=0,nal_envelope=nals,hardware_jobs=False),indent=2)+'\n')
 print('PASS_HOST_TRACE_ONLY')
if __name__=='__main__':main()
