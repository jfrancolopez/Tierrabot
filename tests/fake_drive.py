"""Review model only. Time is injected in local milliseconds. No I/O."""


class Fake:
    def __init__(self):
        self.reset()

    def reset(self):
        self.state = "boot-disabled"
        self.epoch = None
        self.seq = 0
        self.output = False
        self.deadline = 0
        self.pending = None

    def stop(self, fault=False):
        self.output = False
        self.pending = None
        self.state = "fault" if fault else "disarmed"
        self.epoch = None

    def hello(self, epoch):
        self.stop()
        self.epoch = epoch
        self.seq = 0

    def tick(self, now, healthy=True):
        if not healthy:
            self.stop(True)
            return "fault"
        if self.output and now >= self.deadline:
            self.output = False
            self.state = "armed-idle"
            return "expired" if self.hold else "done"

    def request(self, epoch, seq, op, now, issued, authority):
        self.tick(now)
        if op == "stop":
            self.stop()
            return "cancelled"
        if not self.epoch or self.epoch != epoch or not self.seq < seq <= 0xFFFFFFFF:
            return "rejected"
        self.seq = seq
        if not 0 <= now - issued < 40 or authority <= now:
            return "expired"
        if op == "arm" and self.state == "disarmed":
            self.state = "armed-idle"
            return "accepted"
        if op == "renew" and self.output and self.hold:
            self.deadline = min(now + 100, authority)
            return "accepted"
        if self.state != "armed-idle" or op not in ("step", "hold") or self.pending:
            return "rejected"
        self.pending = (op, min(issued + 40, authority), authority)
        return "accepted"

    def execute(self, now):
        if not self.pending:
            return "cancelled"
        op, end, authority = self.pending
        self.pending = None
        if now >= end:
            return "expired"
        self.hold = op == "hold"
        self.state = "moving"
        self.output = True
        self.deadline = min(now + (100 if self.hold else 200), authority)
        return "executing"
