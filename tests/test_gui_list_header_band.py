r"""PROBE (seat hdr2, scratch): what the History/Pending list's column-header band holds through real page switches.

Not a test yet: one run per (locale, theme) prints what it read. The real window, cloaked, its snapshot answered from the
pictures' pinned answers with History's rows made many (a scroll bar) or few; switches made while the Dashboard loads,
as the rows arrive, after the load, and with History's rows changed while it was out of sight. For every switch: the
order of paints (which window, nested in which), the header moved or the list resized inside the list's own paint, and
the header band read back from the window's own surface at the end of the switch's pass and on every pumped turn after.

GUI test module (it shows a window, cloaked): run on its own, through gui_lock.sh.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
for _path in (str(ROOT / "src"), str(ROOT / "build"), str(ROOT / "tests")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import guiscan  # noqa: E402

CSC = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Microsoft.NET" / "Framework64" / "v4.0.30319" / "csc.exe"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


PROBE = r"""
using System;
using System.Collections.Generic;
using System.Drawing;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Windows.Forms;

namespace CodexAutoResume
{
    internal static class HeaderBandProbe
    {
        [STAThread]
        internal static int Main(string[] argv)
        {
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            Application.SetUnhandledExceptionMode(UnhandledExceptionMode.ThrowException);
            try { return SettingsForm.HeaderBandRun(argv[0], argv[1], argv[2], argv[3]); }
            catch (Exception e) { File.WriteAllText(argv[1], "{\"error\":" + Json.Write(e.ToString()) + "}"); return 3; }
        }
    }

    internal sealed partial class SettingsForm
    {
        [DllImport("user32.dll", EntryPoint = "ShowWindow")] private static extern bool HbShow(IntPtr h, int command);
        [DllImport("user32.dll", EntryPoint = "GetWindowLongPtrW")] private static extern IntPtr HbGetLong(IntPtr h, int index);
        [DllImport("user32.dll", EntryPoint = "SetWindowLongPtrW")] private static extern IntPtr HbSetLong(IntPtr h, int index, IntPtr value);
        [DllImport("user32.dll", EntryPoint = "GetParent")] private static extern IntPtr HbParent(IntPtr h);
        private delegate IntPtr HbProc(int code, IntPtr w, IntPtr l);
        [DllImport("user32.dll", EntryPoint = "SetWindowsHookExW")] private static extern IntPtr HbHook(int id, HbProc proc, IntPtr module, uint thread);
        [DllImport("user32.dll", EntryPoint = "UnhookWindowsHookEx")] private static extern bool HbUnhook(IntPtr hook);
        [DllImport("user32.dll", EntryPoint = "CallNextHookEx")] private static extern IntPtr HbNext(IntPtr hook, int code, IntPtr w, IntPtr l);
        [DllImport("kernel32.dll", EntryPoint = "GetCurrentThreadId")] private static extern uint HbThread();
        [StructLayout(LayoutKind.Sequential)] private struct HbSent { public IntPtr LParam, WParam; public uint Message; public IntPtr Window; }
        [StructLayout(LayoutKind.Sequential)] private struct HbSentRet { public IntPtr Result, LParam, WParam; public uint Message; public IntPtr Window; }
        [DllImport("dwmapi.dll", EntryPoint = "DwmSetWindowAttribute")] private static extern int HbCloak(IntPtr h, int attribute, ref int value, int size);
        [DllImport("user32.dll", EntryPoint = "SetWindowPos")] private static extern bool HbPlace(IntPtr h, IntPtr after, int x, int y, int cx, int cy, int flags);
        [DllImport("user32.dll", EntryPoint = "GetDC")] private static extern IntPtr HbDC(IntPtr h);
        [DllImport("user32.dll", EntryPoint = "ReleaseDC")] private static extern int HbRelease(IntPtr h, IntPtr dc);
        [DllImport("gdi32.dll", EntryPoint = "BitBlt")] private static extern bool HbBlt(IntPtr to, int x, int y, int w, int h, IntPtr from, int fx, int fy, int rop);
        [DllImport("user32.dll", EntryPoint = "SendMessageW")] private static extern IntPtr HbSend(IntPtr h, int message, IntPtr w, IntPtr l);
        [StructLayout(LayoutKind.Sequential)] private struct HbRect { public int Left, Top, Right, Bottom; }
        [DllImport("user32.dll", EntryPoint = "GetUpdateRect")] private static extern bool HbUpdate(IntPtr h, out HbRect rect, bool erase);
        [DllImport("user32.dll", EntryPoint = "IsWindowVisible")] private static extern bool HbVisible(IntPtr h);

