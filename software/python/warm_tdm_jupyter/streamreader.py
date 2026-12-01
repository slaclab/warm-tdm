##
## Stream data reader
##

from collections import defaultdict
import json
import warnings

import pyrogue
import rogue.utilities
import rogue.utilities.fileio

import os
_env_swpath = os.environ.get('WARM_TDM_PATH')
if False:# _env_swpath: # sho ahcking this
    swpath = os.path.abspath(_env_swpath)
else:
    swpath = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
_firmware_path = os.path.join(os.path.dirname(swpath), 'firmware')
pyrogue.addLibraryPath(os.path.join(swpath, 'python') + '/')
pyrogue.addLibraryPath(os.path.join(_firmware_path, 'python') + '/')
pyrogue.addLibraryPath(os.path.join(_firmware_path, 'submodules', 'surf', 'python') + '/')

import warm_tdm_api
import warm_tdm

nesteddict = lambda:defaultdict(nesteddict)

def signed_int(arr):
    return int.from_bytes(arr, 'little', signed=True)

def unsigned_int(arr):
    return int.from_bytes(arr, 'little', signed=False)    

import pandas as pd
class StreamReader():
    def __init__(self):
        self.data = nesteddict()
        self.iv_bias_current_frames = []
        
    def readStream(self, filename):
        # clear the dictionary
        self.data = nesteddict()
        self.iv_bias_current_frames = []
        readout_frames = []
        #with pyrogue.utilities.fileio.FileReader(files=[filename],configChan=255) as fd:
        with pyrogue.utilities.fileio.FileReader(files=[filename]) as fd:
            for header, data in fd.records():
                ## metadata
                #if header.channel == 9:
                #    if fd.configDict!={}:
                #        print(fd.configDict)
                # readout
                if header.channel == 9:
                    readout = warm_tdm.DataReadout.from_numpy(data)
                    readout_key = (
                        readout.readoutCount,
                        readout.rowSeqCount,
                        readout.runTime,
                    )
                    readout_frames.append((readout_key, readout.samples))
                elif header.channel == 10:
                    frame_record = json.loads(bytes(data).decode('utf-8'))
                    self.iv_bias_current_frames.append(frame_record)

        if self.iv_bias_current_frames:
            bias_frames_by_key = defaultdict(list)
            for frame in self.iv_bias_current_frames:
                key = (
                    frame['readout_count'],
                    frame['row_seq_count'],
                    frame['run_time'],
                )
                bias_frames_by_key[key].append(frame)

            bias_frame_indices = defaultdict(int)
            aligned_bias_frames = []
            for key, _ in readout_frames:
                matching_frames = bias_frames_by_key[key]
                frame_index = bias_frame_indices[key]
                if frame_index < len(matching_frames):
                    aligned_bias_frames.append(matching_frames[frame_index])
                    bias_frame_indices[key] += 1
                else:
                    aligned_bias_frames.append(None)

            matched_indices = [
                index for index, frame in enumerate(aligned_bias_frames)
                if frame is not None
            ]
            dropped_bias_frames = (
                len(self.iv_bias_current_frames) - len(matched_indices)
            )
            if matched_indices:
                first_match = matched_indices[0]
                last_match = matched_indices[-1]
                dropped_readouts = first_match + len(readout_frames) - last_match - 1
                interpolated_frames = 0
                last_known_index = first_match
                next_match_position = 0

                for index in range(first_match, last_match + 1):
                    frame = aligned_bias_frames[index]
                    if frame is None:
                        while matched_indices[next_match_position] <= index:
                            next_match_position += 1
                        next_known_index = matched_indices[next_match_position]
                        left_frame = aligned_bias_frames[last_known_index]
                        right_frame = aligned_bias_frames[next_known_index]
                        fraction = (
                            (index - last_known_index)
                            / (next_known_index - last_known_index)
                        )
                        tes_bias = left_frame['tes_bias'] + fraction * (
                            right_frame['tes_bias'] - left_frame['tes_bias']
                        )
                        readout_key = readout_frames[index][0]
                        aligned_bias_frames[index] = {
                            'readout_count': readout_key[0],
                            'row_seq_count': readout_key[1],
                            'run_time': readout_key[2],
                            'tes_bias': tes_bias,
                            'interpolated': True,
                        }
                        interpolated_frames += 1
                    else:
                        last_known_index = index

                    for sample in readout_frames[index][1]:
                        if not self.data[sample.col][sample.row]:
                            self.data[sample.col][sample.row] = []
                        self.data[sample.col][sample.row].append(sample.value)

                self.iv_bias_current_frames = aligned_bias_frames[
                    first_match:last_match + 1
                ]
            else:
                dropped_readouts = len(readout_frames)
                interpolated_frames = 0
                self.iv_bias_current_frames = []

            if dropped_readouts or dropped_bias_frames or interpolated_frames:
                warnings.warn(
                    f"Dropped {dropped_readouts} edge channel-9 frame(s), "
                    f"discarded {dropped_bias_frames} unmatched channel-10 "
                    f"bias frame(s), and interpolated {interpolated_frames} "
                    f"missing interior bias value(s) while reading {filename}",
                    RuntimeWarning,
                    stacklevel=2,
                )
        else:
            for _, samples in readout_frames:
                for sample in samples:
                    if not self.data[sample.col][sample.row]:
                        self.data[sample.col][sample.row] = []
                    self.data[sample.col][sample.row].append(sample.value)