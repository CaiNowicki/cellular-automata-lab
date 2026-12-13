"""Interface tests. Pygame runs with a dummy display, so no window opens."""

import os

import pytest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
pygame = pytest.importorskip("pygame")

from automata import CONWAY, HIGHLIFE, Boundary, Grid, Simulation  # noqa: E402
from ui.controller import LabController  # noqa: E402
from ui.pygame_view import CUSTOM_RULE, KEY_BINDINGS, PygameView  # noqa: E402
from ui.widgets import Widget  # noqa: E402


@pytest.fixture
def view():
    v = PygameView(LabController(Simulation(Grid(30, 40))), cell_size=10)
    v.open()
    yield v
    pygame.quit()


def key(view, k, unicode=""):
    view.handle_event(pygame.event.Event(pygame.KEYDOWN, key=k, unicode=unicode, mod=0))


def click(view, pos, button=1):
    view.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=pos, button=button))
    view.handle_event(pygame.event.Event(pygame.MOUSEBUTTONUP, pos=pos, button=button))


def drag(view, points):
    view.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=points[0], button=1))
    for p in points[1:]:
        view.handle_event(pygame.event.Event(pygame.MOUSEMOTION, pos=p, rel=(0, 0),
                                             buttons=(1, 0, 0)))
    view.handle_event(pygame.event.Event(pygame.MOUSEBUTTONUP, pos=points[-1], button=1))


def cell_centre(view, row, col):
    s, rect = view.cell_size, view.layout.grid
    return rect.x + col * s + s // 2, rect.y + row * s + s // 2


def choose(view, dropdown, option):
    click(view, dropdown.rect.center)
    assert dropdown.open
    click(view, dropdown.item_rects()[dropdown.options().index(option)].center)


def test_every_widget_meets_the_widget_interface(view):
    assert all(isinstance(w, Widget) for w in view.widgets)


def test_layout_has_header_grid_panel_and_footer(view):
    lay = view.layout
    assert lay.header.bottom <= lay.grid.top
    assert lay.grid.bottom <= lay.footer.top
    assert lay.panel.left == lay.grid.right
    for control in view.buttons + view.dropdowns:
        assert lay.panel.contains(control.rect)
    assert lay.panel.contains(view.speed_slider.rect)


def test_draw_runs_with_menus_open(view):
    view.simulation.randomize(0.3)
    view.pattern_dropdown.open = True
    view.draw()


def test_click_toggles_and_drag_paints(view):
    click(view, cell_centre(view, 3, 4))
    assert view.simulation.is_alive(3, 4)
    click(view, cell_centre(view, 3, 4))
    assert not view.simulation.is_alive(3, 4)
    drag(view, [cell_centre(view, 5, c) for c in range(6)])
    assert {(5, c) for c in range(6)} <= view.simulation.live_cells()


@pytest.mark.parametrize("k,check", [
    (pygame.K_SPACE, lambda sim, before: sim.running),
    (pygame.K_RIGHT, lambda sim, before: sim.generation == 1),
    (pygame.K_r, lambda sim, before: sim.population > 3),
    (pygame.K_c, lambda sim, before: sim.population == 0),
    (pygame.K_EQUALS, lambda sim, before: sim.speed > before),
    (pygame.K_PLUS, lambda sim, before: sim.speed > before),
    (pygame.K_MINUS, lambda sim, before: sim.speed < before),
])
def test_keyboard_controls(view, k, check):
    sim = view.simulation
    sim.stamp({(0, 0), (0, 1), (0, 2)}, 10, 10)
    before = sim.speed
    key(view, k)
    assert check(sim, before)


def test_every_key_binding_names_a_controller_method():
    for name, args in KEY_BINDINGS.values():
        assert callable(getattr(LabController, name)), name


def test_panel_buttons(view):
    sim = view.simulation
    click(view, view.random_button.rect.center)
    assert sim.population > 0
    click(view, view.play_button.rect.center)
    assert sim.running
    click(view, view.step_button.rect.center)
    assert not sim.running and sim.generation == 1
    click(view, view.clear_button.rect.center)
    assert sim.population == 0
    click(view, view.dead_button.rect.center)
    assert sim.boundary is Boundary.DEAD
    click(view, view.wrap_button.rect.center)
    assert sim.boundary is Boundary.WRAP


