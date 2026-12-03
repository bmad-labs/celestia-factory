import subprocess
import sys
import time


def run(argv):
    return subprocess.run(argv, capture_output=True, text=True)


def osa(*lines):
    argv = ["osascript"]
    for line in lines:
        argv += ["-e", line]
    return run(argv)


def say(text):
    print(text, flush=True)


def out_of(result):
    return (result.stdout or "").strip()


say("=== start %s" % time.strftime("%H:%M:%S"))

r = run(["open", "-a", "iTerm"])
say("open -a iTerm rc=%d err=%s" % (r.returncode, (r.stderr or "").strip()))
time.sleep(6)

pre = osa('tell application "iTerm2" to get id of every window')
say("pre window ids: %s" % out_of(pre))

created = osa(
    'tell application "iTerm2"',
    'set newWin to create window with default profile command "sh -lc \\"tmux -L celestia -CC attach -d -t factory\\""',
    'return id of newWin',
    'end tell',
)
say("create rc=%d out=%s err=%s" % (created.returncode, out_of(created), (created.stderr or "").strip()))
if created.returncode != 0:
    say("RESULT create failed")
    sys.exit(2)

new_id = out_of(created).splitlines()[-1].strip()
say("new window id: %s" % new_id)

t0 = time.time()
tabs = 0
while time.time() - t0 < 20:
    g = osa('tell application "iTerm2" to get count of tabs of (first window whose id is %s)' % new_id)
    val = out_of(g)
    if val.isdigit():
        tabs = int(val)
        if tabs >= 2:
            break
    time.sleep(0.5)
attach_seconds = round(time.time() - t0, 2)
say("attach wall seconds until 2 tabs: %.2f (tabs=%d)" % (attach_seconds, tabs))
time.sleep(1)

closer = osa(
    'tell application "iTerm2"',
    'set keepId to %s' % new_id,
    'repeat with w in (reverse of (every window))',
    'if (id of w) is not keepId then close w',
    'end repeat',
    'end tell',
)
say("close-others rc=%d err=%s" % (closer.returncode, (closer.stderr or "").strip()))
time.sleep(1)

say("window count: %s" % out_of(osa('tell application "iTerm2" to count windows')))
say("all window names: %s" % out_of(osa('tell application "iTerm2" to get name of every window')))

tabs_now = out_of(osa('tell application "iTerm2" to get count of tabs of window 1'))
say("tab count: %s" % tabs_now)

for i in (1, 2):
    sel = osa('tell application "iTerm2"', 'select tab %d of window 1' % i, 'end tell')
    time.sleep(1.0)
    win = osa('tell application "iTerm2" to get name of window 1')
    sess = osa(
        'tell application "iTerm2"',
        'tell tab %d of window 1' % i,
        'return name of current session',
        'end tell',
        'end tell',
    )
    say("tab %d select rc=%d window title=%s session=%s err=%s" % (
        i, sel.returncode, out_of(win), out_of(sess), (sel.stderr or "").strip()))

osa('tell application "iTerm2"', 'select tab 1 of window 1', 'activate', 'end tell')
time.sleep(1)
say("final window title: %s" % out_of(osa('tell application "iTerm2" to get name of window 1')))
say("=== done %s" % time.strftime("%H:%M:%S"))
