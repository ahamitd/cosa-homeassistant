"""Deny all adaptive writes until a reviewed physical capability implementation exists."""
import asyncio


class CommandGateway:
    """Deliberately has no API reference, retry, restore, or replay path."""

    def __init__(self):
        self.generation = 0
        self.lock = asyncio.Lock()

    def invalidate(self):
        self.generation += 1

    async def execute(self, intent):
        async with self.lock:
            return {'sent': False, 'reason': 'active_control_unavailable', 'generation': self.generation}
