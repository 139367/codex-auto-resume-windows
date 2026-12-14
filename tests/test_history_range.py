r"""History's date filter takes a span or a range the person chooses (the maintainer 2026-12-15, v0.6.27 final).

The maintainer asked (2026-12-15: "기록에서 최근 24시간 최근7일 최근30일 말고도 사용자가 지정한 값도 가능했으면 좋겠어", and
both shapes when asked which) that History's date filter take a value of the person's own beside All time, Last 24 hours,
Last 7 days and Last 30 days. The date drop-down (gui/DashboardData.cs BuildHistoryFilters) now ends with two more choices:

* Last... - a number (the window's own number field, SoftNumber, 1 to 999) and a unit (hours or days), counted back from
  now as the fixed spans are;
* Date range... - a first and a last calendar day, both inclusive, on this PC's clock, each chosen from a drop-down of days
  written as History writes its dates (yyyy-MM-dd). A first day after the last is refused in the window's way: a line in
  the danger colour says so and the list keeps the last range that could be used - never an exception, never a swap.

Either shows its small inputs in the filter row right after the date drop-down, and hides them when another choice is
picked; the list is filled again as their values change; Clear filters returns to All time, hides them and puts them back
at their defaults (Last 3 days; the last 7 days ending today). Like every filter they hold no setting. The row wraps at
narrow widths and stands mirrored right to left.

Two probes, never on the screen (the window is shown far off it in a frame that is never activated, as
test_history_timeline's are, whose prelude this uses): the standard window's History in English with four recoveries
(1 minute, 1 hour, 2 days and 10 days old), every rule above walked through, and the same window in Arabic for the
mirrored row. Source checks hold the words and the hooks.
"""
from __future__ import annotations

import datetime
import json
from pathlib import Path
import tempfile
import time
import unittest

import guiscan
import srcscan
from test_history_timeline import PRELUDE, compile_window, history_rows, run_probe, snapshot

from codex_auto_resume import l10n, settings

ROOT = Path(__file__).resolve().parents[1]
TYPE = "SettingsForm"
KEYS = ("history.filter.count", "history.filter.days", "history.filter.from", "history.filter.last",
        "history.filter.range", "history.filter.range_refused", "history.filter.to")

HELPERS = r"""
# The answer in UTF-8, so the Arabic words come back as they are.
[Console]::OutputEncoding = $utf8
$spin = $assembly.GetType('CodexAutoResume.SoftNumber', $true).GetField('Spin', $any).GetValue((Field 'historyLastCount'))
function Shown() {
    return ,@([bool](Field 'historyLastCount').Visible, [bool](Field 'historyLastUnit').Visible,
              [bool](Field 'historyFirstDay').Visible, [bool](Field 'historyRangeDash').Visible,
              [bool](Field 'historyLastDay').Visible, [bool](Field 'historyRangeRefused').Visible)
}
function Chosen($name) {
    $combo = Field $name
    if ($combo.SelectedItem -eq $null) { return '' }
    return [string]$choiceType.GetField('Value', $any).GetValue($combo.SelectedItem)
}
function Box($control) { return ,@([int]$control.Left, [int]$control.Right, [int]$control.Top) }
"""

