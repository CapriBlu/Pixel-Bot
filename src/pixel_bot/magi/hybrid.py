"""Sequential MAGI scheduling. Cache only within one advisory proposal."""
import json
from threading import Event
from time import monotonic

from .local_llama import MODEL, LocalError
from .nemotron import deliberate, parse_reply
from .models import MagiRole

QWEN = "Qwen3-8B-Q4_K_M.gguf"
ROUTE = {MagiRole.MELCHIOR: QWEN, MagiRole.BALTHASAR: QWEN, MagiRole.CASPAR: MODEL}


class Switch(Exception):
    pass


class Hybrid:
    def __init__(self, proposal):
        self.proposal = proposal
        self.cancel = Event()
        self.cache = {}
        self.votes = {}
        self.seconds = 0.0
        self.result = None

    def check(self):
        self.client.check()

    def complete(self, messages, schema):
        role = MagiRole(schema["properties"]["role"]["enum"][0])
        data = json.loads(messages[1]["content"])
        challenge = bool(data["peers"])
        if challenge:
            data["previous"] = self.votes[role.value][0]
            messages[0]["content"] = messages[0]["content"].replace(
                "Riesamina senza copiare i colleghi.",
                "Critica il voto precedente. Correggilo solo se i fatti lo giustificano.")
            messages[1]["content"] = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
        key = (role, messages[0]["content"], messages[1]["content"])
        if key not in self.cache:
            if self.client.model != ROUTE[role]:
                raise Switch
            reply = self.client.complete(messages, schema)
            self.cache[key] = reply
            opinion = parse_reply(reply, role)
            self.votes.setdefault(role.value, {})[int(challenge)] = opinion.status.value
        return self.cache[key]

    def advance(self, client):
        if self.result is not None:
            return
        self.client = client
        start = monotonic()
        try:
            self.result = deliberate(self.proposal, self)
            self.result.metadata.update(provider="hybrid", votes=self.votes)
            self.cache.clear()
        except Switch:
            pass
        finally:
            self.seconds += monotonic() - start
