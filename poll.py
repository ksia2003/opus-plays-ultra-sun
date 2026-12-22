"""One question to everybody watching: a native poll on YouTube, numbers in chat on Twitch, one tally. Runs on the server, where the
YouTube key is; the player gets nothing but the counts.  poll.py test  tries it on the current YouTube broadcast."""
import json, os, sys, time
from pathlib import Path
import vote
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE.parent / "bb2-repo/broadcast/ops"))
os.environ.setdefault("BB2_YOUTUBE_OAUTH_FILE", str(Path.home() / ".config/stream/account.json"))
import youtube_live as yt


class YouTube:
    """The poll on the broadcast named in runs/youtube-id. Any failure leaves the vote to Twitch alone. YouTube sometimes answers with an
    error and puts the poll up all the same (12-22, HTTP 503), so what is really up is looked at."""
    def __init__(self, question, options):
        self.id = None; self.error = ""
        try:
            self.key = yt.token(); b = yt.call("GET", "liveBroadcasts", dict(part="snippet,status", id=(HERE / "runs/youtube-id").read_text().strip()), bearer=self.key)["items"][0]
            self.chat = b["snippet"].get("liveChatId"); self.live = b["status"]["lifeCycleStatus"]
            old = self.up()
            if old: self.id = old["id"]; self.close(1); self.id = None      # one left open would block the new one
            for k in range(3):
                try: self.id = yt.call("POST", "liveChat/messages", dict(part="snippet"), dict(snippet=dict(liveChatId=self.chat, type="pollEvent", pollDetails=dict(metadata=dict(questionText=question[:100], options=[dict(optionText=o[:35]) for o in options])))), bearer=self.key)["id"]; break
                except (Exception, SystemExit) as e:
                    self.error = str(e)[:300]; time.sleep(3); p = self.up()
                    if p: self.id = p["id"]; break
        except (Exception, SystemExit) as e: self.error = str(e)[:300]

    def up(self): return yt.call("GET", "liveChat/messages", dict(part="id,snippet", liveChatId=self.chat), bearer=self.key).get("activePollItem")

    def close(self, n):
        """Ends the poll and returns the final counts."""
        if not self.id: return [0] * n
        last = [0] * n
        for k in range(3):
            try:
                p = self.up()
                if p: last = [int(o.get("tally") or 0) for o in p["snippet"]["pollDetails"]["metadata"]["options"]]
                elif k: return last                 # already closed, though the answer was an error
                m = yt.call("POST", "liveChat/messages/transition", dict(id=self.id, status="closed", part="snippet"), bearer=self.key)
                return [int(x.get("tally") or 0) for x in m["snippet"]["pollDetails"]["metadata"]["options"]]
            except (Exception, SystemExit) as e: self.error = str(e)[:300]; time.sleep(2)
        return last


def ask(question, options, seconds, show=lambda **k: None):
    """{option: votes}, and who could be asked. show() draws the panel; YouTube's part of the count comes in at the end."""
    y = YouTube(question, options); tw = vote.viewers() or 0; print("poll: twitch viewers", tw, "youtube", y.id and "asked" or y.error, flush=True)
    if not tw and not y.id: return None
    draw = lambda c, left: show(poll=dict(question=question[:100], options=options, counts=c, left=left))
    try: a = vote.poll(options, seconds, draw, patient=bool(y.id))
    finally: b = y.close(len(options)); show(poll=None)
    return dict(zip(options, (i + j for i, j in zip(a, b))))


if __name__ == "__main__":
    y = YouTube("Test: which nickname?", ["Pip", "Knock", "Toco"]); print("made", y.id, getattr(y, "error", ""), getattr(y, "live", "")); time.sleep(6); print("closed", y.close(3), getattr(y, "error", ""))