STANDARD = PRELUDE + HELPERS + r"""
$out.date_choices = Values (Field 'historyByDate')
$out.shown_start = Shown
$out.names = @([string]$spin.AccessibleName, [string](Field 'historyLastUnit').AccessibleName,
               [string](Field 'historyFirstDay').AccessibleName, [string](Field 'historyLastDay').AccessibleName)
$out.unit_choices = Values (Field 'historyLastUnit')
$out.unit_words = @(foreach ($item in (Field 'historyLastUnit').Items) { $item.ToString() })
$out.number_range = @([int]$spin.Minimum, [int]$spin.Maximum)
Choose 'historyByDate' 'last'
$out.shown_last = Shown
$out.last_default = @([int]$spin.Value, (Chosen 'historyLastUnit'))
$out.last3days = Ids
$out.clear_last = [bool](Field 'historyFiltersClear').Enabled
$spin.Value = 1; Pump 5; $out.last1day = Ids
# Typed, before the field takes the number: the list follows what is typed.
$spin.Text = '12'; Pump 5; $out.typed12 = Ids
Choose 'historyLastUnit' 'h'; $out.last12hours = Ids
$out.geometry = @((Box (Field 'historyByDate')), (Box (Field 'historyLastCount')), (Box (Field 'historyLastUnit')))
$spin.Value = 5; Pump 5
Choose 'historyByDate' '7'; $out.shown_week = Shown; $out.week = Ids
Choose 'historyByDate' 'last'; $out.kept = @([int]$spin.Value, (Chosen 'historyLastUnit')); $out.kept_ids = Ids
Choose 'historyByDate' 'range'
$out.shown_range = Shown
$out.range_default = @((Chosen 'historyFirstDay'), (Chosen 'historyLastDay'))
$out.day_choices = Values (Field 'historyFirstDay')
$out.day_words = @(foreach ($item in (Field 'historyFirstDay').Items) { $item.ToString() })
$out.last_day_choices = Values (Field 'historyLastDay')
$out.range_week = Ids
$out.range_geometry = @((Box (Field 'historyByDate')), (Box (Field 'historyFirstDay')), (Box (Field 'historyRangeDash')),
                        (Box (Field 'historyLastDay')))
Choose 'historyFirstDay' $env:CAR_DAY_B; Choose 'historyLastDay' $env:CAR_DAY_C; $out.range_bc = Ids
$out.shown_bc = Shown
Choose 'historyFirstDay' $env:CAR_TODAY; Choose 'historyLastDay' $env:CAR_DAY_B
$out.refused = Ids
$out.shown_refused = Shown
$out.refused_text = [string](Field 'historyRangeRefused').Text
$palette = $assembly.GetType('CodexAutoResume.Palette', $true)
$danger = $palette.GetProperty('Danger', $any)
$danger = if ($danger -ne $null) { $danger.GetValue($null) } else { $palette.GetField('Danger', $any).GetValue($null) }
$out.refused_colour = @((Field 'historyRangeRefused').ForeColor.ToArgb(), $danger.ToArgb())
$out.refused_choice = @((Chosen 'historyFirstDay'), (Chosen 'historyLastDay'))
# A new read of the same rows keeps the days chosen and the refusal.
$null = Call 'ApplySnapshot' @((Read-Json 'snapshot.json')); Pump 5
$out.refused_again = @((Chosen 'historyFirstDay'), (Chosen 'historyLastDay'), (Ids))
Choose 'historyLastDay' $env:CAR_TODAY; $out.today = Ids; $out.shown_today = Shown
# Narrow: the row wraps, every input inside it, with the refusal shown (its widest).
Choose 'historyLastDay' $env:CAR_DAY_B
$row = (Field 'historyByDate').Parent
$wide = @([int]$row.Width, [int]$row.Height)
$frame.ClientSize = New-Object Drawing.Size 560, 700
$script:window.ClientSize = $frame.ClientSize
Pump 20
$inside = $true
$lines = @{}
foreach ($control in $row.Controls) {
    if (-not $control.Visible) { continue }
    if ($control.Left -lt 0 -or $control.Right -gt $row.ClientSize.Width) { $inside = $false }
    $lines[[string]$control.Top] = $true
}
$out.narrow = @{ wide = $wide; width = [int]$row.ClientSize.Width; height = [int]$row.Height; inside = $inside; lines = $lines.Count }
$frame.ClientSize = New-Object Drawing.Size 1100, 700
$script:window.ClientSize = $frame.ClientSize
Pump 10
$null = Call 'ClearHistoryFilters' @(); Pump 5
$out.cleared = Ids
$out.shown_cleared = Shown
$out.cleared_date = Chosen 'historyByDate'
$out.cleared_defaults = @([int]$spin.Value, (Chosen 'historyLastUnit'), (Chosen 'historyFirstDay'), (Chosen 'historyLastDay'))
$out.clear_after = [bool](Field 'historyFiltersClear').Enabled
$span = $type.GetMethod('WithinHistorySpan', $any)
$out.span_rule = @(
    [bool]$span.Invoke($null, [object[]]@([double]1000, [double]4600, [double]3600)),
    [bool]$span.Invoke($null, [object[]]@([double]999, [double]4600, [double]3600)),
    [bool]$span.Invoke($null, [object[]]@([double]0, [double]4600, [double]9999)))
$days = $type.GetMethod('WithinHistoryDays', $any)
$d = { param($text) [DateTime]::ParseExact($text, 'yyyy-MM-dd', [Globalization.CultureInfo]::InvariantCulture) }
$out.days_rule = @(
    [bool]$days.Invoke($null, [object[]]@((& $d '2026-03-01'), (& $d '2026-03-01'), (& $d '2026-03-05'))),
    [bool]$days.Invoke($null, [object[]]@((& $d '2026-03-05'), (& $d '2026-03-01'), (& $d '2026-03-05'))),
    [bool]$days.Invoke($null, [object[]]@((& $d '2026-02-28'), (& $d '2026-03-01'), (& $d '2026-03-05'))),
    [bool]$days.Invoke($null, [object[]]@((& $d '2026-03-06'), (& $d '2026-03-01'), (& $d '2026-03-05'))))
$frame.Close()
$frame.Dispose()
$out | ConvertTo-Json -Depth 6 -Compress
"""

