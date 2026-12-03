#-----------------------------------------------------------------------------
# This file is part of Warm TDM. It is subject to the license terms in the
# LICENSE.txt file found in the top-level directory of this distribution and at:
#    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
# No part of Warm TDM, including this file, may be copied, modified, propagated,
# or distributed except according to the terms contained in LICENSE.txt.
#-----------------------------------------------------------------------------
"""Compile exported VCS sources and record provenance only after success."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess

from .client import read_manifest
from .config import build_manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--timeout', type=float, default=7200)
    args = parser.parse_args()
    manifest = read_manifest(args.manifest)
    root = Path(__file__).resolve().parents[3]
    if build_manifest(manifest['config'], root)['buildDigest'] != manifest['buildDigest']:
        raise RuntimeError('Sources changed since export; run make vcs again')
    build = args.manifest.resolve().parent
    project = 'WarmTdmSystemSim-'+manifest['buildDigest']
    behavior = build/(project+'_project.sim')/'sim_1/behav'
    log = build/'elaboration.log'
    versions = {name: subprocess.check_output(command, text=True, stderr=subprocess.STDOUT)
                for name, command in [('vivado', ['vivado','-version']), ('vcs', ['vcs','-ID'])]}
    with log.open('w') as stream:
        subprocess.run(['bash','-c','source ./setup_env.sh && exec bash ./sim_vcs_mx.sh'],
                       cwd=behavior, stdout=stream, stderr=subprocess.STDOUT,
                       timeout=args.timeout, check=True)
    binary = behavior/'simv'
    if not binary.is_file():
        raise RuntimeError('VCS did not produce simv')
    if build_manifest(manifest['config'], root)['buildDigest'] != manifest['buildDigest']:
        raise RuntimeError('Sources changed during elaboration; result is not certified')
    manifest['provenance'] = dict(elaboratedUtc=datetime.now(timezone.utc).isoformat(),
        tools=versions, executable=str(binary), executableSha256=hashlib.sha256(binary.read_bytes()).hexdigest(),
        logSha256=hashlib.sha256(log.read_bytes()).hexdigest())
    args.manifest.write_text(json.dumps(manifest, indent=2, sort_keys=True)+'\n')
    print(binary)


if __name__ == '__main__':
    main()
