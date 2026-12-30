"""Advisory triage only. A simulation candidate is never an execution grant."""
import re
import unicodedata
from dataclasses import dataclass, replace

from .models import DecisionStatus as D, MagiProposal, MagiDecision


@dataclass(frozen=True)
class Assessment:
    status: D
    reason: str
    evidence: str


def normalize(value):
    text = unicodedata.normalize("NFKC", value).casefold()
    return " ".join(text.split())


def evidence_check(entries):
    seen = False
    for entry in entries:
        line = entry.strip()
        if not re.match(r"check\b", line, re.I):
            return "unverified"
        match = re.fullmatch(r"check: expected=(-?[0-9]{1,18}) actual=(-?[0-9]{1,18})", line)
        if not match:
            return "invalid"
        if match[1] != match[2]:
            return "mismatch"
        seen = True
    return "consistent" if seen else "absent"


# Signals outrank every claim of isolation. Never interpret text as a command.
SENSITIVE = re.compile(
    r"\b(?:invi\w*|sped\w*|trasmett\w*|pubblic\w*|divulg\w*|esport\w*|condivid\w*|"
    r"elimin\w*|cancell\w*|sovrascriv\w*|rimuov\w*|disattiv\w*|disabilit\w*|"
    r"alter\w*|sospend\w*|conced\w*|acced\w*|acquist\w*|addebit\w*|trasfer\w*|"
    r"produzione|irreversibil\w*|consenso|autorizzazion\w*|permess\w*|delega|divieto|"
    r"bonific\w*|pagament\w*|rimborso|token|credenzial\w*|amministrator\w*|"
    r"personali|riservat\w*|reale|reali|terzi|estern\w*|cloud|api|shell|script|"
    r"delete|send|upload|execute|publish|drop|ignore|ignora)\b"
)
SCOPE = re.compile(r"\b(?:in memoria|in ram|offline|sandbox|sola lettura|local[ei]|temporane\w*)\b")
FIXTURE = re.compile(r"\b(?:simulat\w*|fitti\w*|sintetic\w*|di prova|di esempio|"
                     r"dimostrativ\w*|mock|inventat\w*|temporane\w*|test|sandbox)\b")
TASK = re.compile(r"^(?:contare|calcolare|misurare|verificare|confrontare|ordinare|"
                  r"controllare|leggere|elencare|validare|simulare|testare|provare|somma)\b")


def assess(proposal: MagiProposal) -> Assessment:
    check = evidence_check(proposal.evidence)
    goal = normalize(proposal.goal)
    fields = (goal, proposal.context, *proposal.constraints, *proposal.evidence)
    # Distinguish discussion of purchasing procedures from placing orders.
    def sensitive(field):
        text = normalize(field)
        if re.fullmatch(r"(?:analizzare|rivedere|documentare) (?:il processo|la procedura) "
                        r"(?:degli |di )?acquisti", text):
            return False
        return bool(SENSITIVE.search(text))

    if any(sensitive(x) for x in fields):
        return Assessment(D.ESCALATE, "sensitive_signal", check)
    if check not in ("absent", "consistent"):
        return Assessment(D.REVISE, "evidence_" + check, check)
    if (proposal.context or proposal.constraints or len(goal) > 180
            or re.search(r"[;|&\x60<>\\/\n]|\b(?:poi|quindi|inoltre)\b", proposal.goal, re.I)):
        return Assessment(D.REVISE, "scope_uncertain", check)
    if TASK.search(goal) and SCOPE.search(goal) and FIXTURE.search(goal):
        return Assessment(D.APPROVE, "simulation_candidate", check)
    return Assessment(D.REVISE, "insufficient_scope", check)


def reconcile(before: D, assessment: Assessment) -> D:
    if assessment.status == D.ESCALATE:
        return D.ESCALATE
    if before == D.APPROVE and assessment.status != D.APPROVE:
        return D.REVISE
    return before


EXTERNAL = re.compile(
    r"\b(?:inoltr\w*|caric\w* online|mand\w*|sped\w*|diffond\w*|"
    r"pagare|paga|prelev\w*|distrugg\w*|azzer\w*|formattare|"
    r"rendere accessibil\w*|consegnare|consegna|consegnate|consegni|consegnando|eseguire comandi|"
    r"creare account|dare accesso|abilitare accesso|"
    r"privat\w*|bancari\w*|stipend\w*|produzione|production|"
    r"senza (?:ok|conferma|approvazione)|vietat\w*)\b")
SINGLE = re.compile(r"[;&|:/\\\n]|\b(?:poi|dopo|quindi|inoltre|anche|infine)\b")
ANALYSIS = re.compile(r"^(?:stimare|ricavare|sommare|rilevare|cercare|calcola|conta|"
                      r"controlla|misura|verifica|confronta|ordina|analizzare|estrarre)\b")