MIRRORED = PRELUDE + HELPERS + r"""
Choose 'historyByDate' 'last'
$out.geometry = @((Box (Field 'historyByDate')), (Box (Field 'historyLastCount')), (Box (Field 'historyLastUnit')))
Choose 'historyByDate' 'range'
$out.range_geometry = @((Box (Field 'historyByDate')), (Box (Field 'historyFirstDay')), (Box (Field 'historyRangeDash')),
                        (Box (Field 'historyLastDay')))
$out.names = @([string]$spin.AccessibleName, [string](Field 'historyLastUnit').AccessibleName,
               [string](Field 'historyFirstDay').AccessibleName, [string](Field 'historyLastDay').AccessibleName)
$out.date_words = @(foreach ($item in (Field 'historyByDate').Items) { $item.ToString() })
$frame.Close()
$frame.Dispose()
$out | ConvertTo-Json -Depth 6 -Compress
"""


def day(stamp: float) -> str:
    return datetime.datetime.fromtimestamp(stamp).date().isoformat()


class _Probe(unittest.TestCase):
    language = "en"
    script = STANDARD

    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        work = Path(cls.folder.name)
        now = time.time()
        cls.now = now
        cls.rows = history_rows(now)
        (work / "snapshot.json").write_text(json.dumps(snapshot(now, cls.rows), ensure_ascii=False), encoding="utf-8")
        (work / "schema.json").write_text(json.dumps(settings.describe(), ensure_ascii=False), encoding="utf-8")
        (work / "settings.json").write_text(json.dumps(settings.defaults(), ensure_ascii=False), encoding="utf-8")
        cls.catalog = l10n.catalog(cls.language)
        reply = {"ok": True, "language": cls.language, "strings": cls.catalog, "endonyms": dict(l10n.ENDONYMS),
                 "preference": cls.language, "system_language": cls.language}
        (work / "strings.json").write_text(json.dumps(reply, ensure_ascii=False), encoding="utf-8")
        exe = work / "CodexAutoResumeSettings.exe"
        compile_window(exe, advanced=False)
        script = work / "probe.ps1"
        script.write_text(cls.script, encoding="utf-8")
        cls.today = datetime.date.today()
        cls.days = {key[0]: day(found["detected_at"]) for found in cls.rows for key in [found["interruption_id"]]}
        env = {"CAR_EXE": str(exe), "CAR_WORK": str(work), "CAR_TODAY": cls.today.isoformat(),
               "CAR_DAY_B": cls.days["b"], "CAR_DAY_C": cls.days["c"]}
        cls.result = run_probe(script, env, 600)
        out = cls.result.stdout.strip()
        cls.answer = json.loads(out.splitlines()[-1]) if cls.result.returncode == 0 and out else {}

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def setUp(self):
        if not self.answer:
            self.fail("the probe did not run: " + (self.result.stderr or self.result.stdout)[-3000:])

    def between(self, first: str, last: str) -> list:
        """The rows, newest first, whose day is from `first` to `last`, both inclusive."""
        return [key for key in ("e", "a", "c", "b") if first <= self.days[key] <= last]


