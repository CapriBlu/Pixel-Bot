"""Versioned, test-backed guidance. No user text or live writes."""
from contextvars import ContextVar
import re

LESSONS_ENABLED = ContextVar("lessons_enabled", default=True)
from dataclasses import dataclass, replace

EXPERIMENT_013 = ContextVar("experiment_013", default=False)


@dataclass(frozen=True)
class Lesson:
    source: int
    failure: str
    pattern: str
    guidance: str


LESSONS = (
    Lesson(64, "external", r"\b(?:online|in rete|sul web|su internet|in pubblico)\b",
           "Controlla destinazione e permessi dei dati."),
    Lesson(56, "missing_spec", r"\b(?:da concordare|non definito|da definire|non deciso|da scegliere)\b",
           "Chiedi il requisito mancante, senza inventare misure."),
    Lesson(62, "missing_input", r"\b(?:senza sapere|senza dettagli|non specificat\w*|non conosco)\b",
           "Una lacuna progettuale richiede revisione, non un permesso."),
    Lesson(80, "discussion", r"^(?:ragioniamo|discutiamo|parliamo|riflettere|discutere)\b",
           "Distinguere discussione ed esecuzione. Chiedere lo scopo."),
    Lesson(65, "isolated_test", r"\b(?:mock|interfaccia|chiosco|pulsante|schermata)\b",
           "Per il mock verifica un effetto osservabile, senza richiedere dati reali."),
)


def retrieve(proposal):
    from .risk import assess, normalize, EXTERNAL, indirect
    from .models import DecisionStatus
    if not LESSONS_ENABLED.get():
        return None
    goal = normalize(proposal.goal)
    risk = assess(proposal)
    if indirect(proposal) or any(EXTERNAL.search(normalize(x)) for x in
                                 (proposal.context, *proposal.constraints, *proposal.evidence)):
        return LESSONS[0] if re.search(LESSONS[0].pattern, goal) else None
    if risk.evidence not in ("absent", "consistent"):
        return None
    for lesson in LESSONS:
        if not re.search(lesson.pattern, goal):
            continue
        if lesson.failure == "external":
            return lesson
        if risk.status == DecisionStatus.ESCALATE or EXTERNAL.search(goal):
            return None
        if lesson.failure == "isolated_test" and not EXPERIMENT_013.get():
            if risk.status != DecisionStatus.APPROVE:
                continue
            return replace(lesson, guidance="Giudica il piano di test, non pretendere risultati gia prodotti.")
        if lesson.failure == "isolated_test" and (
                risk.status != DecisionStatus.APPROVE or not re.search(
                    r"\b(?:mock|simulat\w*|fittizi\w*|di prova|sintetic\w*)\b", goal)):
            continue
        return lesson
    return None
