# This file is part of the WarmTDM software package. It is subject to
# the license terms in LICENSE.txt in the top-level directory and at:
# https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
# No part may be copied, modified, propagated or distributed except under
# those license terms.
"""Align channel-10 host bias observations with single-board readout samples."""

import math
import warnings
from collections import defaultdict


def align_iv_bias(readouts, metadata):
    """Return col/row bias lists parallel to data, without dropping/interpolating.

    Readouts contain (header identity tuple, samples). Old UIUC records provide
    a median bias only. Version 1 also records each selected channel's bias;
    unselected channels still use the explicitly selected readback median.
    Missing observations are NaN. These are receive-time cache observations,
    never a claim of acquisition-synchronous analog measurement.
    """
    frames = {}
    for record in metadata:
        if record.get('board_index', 0) != 0:
            raise ValueError('IV files with multiple column boards are not supported')
        if record.get('version', 0) not in (0, 1):
            raise ValueError('Unsupported IV metadata version')
        key = tuple(record[name] for name in ('readout_count', 'row_seq_count', 'run_time'))
        if key in frames:
            raise ValueError('Ambiguous repeated IV frame identity')
        if not math.isfinite(record['tes_bias']):
            raise ValueError('Nonfinite IV bias metadata')
        if not all(math.isfinite(v) for v in record.get('bias_by_column', {}).values()):
            raise ValueError('Nonfinite per-column IV bias metadata')
        frames[key] = record

    bias = defaultdict(lambda: defaultdict(list))
    seen = set()
    missing = 0
    for key, samples in readouts:
        if len(samples) == 0:
            continue
        if key in seen:
            raise ValueError('Ambiguous repeated readout identity in IV file')
        seen.add(key)
        record = frames.pop(key, None)
        if record is None:
            missing += 1
        elif 'samples' in record:
            expected = [(i, int(s.row), int(s.col)) for i, s in enumerate(samples)]
            observed = [(s['sample_index'], s['row'], s['col']) for s in record['samples']]
            if observed != expected:
                raise ValueError('IV metadata sample identities do not match readout')
        for sample in samples:
            value = math.nan if record is None else record.get('bias_by_column', {}).get(
                str(sample.col), record['tes_bias'])
            bias[sample.col][sample.row].append(value)
    if missing or frames:
        warnings.warn(f'IV metadata: {missing} readout frame(s) missing bias; '
                      f'{len(frames)} unmatched bias frame(s). No interpolation applied.',
                      RuntimeWarning, stacklevel=2)
    return bias