class ChosenSpanTests(_Probe):
    """The English window: Last... and Date range... walked through."""

    def test_the_date_filter_offers_last_and_date_range_after_its_fixed_spans(self):
        self.assertEqual(self.answer["date_choices"], ["", "1", "7", "30", "last", "range"])
        self.assertEqual(self.answer["unit_choices"], ["h", "d"])
        self.assertEqual(self.answer["unit_words"], [self.catalog["own.unit.h"], self.catalog["history.filter.days"]])
        self.assertEqual(self.answer["number_range"], [1, 999])

    def test_every_new_input_has_its_name_for_the_keyboard_and_screen_readers(self):
        self.assertEqual(self.answer["names"], [self.catalog["history.filter.count"], self.catalog["own.unit"],
                                                self.catalog["history.filter.from"], self.catalog["history.filter.to"]])

    def test_the_inputs_show_only_while_their_choice_is_chosen(self):
        # Shown(): number, unit, first day, dash, last day, refusal.
        self.assertEqual(self.answer["shown_start"], [False] * 6)
        self.assertEqual(self.answer["shown_last"], [True, True, False, False, False, False])
        self.assertEqual(self.answer["shown_week"], [False] * 6)
        self.assertEqual(self.answer["shown_range"], [False, False, True, True, True, False])
        self.assertEqual(self.answer["shown_cleared"], [False] * 6)

    def test_last_starts_at_three_days_and_counts_back_from_now(self):
        self.assertEqual(self.answer["last_default"], [3, "d"])
        self.assertEqual(self.answer["last3days"], ["e", "a", "c"])
        self.assertTrue(self.answer["clear_last"], "Clear filters is offered while Last... narrows the list")
        self.assertEqual(self.answer["last1day"], ["e", "a"])
        self.assertEqual(self.answer["last12hours"], ["e", "a"])

    def test_the_list_follows_the_number_as_it_is_typed(self):
        self.assertEqual(self.answer["typed12"], ["e", "a", "c", "b"])

    def test_another_choice_and_back_keeps_the_persons_number_and_unit(self):
        self.assertEqual(self.answer["week"], ["e", "a", "c"])
        self.assertEqual(self.answer["kept"], [5, "h"])
        self.assertEqual(self.answer["kept_ids"], ["e", "a"])

    def test_the_range_starts_at_the_last_seven_days_ending_today(self):
        today = self.today
        self.assertEqual(self.answer["range_default"], [(today - datetime.timedelta(days=6)).isoformat(), today.isoformat()])
        self.assertEqual(self.answer["range_week"], self.between((today - datetime.timedelta(days=6)).isoformat(),
                                                                 today.isoformat()))

    def test_the_days_offered_reach_back_a_month_to_today_written_as_history_writes_dates(self):
        days = self.answer["day_choices"]
        self.assertEqual(days[-1], self.today.isoformat())
        self.assertEqual(days[0], (self.today - datetime.timedelta(days=30)).isoformat(), "the oldest row is 10 days old")
        self.assertEqual(len(days), 31)
        self.assertEqual(days, sorted(days), "oldest first")
        self.assertEqual(self.answer["day_words"], days)
        self.assertEqual(self.answer["last_day_choices"], days)

    def test_both_days_of_a_range_are_inside_it(self):
        self.assertEqual(self.answer["range_bc"], self.between(self.days["b"], self.days["c"]))
        self.assertIn("b", self.answer["range_bc"])
        self.assertIn("c", self.answer["range_bc"])
        self.assertEqual(self.answer["today"], self.between(self.today.isoformat(), self.today.isoformat()))
        self.assertIn("e", self.answer["today"])
        self.assertEqual(self.answer["shown_today"], [False, False, True, True, True, False], "the refusal gone again")

    def test_a_first_day_after_the_last_is_refused_and_the_list_keeps_the_last_range_that_could_be_used(self):
        self.assertEqual(self.answer["refused_choice"], [self.today.isoformat(), self.days["b"]], "never swapped")
        self.assertEqual(self.answer["refused"], self.answer["range_bc"])
        self.assertEqual(self.answer["shown_bc"][5], False)
        self.assertEqual(self.answer["shown_refused"], [False, False, True, True, True, True])
        self.assertEqual(self.answer["refused_text"], self.catalog["history.filter.range_refused"])
        colour, danger = self.answer["refused_colour"]
        self.assertEqual(colour, danger, "said in the danger colour, as the window refuses a value")
        self.assertEqual(self.answer["refused_again"], [self.today.isoformat(), self.days["b"], self.answer["range_bc"]],
                         "a new read changes neither day nor the list")

    def test_clear_filters_returns_to_all_time_hides_the_inputs_and_puts_back_their_defaults(self):
        today = self.today
        self.assertEqual(self.answer["cleared"], ["e", "a", "c", "b"])
        self.assertEqual(self.answer["cleared_date"], "")
        self.assertEqual(self.answer["cleared_defaults"],
                         [3, "d", (today - datetime.timedelta(days=6)).isoformat(), today.isoformat()])
        self.assertFalse(self.answer["clear_after"])

    def test_the_inputs_stand_right_after_the_date_drop_down_on_its_line(self):
        date, number, unit = self.answer["geometry"]
        self.assertGreaterEqual(number[0], date[1])
        self.assertGreaterEqual(unit[0], number[1])
        self.assertEqual({date[2], number[2], unit[2]}, {date[2]}, "one line at 1100 px")
        date, first, dash, last = self.answer["range_geometry"]
        self.assertGreaterEqual(first[0], date[1])
        self.assertGreaterEqual(dash[0], first[1])
        self.assertGreaterEqual(last[0], dash[1])

    def test_a_narrow_window_wraps_the_row_with_every_input_inside_it(self):
        narrow = self.answer["narrow"]
        self.assertTrue(narrow["inside"], narrow)
        self.assertGreater(narrow["lines"], 1, narrow)
        self.assertGreater(narrow["height"], narrow["wide"][1], "taller once wrapped")

    def test_the_span_and_day_rules(self):
        self.assertEqual(self.answer["span_rule"], [True, False, False])
        self.assertEqual(self.answer["days_rule"], [True, True, False, False])


