# SPDX-License-Identifier: GPL-3.0-or-later
"""Xenoblade Chronicles 2 - Nintendo Switch 2 Edition (retail 3.0.1).

State of the dump this project lifts (verified 2026-11-29 against the user's .nup):

    main     8 860 979 B   build id 8BEF68ED1EEBC24BF7278040E63B83F6E417E2E2
    sdk      7 767 216 B               41D4DE4A3B78214AD20C896960DF0E5EA0ED595F
    subsdk0    431 421 B               593524E167FECD3C7A42A184C9DA3963B207F7C4
    subsdk1 42 367 412 B               E07DB55579B1943E3CD867967ED9A05A309BF2CD
    subsdk2  6 319 577 B               9A28F421C8E4E9FDA325FDCD963C93F9AA05E12B
    subsdk3    531 967 B               07E685D1C23A77A389FD205288AE904C34E059A0
    rtld        10 508 B               D7A368B573CE3DEF3C8EF1ADEBE16D91DC45608F

The module bases are the loader's (main is the console's 0x7100000000; the secondary modules keep the layout the
runtime's loader uses). Lifting is base-relative inside one module, so a wrong secondary base changes cross-module
call targets, not the code of the module itself.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from nxrecomp.config import GameConfig, ModuleSpec          # noqa: E402


class Config(GameConfig):
    name = 'xc2ns2'
    title_id = '0100E95004038000'
    version = 'NS2 Edition 3.0.1'
    build_id = '8BEF68ED1EEBC24BF7278040E63B83F6E417E2E2'      # main
    build_ids = {
        'main': '8BEF68ED1EEBC24BF7278040E63B83F6E417E2E2',
        'sdk': '41D4DE4A3B78214AD20C896960DF0E5EA0ED595F',
        'subsdk0': '593524E167FECD3C7A42A184C9DA3963B207F7C4',
        'subsdk1': 'E07DB55579B1943E3CD867967ED9A05A309BF2CD',
        'subsdk2': '9A28F421C8E4E9FDA325FDCD963C93F9AA05E12B',
        'subsdk3': '07E685D1C23A77A389FD205288AE904C34E059A0',
        'rtld': 'D7A368B573CE3DEF3C8EF1ADEBE16D91DC45608F',
    }
    modules = [
        ModuleSpec('main', 0x7100000000, 'main'),
        ModuleSpec('sdk', 0x7500000000, 'sdk'),
        ModuleSpec('subsdk0', 0x7600000000, 'subsdk0'),
        ModuleSpec('rtld', 0x7700000000, 'rtld'),      # the runtime's loader does rtld's job; lifted for completeness
        ModuleSpec('subsdk1', 0x7640000000, 'subsdk1'),
        ModuleSpec('subsdk2', 0x7680000000, 'subsdk2'),
        ModuleSpec('subsdk3', 0x76C0000000, 'subsdk3'),
    ]
    overrides = {}
    # rtld 0x0: the process entry. rtld 0x1470: the PLT0 lazy-resolution stub reached by `br` from the PLT entries.
    extra_entries = {'rtld': [0x0, 0x1470]}
    patches = None