def test_speed_slider_sets_speed_across_its_range(view):
    slider = view.speed_slider
    click(view, slider.rect.midleft)
    assert view.simulation.speed == pytest.approx(Simulation.MIN_SPEED)
    click(view, slider.rect.midright)
    assert view.simulation.speed == pytest.approx(Simulation.MAX_SPEED)
    drag(view, [slider.rect.midleft, slider.rect.center])
    assert slider.fraction() == pytest.approx(0.5, abs=0.02)


def test_drag_released_when_pointer_leaves_window(view):
    slider = view.speed_slider
    view.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=slider.rect.center, button=1))
    view.handle_event(pygame.event.Event(pygame.WINDOWLEAVE))
    assert not slider.dragging


def test_pattern_dropdown_places_a_pattern(view):
    choose(view, view.pattern_dropdown, "Glider")
    assert not view.pattern_dropdown.open
    assert view.controller.current_pattern.name == "Glider"
    assert view.simulation.population == 5


def test_open_dropdown_lists_stay_on_screen(view):
    for _ in range(30):  # far more custom rules than the catalogue keeps
        view.controller.rules.add(view.controller.rules.rules[0].from_notation(
            f"B{_ % 8 + 1}/S{_ // 8}"))
    for dropdown in view.dropdowns:
        for rect in dropdown.item_rects():
            assert view.layout.body.contains(rect)


def test_click_outside_an_open_menu_only_closes_it(view):
    click(view, view.pattern_dropdown.rect.center)
    click(view, cell_centre(view, 1, 1))
    assert not view.pattern_dropdown.open
    assert view.simulation.population == 0


def test_rule_dropdown_switches_rules(view):
    choose(view, view.rule_dropdown, "HighLife")
    assert view.simulation.rule is HIGHLIFE


def test_custom_rule_entry(view):
    choose(view, view.rule_dropdown, CUSTOM_RULE)
    assert view.controller.rule_editor.active
    for ch in "B1357/S1357":
        key(view, 0, ch)
    key(view, pygame.K_RETURN)
    assert view.simulation.rule.notation == "B1357/S1357"
    assert "B1357/S1357" in view.rule_dropdown.options()

    key(view, pygame.K_e)
    for ch in "B9":
        key(view, 0, ch)
    key(view, pygame.K_RETURN)
    assert view.controller.rule_editor.active and view.controller.message.is_error
    key(view, pygame.K_ESCAPE)
    assert not view.controller.rule_editor.active
    assert view.running  # Esc cancelled typing; it did not quit


def test_choosing_a_preset_while_typing_ends_typing(view):
    """Regression: typing mode used to stay on and swallow every key."""
    key(view, pygame.K_e)
    choose(view, view.rule_dropdown, "HighLife")
    assert not view.controller.rule_editor.active
    key(view, pygame.K_SPACE)
    assert view.simulation.running


def test_escape_backs_out_one_level_at_a_time(view):
    key(view, pygame.K_e)
    click(view, view.rule_dropdown.rect.center)
    key(view, pygame.K_ESCAPE)
    assert not view.rule_dropdown.open and view.controller.rule_editor.active
    key(view, pygame.K_ESCAPE)
    assert not view.controller.rule_editor.active and view.running
    key(view, pygame.K_ESCAPE)
    assert not view.running


def test_right_click_stamps_without_clearing_or_restarting(view):
    sim = view.simulation
    view.controller.select_pattern("Block")   # places one block, centred
    sim.set_cell(0, 0, True)
    sim.start()
    sim.step()
    click(view, cell_centre(view, 20, 20), button=3)
    assert sim.is_alive(0, 0) is False  # the lone cell died in the step
    assert sim.population == 4 + 4
    assert sim.generation == 1 and sim.running


def test_header_shows_rule(view):
    view.simulation.set_rule(CONWAY)
    assert "Conway's Life" in view._rule_summary() and "B3/S23" in view._rule_summary()
    view.draw()
