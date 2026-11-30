"""D26: every Role lands in one of two tabs, so the view never grows past two tabs."""

import pytest

from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.enums.tmux_tabs_state import TmuxTabsState
from celestia.shared.domain.rules.tmux_tabs import (
    FACTORY_TAB,
    LABS_TAB,
    TMUX_TABS_SINCE,
    tab_of,
    tmux_tabs_state,
)
from celestia.shared.domain.types.iterm_tmux_settings import ItermTmuxSettings


@pytest.mark.parametrize(
    "role",
    [Role.PO, Role.ARCHITECT, Role.DELIVERY_MANAGER, Role.REVIEW_LEAD, Role.OPERATIONS_DIRECTOR],
)
def test_should_put_a_shared_role_in_the_factory_tab_when_it_launches(role):
    # Arrange
    expected = FACTORY_TAB

    # Act
    found = tab_of(role)

    # Assert
    assert found == expected


@pytest.mark.parametrize("role", [Role.DEV, Role.VALIDATOR])
def test_should_put_a_lab_role_in_the_labs_tab_when_it_launches(role):
    # Arrange
    expected = LABS_TAB

    # Act
    found = tab_of(role)

    # Assert
    assert found == expected


def test_should_answer_ready_when_the_pair_is_set():
    # Arrange
    settings = ItermTmuxSettings(version="3.7.3", open_tmux_windows_in=2, auto_hide_client_session=True)
    target = tmux_tabs_state

    # Act
    state = target(settings)

    # Assert
    assert state is TmuxTabsState.READY


@pytest.mark.parametrize(
    "settings",
    [
        ItermTmuxSettings(version="3.7.3", open_tmux_windows_in=1, auto_hide_client_session=True),
        ItermTmuxSettings(version="3.7.3", open_tmux_windows_in=None, auto_hide_client_session=True),
        ItermTmuxSettings(version="3.7.3", open_tmux_windows_in=2, auto_hide_client_session=False),
        ItermTmuxSettings(version="3.7.3", open_tmux_windows_in=2, auto_hide_client_session=None),
        ItermTmuxSettings(version="3.6.10", open_tmux_windows_in=1, auto_hide_client_session=None),
        ItermTmuxSettings(version=None, open_tmux_windows_in=1, auto_hide_client_session=None),
        ItermTmuxSettings(version="", open_tmux_windows_in=1, auto_hide_client_session=None),
        ItermTmuxSettings(version="3.x", open_tmux_windows_in=1, auto_hide_client_session=None),
    ],
    ids=[
        "mode-1",
        "mode-absent",
        "auto-hide-off",
        "auto-hide-absent",
        "3.6.10",
        "version-unreadable",
        "version-empty",
        "version-not-a-number",
    ],
)
def test_should_answer_not_set_when_the_pair_is_not_ready(settings):
    # Arrange
    target = tmux_tabs_state

    # Act
    state = target(settings)

    # Assert
    assert state is TmuxTabsState.NOT_SET


@pytest.mark.parametrize("version", ["3.5.10", "3.0.2", "2.9"])
def test_should_answer_no_setting_when_iterm2_is_older_than_3_6(version):
    # Arrange
    settings = ItermTmuxSettings(version=version, open_tmux_windows_in=1, auto_hide_client_session=False)
    target = tmux_tabs_state

    # Act
    state = target(settings)

    # Assert
    assert state is TmuxTabsState.NO_SETTING
    assert TMUX_TABS_SINCE == (3, 6)


def test_should_answer_ready_when_an_old_iterm2_has_the_pair_set():
    # Arrange: the pair is checked first, so a pair that is already on is never told to update the app.
    settings = ItermTmuxSettings(version="3.5.10", open_tmux_windows_in=2, auto_hide_client_session=True)
    target = tmux_tabs_state

    # Act
    state = target(settings)

    # Assert
    assert state is TmuxTabsState.READY
