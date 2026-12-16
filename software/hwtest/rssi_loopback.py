#!/usr/bin/env python3
##############################################################################
## This file is part of 'warm-tdm'.
## It is subject to the license terms in the LICENSE.txt file found in the
## top-level directory of this distribution and at:
##    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
## No part of 'warm-tdm', including this file,
## may be copied, modified, propagated, or distributed except according to
## the terms contained in the LICENSE.txt file.
##############################################################################
"""Exercise EthCore local echo with Rogue PRBS. Run with exclusive board access."""

import argparse
import json
import time

LOOPBACK = 0x10
PORTS = {'srp': 8192, 'data': 8193}
COUNTERS = ('rssiOpen', 'rssiDownCount', 'rssiDropCount', 'rssiRetranCount',
            'locBusyCnt', 'remBusyCnt', 'curMaxSegment', 'curMaxBuffers',
            'curRetranTout', 'curNullTout')


def emit(event, **fields):
    print(json.dumps(dict(event=event, epoch=time.time(), **fields)), flush=True)


def delayed_sink(pause_ms):
    """Briefly stop consuming completed echoes without altering RSSI timers."""
    import rogue.interfaces.stream as stream

    class Delay(stream.Slave, stream.Master):
        def __init__(self):
            stream.Slave.__init__(self)
            stream.Master.__init__(self)
            self.count = 0

        def _acceptFrame(self, frame):
            if self.count % 64 == 0:
                time.sleep(pause_ms / 1000)
            self.count += 1
            self._sendFrame(frame)

    return Delay()


class Echo:
    def __init__(self, root, host, port, pause_ms):
        import pyrogue.protocols
        import rogue.utilities

        self.port = port
        self.link = pyrogue.protocols.UdpRssiPack(
            name=f'Link{port}', host=host, port=port, packVer=2,
            enSsi=True, jumbo=(port == PORTS['data']))
        root.add(self.link)
        self.tx = rogue.utilities.Prbs()
        self.rx = rogue.utilities.Prbs()
        self.rx.checkPayload(True)
        stream = self.link.application(dest=LOOPBACK)
        self.tx >> stream
        if pause_ms:
            self.delay = delayed_sink(pause_ms)
            stream >> self.delay >> self.rx
        else:
            stream >> self.rx

    def snapshot(self):
        return dict(port=self.port, tx=self.tx.getTxCount(), rx=self.rx.getRxCount(),
                    tx_bytes=self.tx.getTxBytes(), rx_bytes=self.rx.getRxBytes(),
                    tx_errors=self.tx.getTxErrors(), rx_errors=self.rx.getRxErrors(),
                    **{name: getattr(self.link, name).get() for name in COUNTERS})


def check(state, expected, total_bytes):
    if not state['rssiOpen'] or state['rssiDownCount']:
        raise RuntimeError(f"RSSI down on {state['port']}")
    if state['tx_errors'] or state['rx_errors']:
        raise RuntimeError(f"PRBS error on {state['port']}")
    if (state['tx'], state['rx'], state['tx_bytes'], state['rx_bytes']) != (
            expected, expected, total_bytes, total_bytes):
        raise RuntimeError(f"Frame or byte count mismatch on {state['port']}")


def exercise(links, sizes, frames, burst):
    expected = total_bytes = 0
    for link in links:
        state = link.snapshot()
        emit('open', **state)
        check(state, 0, 0)
    for size in sizes:
        emit('start', size=size, frames_per_port=frames, burst=burst)
        max_drain = 0.0
        start = time.monotonic()
        for offset in range(0, frames, burst):
            count = min(burst, frames - offset)
            for _ in range(count):
                for link in links:
                    link.tx.genFrame(size)
            expected += count
            total_bytes += count * size
            submitted = time.monotonic()
            deadline = submitted + 5
            for link in links:
                while link.rx.getRxCount() < expected:
                    if link.rx.getRxErrors():
                        raise RuntimeError(f'PRBS error on {link.port}')
                    if time.monotonic() >= deadline:
                        raise RuntimeError(f'Timed out draining {link.port} at size {size}, '
                                           f'expected {expected} cumulative echoes')
                    time.sleep(0.0001)
            max_drain = max(max_drain, time.monotonic() - submitted)
            for link in links:
                check(link.snapshot(), expected, total_bytes)
        elapsed = time.monotonic() - start
        # Keep the same receivers attached to catch late or duplicate echoes.
        time.sleep(0.25)
        for link in links:
            state = link.snapshot()
            check(state, expected, total_bytes)
            emit('complete', size=size, seconds=elapsed, max_drain_ms=max_drain * 1000,
                 payload_mbps=frames * size * 8 / elapsed / 1e6, **state)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ip', required=True)
    parser.add_argument('--port', choices=(*PORTS, 'both'), default='data')
    parser.add_argument('--sizes', nargs='+', type=int,
                        default=[12, 64, 996, 1000, 1004, 4096, 16384])
    parser.add_argument('--frames', type=int, default=1024, help='Per size per port')
    parser.add_argument('--burst', type=int, default=32, help='Frames per port before drain')
    parser.add_argument('--pause-ms', type=int, default=0, choices=range(0, 11),
                        help='Pause the echo consumer every 64 frames, starting at frame 1')
    args = parser.parse_args()
    if min(args.frames, args.burst) < 1 or any(n < 12 or n % 4 for n in args.sizes):
        parser.error('Positive frame and burst counts and 4-byte aligned sizes >= 12 required')

    import pyrogue as pr
    import rogue

    emit('configuration', rogue=rogue.Version.current(), dest=LOOPBACK, **vars(args))
    ports = PORTS.values() if args.port == 'both' else [PORTS[args.port]]
    root = pr.Root(initRead=False, initWrite=False, pollEn=False)
    links = [Echo(root, args.ip, port, args.pause_ms) for port in ports]
    with root:
        try:
            exercise(links, args.sizes, args.frames, args.burst)
        except Exception as exc:
            emit('failure', error=str(exc), links=[link.snapshot() for link in links])
            raise
    emit('done')


if __name__ == '__main__':
    main()