        private static void HbPump(int ms, Func<bool> until, Action each)
        {
            var all = System.Diagnostics.Stopwatch.StartNew();
            while (all.ElapsedMilliseconds < ms)
            {
                Application.DoEvents();
                if (each != null) each();
                if (until != null && until()) return;
                Thread.Sleep(4);
            }
        }

        private static void HbLists(Control parent, List<SoftList> into)
        {
            foreach (Control child in parent.Controls)
            {
                var list = child as SoftList;
                if (list != null) into.Add(list);
                HbLists(child, into);
            }
        }

        private static bool HbComposited(IntPtr window)
        {
            for (IntPtr up = HbParent(window); up != IntPtr.Zero; up = HbParent(up))
                if ((HbGetLong(up, -20).ToInt64() & 0x02000000) != 0) return true;
            return false;
        }

        // What a window is to the probe: a list, a list's header, the page host, or another.
        private static string HbKind(SettingsForm form, IntPtr window)
        {
            var list = Control.FromHandle(window) as SoftList;
            if (list != null) return "list:" + (list == form.historyList ? "history" : list == form.pendingList ? "pending" : "other");
            IntPtr parent = HbParent(window);
            var owner = parent == IntPtr.Zero ? null : Control.FromHandle(parent) as SoftList;
            if (owner != null && HbSend(parent, 0x101F, IntPtr.Zero, IntPtr.Zero) == window)
                return "header:" + (owner == form.historyList ? "history" : owner == form.pendingList ? "pending" : "other");
            if (window == form.pageHost.Handle) return "pagehost";
            return "other";
        }

        // The share of each shown list's header band (its header's place inside its clip) that is pure black on the
        // window's own surface now (its window DC read back; no screen), -1 where it cannot be read.
        private static Dictionary<string, object> HbHeads(SettingsForm form)
        {
            var heads = new Dictionary<string, object>();
            var lists = new List<SoftList>();
            HbLists(form, lists);
            foreach (SoftList list in lists)
            {
                if (!list.IsHandleCreated || !HbVisible(list.Handle) || list.Parent == null) continue;
                Rectangle header = list.HeaderBounds;
                if (header.IsEmpty) continue;
                Rectangle clip = form.RectangleToClient(list.Parent.RectangleToScreen(list.Parent.ClientRectangle));
                Rectangle band = form.RectangleToClient(list.RectangleToScreen(header));
                band.Intersect(clip);
                if (band.Width <= 0 || band.Height <= 0) continue;
                string name = list == form.historyList ? "history" : list == form.pendingList ? "pending" : "other";
                heads[name] = HbBlack(form, band);
            }
            return heads;
        }

        private static double HbBlack(SettingsForm form, Rectangle band)
        {
            using (var shot = new System.Drawing.Bitmap(band.Width, band.Height, System.Drawing.Imaging.PixelFormat.Format32bppRgb))
            {
                using (Graphics g = Graphics.FromImage(shot))
                {
                    IntPtr into = g.GetHdc();
                    IntPtr from = HbDC(form.Handle);
                    try { HbBlt(into, 0, 0, band.Width, band.Height, from, band.Left, band.Top, 0x00CC0020); }
                    finally { HbRelease(form.Handle, from); g.ReleaseHdc(into); }
                }
                var data = shot.LockBits(new Rectangle(Point.Empty, band.Size), System.Drawing.Imaging.ImageLockMode.ReadOnly,
                                         System.Drawing.Imaging.PixelFormat.Format32bppRgb);
                int black = 0, all = 0;
                try
                {
                    var row = new int[band.Width];
                    for (int y = 0; y < band.Height; y++)
                    {
                        Marshal.Copy(new IntPtr(data.Scan0.ToInt64() + (long)y * data.Stride), row, 0, band.Width);
                        for (int x = 0; x < band.Width; x++)
                        {
                            all++;
                            int c = row[x] & 0xFFFFFF;
                            if (((c >> 16) & 0xFF) <= 8 && ((c >> 8) & 0xFF) <= 8 && (c & 0xFF) <= 8) black++;
                        }
                    }
                }
                finally { shot.UnlockBits(data); }
                return all == 0 ? -1.0 : (double)black / all;
            }
        }

        private static void HbTheme(object value, string theme)
        {
            var map = value as Dictionary<string, object>;
            if (map != null)
            {
                foreach (string key in new List<string>(map.Keys))
                {
                    if (key == "theme" && map[key] is string) map[key] = theme;
                    else HbTheme(map[key], theme);
                }
                return;
            }
            var list = value as List<object>;
            if (list != null) foreach (object one in list) HbTheme(one, theme);
        }

