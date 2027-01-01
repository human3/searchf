'''Unit tests for keys'''

import time
import curses
from types import SimpleNamespace
from unittest.mock import Mock, patch

from .. import keys
from .. import enums


class MouseProvider:
    '''Class providing a getmouse() function similar to curses.getmouse().'''
    def getmouse(self):
        '''Mocks curses.getmouse().'''
        assert False  # pragma: no cover


def test_processor():
    '''Test keys.Processor'''
    proc = keys.Processor(keys.Provider([ord('a')]), MouseProvider())
    assert proc
    assert ord('a') == proc.get().key


def _mouse_event(state):
    mouse = Mock()
    mouse.getmouse.return_value = (0, 0, 0, 0, state)
    return keys.Processor(keys.Provider([curses.KEY_MOUSE]), mouse).get()


def test_legacy_mouse_wheel():
    '''ncurses mouse ABI 1 as used by older macOS Python installers.'''
    legacy = SimpleNamespace(
        KEY_MOUSE=curses.KEY_MOUSE, BUTTON4_PRESSED=0x80000,
        BUTTON2_PRESSED=0x80, REPORT_MOUSE_POSITION=0x8000000,
        BUTTON_CTRL=0x1000000, BUTTON_SHIFT=0x2000000, BUTTON_ALT=0x4000000)
    with patch.object(keys, 'curses', legacy):
        assert _mouse_event(0x80000).cmd == enums.Command.GO_UP
        assert _mouse_event(0x80).cmd == enums.Command.GO_DOWN
        assert _mouse_event(0x8000000).cmd == enums.Command.GO_DOWN
        assert _mouse_event(0x100).is_poll()  # BUTTON2_CLICKED


def test_mouse_wheel():
    '''Prefer the native button 5 mask, including with modifier keys.'''
    modern = SimpleNamespace(
        KEY_MOUSE=curses.KEY_MOUSE, BUTTON4_PRESSED=0x10000,
        BUTTON5_PRESSED=0x200000, BUTTON_CTRL=0x2000000,
        BUTTON_SHIFT=0x4000000, BUTTON_ALT=0x8000000)
    with patch.object(keys, 'curses', modern):
        assert _mouse_event(0x10000).cmd == enums.Command.GO_UP
        assert _mouse_event(0x200000).cmd == enums.Command.GO_DOWN
        assert _mouse_event(0x200000 | modern.BUTTON_CTRL).cmd == \
            enums.Command.GO_DOWN
        assert _mouse_event(0x10000000).is_poll()  # Mouse motion
        assert _mouse_event(0x40).is_poll()  # BUTTON2_PRESSED
        del modern.BUTTON5_PRESSED
        assert _mouse_event(0x200000).cmd == enums.Command.GO_DOWN


def test_process():
    '''Test keys.Process'''
    proc = keys.Processor(keys.Provider([]), MouseProvider())
    assert proc

    key = proc.process(-1)
    assert key.key == -1

    key = proc.process(ord('a'))
    assert key.key == ord('a')
    key = proc.process(ord('A'))
    assert key.key == ord('A')

    for k in '\x1b[1;2C':
        key = proc.process(ord(k))
        assert key.key == -1 or key.cmd == enums.Command.GO_SRIGHT

    key = proc.process(ord('A'))
    assert key.key == ord('A')

    for k in '\x1b[1;2C':
        key = proc.process(ord(k))
        assert key.key == -1 or key.cmd == enums.Command.GO_SRIGHT

    for k in '\x1bZ\x1b':
        key = proc.process(ord(k))
        assert key.key == -1

    # Make sure we spit out ESC if polling right after escaping
    key = proc.process(27)
    assert key.key == keys.POLL
    key = proc.process(-1)
    assert key.key == curses.ascii.ESC

    # Make sure we spit out UNMAP if polling in middle of unrecognize seq
    key = proc.process(27)
    assert key.key == keys.POLL
    key = proc.process(ord('['))
    assert key.key == keys.POLL
    key = proc.process(-1)
    assert key.key == keys.UNMAP

    # Make sure we timeout while escaping
    keys.ESCAPE_TIMEOUT = 0.01
    key = proc.process(27)
    assert key.key == -1
    time.sleep(0.05)
    key = proc.process(ord('A'))
    assert key.key == ord('A')