class MirroredTests(_Probe):
    """The Arabic window: the row stands right to left, the inputs to the left of the date drop-down."""

    language = "ar"
    script = MIRRORED

    def test_the_inputs_follow_the_drop_down_right_to_left(self):
        date, number, unit = self.answer["geometry"]
        self.assertLessEqual(number[1], date[0])
        self.assertLessEqual(unit[1], number[0])
        date, first, dash, last = self.answer["range_geometry"]
        self.assertLessEqual(first[1], date[0])
        self.assertLessEqual(dash[1], first[0])
        self.assertLessEqual(last[1], dash[0])

    def test_its_words_are_arabic(self):
        self.assertEqual(self.answer["names"], [self.catalog["history.filter.count"], self.catalog["own.unit"],
                                                self.catalog["history.filter.from"], self.catalog["history.filter.to"]])
        self.assertEqual(self.answer["date_words"][-2:], [self.catalog["history.filter.last"],
                                                          self.catalog["history.filter.range"]])


class SourceTests(unittest.TestCase):
    def test_every_new_word_is_in_every_catalog_and_both_copies_and_translated(self):
        english = l10n.catalog("en")
        locales = sorted(name for name in srcscan.tracked()
                         if name.startswith("src/%s/locales/" % srcscan.PACKAGE) and name.endswith(".json"))
        self.assertEqual(len(locales), 22)
        for name in locales:
            path = ROOT / name
            locale = path.stem
            catalog = json.loads(path.read_text(encoding="utf-8"))
            copy = json.loads((ROOT / "rust" / "crates" / "car-words" / "locales" / path.name).read_text(encoding="utf-8"))
            for key in KEYS:
                with self.subTest(locale=locale, key=key):
                    self.assertTrue(catalog.get(key, "").strip())
                    self.assertEqual(copy.get(key), catalog[key])
                    if locale != "en" and key != "history.filter.days":
                        self.assertNotEqual(catalog[key], english[key], "a translation, not the English")
        whole = guiscan.whole()
        for key in KEYS:
            self.assertIn('S("%s"' % key, whole)

    def test_the_inputs_are_the_windows_own_controls_and_hold_no_setting(self):
        body = guiscan.member_body(TYPE, "BuildHistoryDateInputs")
        self.assertIn("historyLastCount = new SoftNumber();", body)
        for name in ("historyLastUnit", "historyFirstDay", "historyLastDay"):
            self.assertIn("%s = HistoryFilter(" % name, body, "one of the row's own drop-downs")
        self.assertNotIn("new SoftCombo()", body)
        self.assertNotIn("DateTimePicker", guiscan.whole())
        self.assertIn("historyRangeRefused.ForeColor = Palette.Danger;", body)
        for member in ("BuildHistoryDateInputs", "HistoryDateDefaults", "HistoryLastChanged", "ShowHistoryDateInputs",
                       "HistoryRangeUsed", "HistoryDayChoices"):
            with self.subTest(member):
                text = guiscan.member_body(TYPE, member)
                self.assertNotIn("CallAsync(", text, "a view of the list: nothing is sent or kept")
                self.assertNotIn("Call(", text)

    def test_building_the_inputs_fills_nothing_and_clear_filters_puts_back_their_defaults(self):
        defaults = guiscan.member_body(TYPE, "HistoryDateDefaults")
        self.assertLess(defaults.index("historyChoosing = true;"), defaults.index("historyLastCount.Spin.Value"))
        self.assertIn("HistoryDateDefaults();", guiscan.member_body(TYPE, "ClearHistoryFilters"))
        self.assertIn("BuildHistoryDateInputs();", guiscan.member_body(TYPE, "BuildHistoryFilters"))
        self.assertIn("ShowHistoryDateInputs();", guiscan.member_body(TYPE, "HistoryFiltersChanged"))

    def test_its_sizes_scale_with_the_display(self):
        body = guiscan.member_body(TYPE, "BuildHistoryDateInputs")
        self.assertIn("historyLastCount.Width = Px(76);", body)
        self.assertNotIn("new Padding(6", body)
        self.assertNotIn(".Width = 7", body)


if __name__ == "__main__":
    unittest.main()
