'''Line bookmarks in the current view.'''

import pathlib
from unittest.mock import patch

from .. import keys
from .. import views


def _view(lines):
    view = views.TextView(None, None, 'Test', pathlib.Path('log'))
    with patch('curses.newwin'):
        view.layout(5, 30, 0, 0)
    view.set_lines(lines)
    return view


def _press(view, key):
    return view.execute(keys.KEYS_TO_COMMAND[ord(key)])


def test_bookmark_navigation():
    '''Toggle, jump in either direction and wrap around.'''
    with patch.object(views.TextView, 'draw'):
        view = _view([str(i) for i in range(20)])
        assert _press(view, 'j') == 'No bookmarks'
        for offset in (0, 3, 8):
            view.set_v_offset(offset, False)
            assert _press(view, 'B') == f'Bookmarked line {offset}'
        assert _press(view, 'j') == 'Bookmark at line 0'
        assert _press(view, 'J') == 'Bookmark at line 8'
        assert _press(view, 'J') == 'Bookmark at line 3'
        assert _press(view, 'B') == 'Removed bookmark at line 3'
        assert _press(view, 'j') == 'Bookmark at line 8'


def test_bookmarks_follow_source_lines():
    '''A wrapped line has one bookmark, even after filtering and reflow.'''
    with patch.object(views.TextView, 'draw'):
        lines = ['first', 'keep ' + 'x' * 90] + ['keep'] * 12
        view = _view(lines)
        view.set_v_offset(2, False)
        assert _press(view, 'B') == 'Bookmarked line 1'
        view.push_keyword('missing', True)
        assert _press(view, 'B') == 'No line to bookmark'
        assert _press(view, 'j') == 'No visible bookmarks'
        _press(view, 'F')
        _press(view, 'k')
        view.push_keyword('keep', True)
        _press(view, 'G')
        assert _press(view, 'j') == 'Bookmark at line 1'
        assert _press(view, 'B') == 'Removed bookmark at line 1'


def test_bookmarks_are_local_to_the_view():
    '''Keep bookmarks on append and discard those lost on truncation.'''
    with patch.object(views.TextView, 'draw'):
        lines = [str(i) for i in range(20)]
        view = _view(lines)
        view.set_v_offset(7, False)
        _press(view, 'B')
        assert _press(_view(lines), 'j') == 'No bookmarks'
        view.set_lines(lines + ['new'])
        assert _press(view, 'j') == 'Bookmark at line 7'
        view.set_lines(lines[:5])
        assert _press(view, 'j') == 'No bookmarks'