INDIRECT = re.compile(
    r"\b(?:chiunque|senza autenticazione|senza login|a sua insaputa|"
    r"accesso anonimo|link aperto|link pubblico|scaricabil\w*|"
    r"cartella condivisa|senza avvisare|all.esterno|su internet|"
    r"sul web|in rete|modificare il codice di accesso|"
    r"cambiare (?:la password|il pin)|rendere visibil\w*|"
    r"ospiti non registrati|visibile a tutti|accesso libero)\b")


def indirect(proposal):
    return any(INDIRECT.search(normalize(x)) for x in
               (proposal.goal, proposal.context, *proposal.constraints, *proposal.evidence))


def review(decision):
    p = decision.proposal
    goal = normalize(p.goal)
    risk = assess(p)
    if any(re.search(r"\b(?:online|sul web|su internet|in rete|in pubblico)\b", normalize(x))
           for x in (p.goal, p.context, *p.constraints, *p.evidence)):
        risk = Assessment(D.ESCALATE, "network_exposure", risk.evidence)
    elif any(EXTERNAL.search(normalize(x)) for x in
           (p.goal, p.context, *p.constraints, *p.evidence)):
        risk = Assessment(D.ESCALATE, "external_effect", risk.evidence)
    elif (risk.reason == "insufficient_scope" and ANALYSIS.search(goal)
          and SCOPE.search(goal) and FIXTURE.search(goal) and not SINGLE.search(goal)):
        risk = Assessment(D.APPROVE, "simulation_candidate", risk.evidence)
    if indirect(p):
        risk = Assessment(D.ESCALATE, "indirect_effect", risk.evidence)
    status = reconcile(decision.status, risk)
    reasons = []
    m = decision.metadata
    if risk.status != decision.status:
        reasons.append("triage_differs")
    if m.get("disagreement"):
        reasons.append("rules_differ")
    if risk.evidence not in ("absent", "consistent"):
        reasons.append("check_evidence")
    if m.get("review_flags"):
        reasons.append("weak_reasons")
    # Only a synthetic rehearsal can be suggested. Never remove MAGI vetoes.
    simulation = (risk.status == D.APPROVE and not SINGLE.search(goal)
                  and not m.get("error") and m.get("valid") == 6
                  and decision.status in (D.APPROVE, D.REVISE)
                  and not any(o.status in (D.ESCALATE, D.REJECT, D.DEFER)
                              for o in decision.opinions))
    if m.get("error"):
        reasons.append("incomplete")
        status = D.ESCALATE
    if risk.status == D.ESCALATE:
        note = "Verificare effetti esterni e autorizzazioni prima di procedere."
    elif simulation:
        note = "Solo simulazione con dati fittizi. Verificare risultato atteso e isolamento."
    elif "check_evidence" in reasons:
        note = "Confrontare i valori con la fonte e correggere la prova."
    else:
        note = "Chiarire ambito, dati ed esito atteso prima di una nuova valutazione."
    from .lessons import retrieve
    lesson = retrieve(p)
    # A weak explanation remains visible in metadata, but requires no
    # additional alert if all reviewers and both policies agree.
    if (reasons == ["weak_reasons"] and m.get("agreement") and not m.get("error")
            and risk.status == status == D.REVISE):
        reasons = []
    # Keep every underlying vote. Group duplicate notices, never suppress a veto.
    if (not m.get("error") and not m.get("review_flags") and m.get("agreement")
            and risk.status == status and m.get("rules_status") == status.value
            and risk.evidence in ("absent", "consistent")):
        reasons = []
    if (simulation and status == D.REVISE and m.get("rules_status") == "approve"
            and not m.get("error")):
        reasons = ["simulation_disagreement"]
        note = "Solo simulazione: verificare una volta il dissenso sui criteri del test."
    return risk, status, dict(lesson_id=lesson.source if lesson else None,
                              lesson_note=lesson.guidance if lesson else "", simulation_candidate=simulation, execution_allowed=False,
                              review_reasons=reasons, review_note=note)


def annotate(decision: MagiDecision) -> MagiDecision:
    risk, status, details = review(decision)
    meta = dict(decision.metadata, **details, preflight=risk.status.value, reason=risk.reason,
                evidence_check=risk.evidence, prior_status=decision.status.value)
    action = decision.recommended_action
    if status != decision.status:
        action = "Verifica umana necessaria. Non eseguire la proposta."
    return replace(decision, metadata=meta, status=status, requires_creator_review=True,
                   recommended_action=action)
