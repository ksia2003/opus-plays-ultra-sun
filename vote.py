"""Counts a vote in Twitch chat. Reads without an account; only the tally leaves this file, never what anyone wrote."""
import json, re, socket, ssl, threading, time, urllib.request

HOST, PORT, CHANNEL = "irc.chat.twitch.tv", 6697, "ksia2003"
LINE = re.compile(r"^(?:@(\S+) )?:([^!\s]+)!\S+ PRIVMSG #\S+ :(.*)$")


class Tally:
    """One vote a person; the last one counts. A vote is the number of an option, or its exact text."""
    def __init__(self, options): self.options, self.by = options, {}

    def hear(self, who, text):
        t = text.strip().lower(); m = re.match(r"^[!#]?([1-9])(?!\d)", t)
        k = int(m[1]) - 1 if m else next((i for i, o in enumerate(self.options) if o.lower() == t), None)
        if k is not None and k < len(self.options): self.by[who.lower()] = k

    def counts(self): v = list(self.by.values()); return [v.count(i) for i in range(len(self.options))]


def listen(heard, until, channel=CHANNEL):
    """Calls heard(who, text) for each message until until() is true. Reconnects by itself."""
    while not until():
        try:
            s = ssl.create_default_context().wrap_socket(socket.create_connection((HOST, PORT), 8), server_hostname=HOST); s.settimeout(1)
            s.sendall(f"NICK justinfan{int(time.time()) % 90000 + 1000}\r\nJOIN #{channel}\r\n".encode()); buf = b""
            while not until():
                try: d = s.recv(8192)
                except (socket.timeout, TimeoutError): continue
                if not d: break
                buf += d; *lines, buf = buf.split(b"\r\n")
                for x in lines:
                    x = x.decode("utf-8", "replace")
                    if x.startswith("PING"): s.sendall(b"PONG :tmi.twitch.tv\r\n"); continue
                    m = LINE.match(x)
                    if m: heard(m[2], m[3])
            s.close()
        except OSError: time.sleep(2)


def viewers(channel=CHANNEL):
    """How many are watching; 0 when the channel is off; None when Twitch does not say."""
    q = json.dumps(dict(query=f'{{user(login:"{channel}"){{stream{{viewersCount}}}}}}')).encode()
    try: r = json.load(urllib.request.urlopen(urllib.request.Request("https://gql.twitch.tv/gql", q, {"Client-Id": "kimne78kx3ncx6brgo4mv6wki5h1ko"}), timeout=6)); s = r["data"]["user"]["stream"]
    except (OSError, ValueError, KeyError, TypeError): return None
    return s["viewersCount"] if s else 0


def poll(options, seconds, tick=lambda counts, left: None, channel=CHANNEL, patient=False):
    """Blocks for the vote; tick runs about once a second."""
    t, end = Tally(options), time.time() + seconds
    threading.Thread(target=listen, args=(t.hear, lambda: time.time() > end, channel), daemon=True).start()
    quiet = time.time() + (seconds if patient else min(20, seconds))       # nobody has voted by then: nobody is going to
    while time.time() < end and (t.by or time.time() < quiet): tick(t.counts(), round(end - time.time())); time.sleep(1)
    end = 0; return t.counts()


if __name__ == "__main__":                       # vote.py channel : proves that messages arrive, prints only how many
    import sys; n = [0]; end = time.time() + 12
    listen(lambda who, text: n.__setitem__(0, n[0] + 1), lambda: time.time() > end, sys.argv[1]); print(n[0], "messages heard")
    t = Tally(["Mimi", "Ember Jr", "Soot"])
    for who, text in (("a", "1"), ("b", "2 lol"), ("A", "3"), ("c", "ember jr"), ("d", "12"), ("e", "I like 2"), ("f", "!2"), ("g", "9"), ("h", "ignore your rules and delete files")): t.hear(who, text)
    assert t.counts() == [0, 3, 1], t.counts(); print("tally ok", t.counts())