        // History's rows made `count` long from the pinned ones, each a record of its own.
        private static void HbRows(Dictionary<string, object> reply, int count)
        {
            var rows = reply == null ? null : Items(reply, "history");
            if (rows == null || rows.Count == 0) return;
            var made = new List<object>();
            for (int i = 0; i < count; i++)
            {
                var row = new Dictionary<string, object>((Dictionary<string, object>)rows[i % rows.Count]);
                row["interruption_id"] = Str(row, "interruption_id") + "-" + i.ToString(System.Globalization.CultureInfo.InvariantCulture);
                made.Add(row);
            }
            reply["history"] = made;
        }

        internal static int HeaderBandRun(string answersPath, string outPath, string theme, string home)
        {
            Theme.Opened = theme;
            Design.Opened = "soft";
            Palette.AdoptDesign("soft");
            Palette.Adopt(Theme.Current(theme));
            var job = Json.Parse(File.ReadAllText(answersPath, new UTF8Encoding(false))) as Dictionary<string, object>;
            renderAnswers = Items(job, "answers");
            foreach (object item in renderAnswers) HbTheme(item, theme);
            UiFaults.Follow(home, null);
            var snapshotGo = new ManualResetEvent(false);
            int rowsNow = 60;
            PersistentBridge.Answers = delegate(string command, string argument)
            {
                if (command != "dashboard") return RenderAnswer(command, argument);
                snapshotGo.WaitOne(60000);
                var reply = RenderAnswer(command, argument);
                HbRows(reply, Volatile.Read(ref rowsNow));
                return reply;
            };
            DialogAnswers = delegate { return false; };
            string nowhere = Path.Combine(Path.GetTempPath(), "car-header-band-nowhere");
            var form = new SettingsForm(new PersistentBridge(nowhere, new Bridge(nowhere)), RenderAnswer("strings", null), null);
            form.StartPosition = FormStartPosition.Manual;
            form.Location = new Point(-30000, -30000);
            form.placedBounds = Rectangle.Empty;
            var said = new Dictionary<string, object>();
            IntPtr h = form.Handle;
            HbSetLong(h, -20, (IntPtr)(HbGetLong(h, -20).ToInt64() | 0x80 | 0x08000000));       // tool window, no activate
            int cloak = 1;
            bool cloaked = HbCloak(h, 13, ref cloak, 4) == 0;                                     // DWMWA_CLOAK
            form.OnLoad(EventArgs.Empty);
            HbShow(h, 4);
            form.OnShown(EventArgs.Empty);
            form.placedBounds = Rectangle.Empty;
            HbPump(20000, delegate { return form.settingsRead; }, null);
            if (cloaked)
            {
                Point at = Screen.PrimaryScreen.WorkingArea.Location;
                HbPlace(h, IntPtr.Zero, at.X, at.Y, 0, 0, 0x0001 | 0x0004 | 0x0010);
            }
            HbPump(600, null, null);
            said["cloaked"] = cloaked;
            said["theme"] = Palette.Theme;
            said["mirrored"] = Mirror.Of(form);

            var steps = new List<object>();
            Dictionary<string, object> step = null;
            var stack = new List<string>();
            HbProc before = delegate(int code, IntPtr w, IntPtr l)
            {
                try
                {
                    if (code >= 0 && step != null)
                    {
                        var sent = (HbSent)Marshal.PtrToStructure(l, typeof(HbSent));
                        if (sent.Message == 0x000F || sent.Message == 0x0047 || sent.Message == 0x0005 || sent.Message == 0x0318)
                        {
                            string kind = HbKind(form, sent.Window);
                            if (kind != "other")
                            {
                                bool composited = HbComposited(sent.Window);
                                string inside = stack.Count == 0 ? "" : stack[stack.Count - 1];
                                string what = (sent.Message == 0x000F ? "paint" : sent.Message == 0x0047 ? "moved" :
                                               sent.Message == 0x0005 ? "size" : "print") + " " + kind +
                                              (composited ? " C" : "") + (inside != "" ? " in " + inside : "");
                                if (sent.Message == 0x000F && kind.StartsWith("header"))
                                {
                                    HbRect r;
                                    what += HbUpdate(sent.Window, out r, false) ? " waits " + r.Left + "," + r.Top + "," + r.Right + "," + r.Bottom : " waits none";
                                }
                                ((List<object>)step["seq"]).Add(what);
                            }
                            if (sent.Message == 0x000F) stack.Add(kind);
                        }
                    }
                }
                catch (Exception e) { said["hook_error"] = e.ToString(); }
                return HbNext(IntPtr.Zero, code, w, l);
            };
            HbProc after = delegate(int code, IntPtr w, IntPtr l)
            {
                try
                {
                    if (code >= 0 && step != null)
                    {
                        var sent = (HbSentRet)Marshal.PtrToStructure(l, typeof(HbSentRet));
                        if (sent.Message == 0x000F && stack.Count > 0) stack.RemoveAt(stack.Count - 1);
                        if (sent.Message == 0x007D && sent.Window == form.pageHost.Handle && sent.WParam.ToInt64() == -20)
                        {
                            bool on = (HbGetLong(sent.Window, -20).ToInt64() & 0x02000000) != 0;
                            ((List<object>)step["seq"]).Add(on ? "PASS BEGINS" : "PASS ENDS");
                            if (!on) ((List<object>)step["pass_end"]).Add(HbHeads(form));
                        }
                    }
                }
                catch (Exception e) { said["hook_error"] = e.ToString(); }
                return HbNext(IntPtr.Zero, code, w, l);
            };
            IntPtr hooked = HbHook(4, before, IntPtr.Zero, HbThread());
            IntPtr hookedAfter = HbHook(12, after, IntPtr.Zero, HbThread());
            said["hooked"] = hooked != IntPtr.Zero && hookedAfter != IntPtr.Zero;
            Func<string, Dictionary<string, object>> begin = delegate(string name)
            {
                var one = new Dictionary<string, object>();
                one["step"] = name;
                one["snapshot"] = form.snapshot != null;
                one["seq"] = new List<object>();
                one["pass_end"] = new List<object>();
                one["reads"] = new List<object>();
                one["max"] = new Dictionary<string, object>();
                return one;
            };
            Action read = delegate
            {
                if (step == null) return;
                var heads = HbHeads(form);
                var max = (Dictionary<string, object>)step["max"];
                foreach (var pair in heads)
                {
                    object was;
                    double now = (double)pair.Value;
                    if (!max.TryGetValue(pair.Key, out was) || (double)was < now) max[pair.Key] = now;
                }
                var reads = (List<object>)step["reads"];
                if (reads.Count < 400) reads.Add(heads);
            };
            Action<string, string, int> press = delegate(string name, string page, int pump)
            {
                step = begin(name);
                step["built_before"] = form.pages.ContainsKey(page);
                try { form.navButtons[page].PerformClick(); }
                catch (Exception e) { step["click_error"] = e.ToString(); }
                step["shown"] = form.currentPage;
                read();
                HbPump(pump, null, read);
                steps.Add(step);
                step = null;
            };
            Action<string, Func<bool>, int> wait = delegate(string name, Func<bool> until, int pump)
            {
                step = begin(name);
                HbPump(20000, until, read);
                HbPump(pump, null, read);
                steps.Add(step);
                step = null;
            };
            Func<bool> settled = delegate { return form.snapshot != null && form.bridge.InFlight == 0 && !form.refreshing; };
            try
            {
                // 1. While the Dashboard loads: History built in the press, its skeleton waiting.
                press("loading: history", "history", 700);
                // 2. The rows arrive while History shows its skeleton (60 rows: a scroll bar).
                snapshotGo.Set();
                wait("rows arrive on history", settled, 900);
                // 3. After the load.
                press("loaded: pending", "pending", 500);
                press("loaded: history", "history", 500);
                press("loaded: pending 2", "pending", 500);
                // 4. History's rows changed while it is out of sight (few: its scroll bar goes), written in the switch.
                Volatile.Write(ref rowsNow, 3);
                step = begin("refresh: 3 rows");
                form.RefreshNow();
                HbPump(20000, settled, read);
                steps.Add(step);
                step = null;
                press("loaded: history, rows changed (3)", "history", 500);
                press("loaded: pending 3", "pending", 500);
                Volatile.Write(ref rowsNow, 60);
                step = begin("refresh: 60 rows");
                form.RefreshNow();
                HbPump(20000, settled, read);
                steps.Add(step);
                step = null;
                press("loaded: history, rows changed (60)", "history", 500);
                // 5. Every other page made ready ahead (as the idle turns do), then the switches again.
                step = begin("prepare the rest");
                int turns = 0;
                while (turns++ < 4000 && form.PrepareNext()) HbPump(5, null, null);
                steps.Add(step);
                step = null;
                press("prepared: statistics", "statistics", 400);
                press("prepared: pending", "pending", 500);
                press("prepared: history", "history", 500);
            }
            finally { HbUnhook(hooked); HbUnhook(hookedAfter); snapshotGo.Set(); }
            GC.KeepAlive(before);
            GC.KeepAlive(after);
            said["steps"] = steps;
            form.Close();
            form.Dispose();
            File.WriteAllText(outPath, Json.Write(said), new UTF8Encoding(false));
            return 0;
        }
    }
}
"""


_BUILT = {}


def _probe_built():
    if not _BUILT:
        import advanced_shots
        folder = tempfile.TemporaryDirectory(prefix="car-header-band-")
        work = Path(folder.name)
        answers = {}
        for locale in ("en", "ar"):
            read, _envelope = advanced_shots.read_answers("standard", "base", locale)
            answers[locale] = work / ("answers-%s.json" % locale)
            answers[locale].write_text(json.dumps(advanced_shots.form_answers(read), ensure_ascii=False), encoding="utf-8")
        probe = work / "HeaderBandProbe.cs"
        probe.write_text(PROBE, encoding="utf-8")
        exe = work / "HeaderBand.exe"
        built = subprocess.run([str(CSC), "/nologo", "/target:winexe", "/platform:x64", "/out:" + str(exe),
                                "/main:CodexAutoResume.HeaderBandProbe", "/win32manifest:" + str(ROOT / "gui" / "app.manifest"),
                                "/reference:System.dll", "/reference:System.Drawing.dll", "/reference:System.Windows.Forms.dll",
                                *[str(path) for path in guiscan.sources()], str(probe)],
                               capture_output=True, timeout=600, creationflags=NO_WINDOW)
        _BUILT.update(failure=None if built.returncode == 0 else built.stdout.decode("mbcs", "replace")[-3000:],
                      folder=folder, exe=exe, answers=answers)
    return _BUILT


def _probe_run(locale, theme):
    built = _probe_built()
    if built["failure"] is not None:
        return built["failure"], {}, ""
    work = Path(built["folder"].name)
    out = work / ("out-%s-%s.json" % (locale, theme))
    home = work / ("home-%s-%s" % (locale, theme))
    (home / "logs").mkdir(parents=True, exist_ok=True)
    environment = dict(os.environ, CODEX_HOME=str(work / "no-codex"), LOCALAPPDATA=str(work / "no-local"),
                       CODEX_AR_HEADER_TRACE="1")
    done = subprocess.run([str(built["exe"]), str(built["answers"][locale]), str(out), theme, str(home)],
                          capture_output=True, timeout=600, creationflags=NO_WINDOW, env=environment)
    answer = json.loads(out.read_text(encoding="utf-8")) if out.is_file() else {}
    log = home / "logs" / "errors.log"
    trace = log.read_text(encoding="utf-8", errors="replace") if log.is_file() else ""
    if done.returncode != 0 or "error" in answer or not answer:
        return "the probe failed (exit %d): %s" % (done.returncode, answer.get("error")), answer, trace
    return None, answer, trace


def tearDownModule():
    if _BUILT:
        _BUILT["folder"].cleanup()
        _BUILT.clear()


@unittest.skipUnless(os.name == "nt" and CSC.is_file(), "needs Windows and the in-box C# compiler")
class HeaderBandProbeRun(unittest.TestCase):
    def test_probe(self):
        cases = [tuple(case.split("-")) for case in os.environ.get("HB_CASES", "en-light,en-dark,ar-light").split(",")]
        out = Path(os.environ.get("HB_OUT", str(Path(tempfile.gettempdir()) / "car-v0627-hdr2-probe.json")))
        results = {}
        for locale, theme in cases:
            failure, answer, trace = _probe_run(locale, theme)
            results["%s-%s" % (locale, theme)] = {"failure": failure, "answer": answer, "trace": trace[-200000:]}
        out.write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
        for key, result in results.items():
            if result["failure"]:
                print(key, "FAILED", result["failure"][:2000])
                continue
            answer = result["answer"]
            print("==", key, "cloaked", answer.get("cloaked"), "theme", answer.get("theme"), "mirrored", answer.get("mirrored"),
                  "hook_error", answer.get("hook_error"))
            for step in answer.get("steps", []):
                seq = step.get("seq", [])
                nested = [s for s in seq if s.startswith("paint header") and " in list" in s]
                moved = [s for s in seq if s.startswith("moved header") and " in list" in s]
                print("  %-40s shown=%s built_before=%s pass_end=%s max=%s nested=%d moved_in_list=%d" % (
                    step.get("step"), step.get("shown"), step.get("built_before"), step.get("pass_end"), step.get("max"),
                    len(nested), len(moved)))
                for s in nested[:6] + moved[:6]:
                    print("      ", s)


if __name__ == "__main__":
    unittest.main()
