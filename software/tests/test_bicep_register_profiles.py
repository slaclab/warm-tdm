#-----------------------------------------------------------------------------
# This file is part of Warm TDM. It is subject to the license terms in the
# LICENSE.txt file found in the top-level directory of this distribution and at:
#    https://confluence.slac.stanford.edu/display/ppareg/LICENSE.html.
# No part of Warm TDM, including this file, may be copied, modified, propagated,
# or distributed except according to the terms contained in LICENSE.txt.
#-----------------------------------------------------------------------------
"""Driver schema compatibility with fake PyRogue nodes; no transport emulation."""
import importlib.util
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
from unittest.mock import patch

import pytest

ROOT = Path(__file__).resolve().parents[2]


class Node:
    touchOne = staticmethod(lambda *_: None)
    toggle = staticmethod(lambda *_: None)

    def __init__(self, **kwargs):
        self.__dict__.update(kwargs)
        self.mode = kwargs.get("mode", "RW")


class Device:
    def __init__(self, **kwargs):
        self.nodes = {}

    def add(self, node):
        self.nodes[node.name] = node
        setattr(self, node.name, node)

    def command(self):
        def register(function):
            setattr(self, function.__name__, function)
            return function
        return register


def driver(name):
    path = ROOT / f"firmware/python/warm_tdm/_{name}.py"
    spec = importlib.util.spec_from_file_location(f"bicep_test_{name}", path)
    module = importlib.util.module_from_spec(spec)
    rogue = SimpleNamespace(Device=Device, RemoteVariable=Node, RemoteCommand=Node,
                            LinkVariable=Node, Command=Node, Bool=bool, UInt=int)
    package = ModuleType("warm_tdm")
    package.__path__ = [str(ROOT / "firmware/python/warm_tdm")]
    with patch.dict(sys.modules, {"pyrogue": rogue, "warm_tdm": package}):
        spec.loader.exec_module(module)
    return getattr(module, name)


@pytest.mark.parametrize("bicep", [False, True])
def test_config_profile(bicep):
    config = driver("WarmTdmConfig")(boardType='Bicep' if bicep else 'Rev1')
    assert config.BoardId.offset == 0x2C
    assert config.BoardId.bitSize == 3
    assert config.AnaPwrEn.offset == config.AnaPwrStatus.offset == 0
    assert config.AnaPwrEn.bitOffset == 0
    assert config.AnaPwrStatus.bitOffset == 1
    for name, offset in (("CarrierType", 0x30), ("CarrierCapabilities", 0x34), ("RailGood", 0x38)):
        assert (name in config.nodes) == bicep
        if bicep:
            assert config.nodes[name].mode == "RO"
            assert config.nodes[name].offset == offset
            assert config.nodes[name].groups == ["NoConfig"]
    if bicep:
        assert config.CarrierType.enum == {0: 'Rev1', 1: 'Bicep'}


@pytest.mark.parametrize("bicep", [False, True])
def test_power_sync_driver_profile(bicep):
    timing = driver("TimingTx")(boardType='Bicep' if bicep else 'Rev1')
    for index, letter in enumerate("ABC"):
        node = timing.nodes[f"PwrSync{letter}"]
        assert node.offset == 0x80
        assert node.bitOffset == 2 * index
        assert node.mode == "RW"
        if bicep:
            assert node.enum == {0: "LOW", 1: "HIGH", 2: "OSC"}
    assert hasattr(timing, "AnaPowerOn") == (not bicep)
    assert hasattr(timing, "AnaPowerOff") == (not bicep)
    assert timing.SyncPeriodDiv2.offset == 0x84

    assert timing.PwrSyncIdle.offset == timing.PwrSyncInit.offset == 0x88
    assert timing.PwrSyncIdle.mode == timing.PwrSyncInit.mode == "RO"
    assert (timing.PwrSyncInit.bitOffset, timing.PwrSyncInit.bitSize) == (8, 3)
    assert timing.PwrSyncStaticLevels.mode == "RO"
    assert not hasattr(timing, "PwrSyncProfileValid")
    if bicep:
        assert timing.SyncPeriodDiv2.minimum == 53
        assert timing.SyncPeriodDiv2.maximum == 62


@pytest.mark.parametrize("bicep", [False, True])
def test_dac_startup_profile(bicep):
    config = driver("WarmTdmConfig")(boardType='Bicep' if bicep else 'Rev1')
    for name, offset, bit, size, mode in [
        ("DacOutputEnable", 0x3C, 0, 1, "RW"),
        ("DacReady", 0x40, 0, 1, "RO"),
        ("DacOutputsEnabled", 0x40, 1, 1, "RO"),
        ("DacInitRequest", 0x40, 2, 1, "RO"),
        ("DacStartupState", 0x40, 8, 3, "RO"),
        ("DacStartupFault", 0x44, 0, 6, "RO"),
    ]:
        assert (name in config.nodes) == bicep
        if bicep:
            node = config.nodes[name]
            assert (node.offset, getattr(node, "bitOffset", 0), node.bitSize, node.mode) == (offset, bit, size, mode)
            assert node.groups == ["NoConfig"]
