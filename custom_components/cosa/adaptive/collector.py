"""Five-minute bins integrate only observed intervals up to 45 seconds."""
from .types import Window


class Collector:
    def __init__(self):
        self.previous = None
        self.bucket = None
        self.seconds = self.on = self.outdoor = 0.0
        self.last = None

    def reset(self):
        self.__init__()

    def push(self, sample):
        result = []
        previous = self.previous
        if previous and sample.timestamp <= previous.timestamp:
            return result
        self.previous = sample
        if previous is None:
            return result
        gap = sample.timestamp - previous.timestamp
        if (gap > 45 or not previous.usable or not sample.usable
                or previous.regime != sample.regime):
            self.bucket = None
            self.seconds = self.on = self.outdoor = 0.0
            self.last = None
            return result
        cursor = previous.timestamp
        while cursor < sample.timestamp:
            bucket = int(cursor // 300) * 300
            if self.bucket != bucket:
                self.bucket = bucket
                self.seconds = self.on = self.outdoor = 0.0
            end = min(sample.timestamp, bucket + 300)
            span = end - cursor
            self.seconds += span
            self.on += span * previous.heat
            self.outdoor += span * previous.outdoor
            fraction = (end - previous.timestamp) / gap
            indoor = previous.indoor + fraction * (sample.indoor - previous.indoor)
            if end == bucket + 300:
                if self.seconds >= 240:
                    result.append(Window(end, indoor, self.outdoor / self.seconds,
                                         self.on / self.seconds, self.seconds / 300, sample.regime))
                self.bucket = None
            cursor = end
        return result
