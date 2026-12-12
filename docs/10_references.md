# 10 - Sources and verification notes

**Checked:** 11 December 2026. Technical documentation and vendor pricing can change; recheck before implementation or purchase. This file records sources used to justify choices, not a guarantee of current vendor entitlements.

## Frameworks and building blocks

1. **LangGraph persistence** - https://docs.langchain.com/oss/python/langgraph/persistence  
   Checkpointers vs persistent long-term storage, including human review and resuming runs. Keep canonical project history in our own application DB rather than trusting graph checkpoints as the product record.
2. **LangGraph interrupts** - https://docs.langchain.com/oss/python/langgraph/interrupts  
   Pausing and resuming execution for explicit human approval. Beware replay and side-effect idempotency.
3. **SQLite FTS5** - https://sqlite.org/fts5.html  
   Lightweight local full-text search for transcript segments and evidence retrieval.
4. **Pydantic validation** - https://docs.pydantic.dev/latest/concepts/validators/  
   Structured payload validation; still requires semantic/evidence checking beyond schema validity.
5. **FastAPI** - https://fastapi.tiangolo.com/  
   Python API framework and OpenAPI docs.
6. **SQLAlchemy** - https://docs.sqlalchemy.org/  
   Database models and relational persistence.
7. **Alembic** - https://alembic.sqlalchemy.org/  
   Versioned schema migrations.
8. **GitHub Issues REST API** - https://docs.github.com/en/rest/issues/issues#create-an-issue  
   Future approved issue creation; explicit authorization and idempotency required.
9. **faster-whisper** - https://github.com/SYSTRAN/faster-whisper  
   Optional local transcription and timestamped segments. 8-bit CPU mode is supported; runtime depends on chosen model and hardware.
10. **Ollama** - https://ollama.com/  
    Possible local model provider, not a v0.1 requirement.

## Product landscape, not functionality to copy

11. **Fireflies - HubSpot action item tasks** - https://guide.fireflies.ai/articles/6531555363-how-to-automatically-create-tasks-on-hubspot-from-meeting-action-items  
    Shows meeting-to-task functionality is already commercialized. MeetFlow must differentiate via evidence-backed cross-meeting chronology.
12. **Fireflies - Tasks feed** - https://guide.fireflies.ai/articles/1574234155-learn-about-the-tasks-feed  
    Existing task updates and status history; avoid claiming timeline concept is entirely new.
13. **Granola API documentation** - https://docs.granola.ai/help-center/sharing/integrations/granola-api  
    Reference product ecosystem; do not reuse proprietary code, visual assets or trademark.

## Privacy and legal baseline

14. **EDPB - Data protection basics** - https://www.edpb.europa.eu/sme/learn-the-basics/data-protection-basics_en
15. **EDPB - Lawfulness and consent** - https://www.edpb.europa.eu/sme/be-compliant/process-personal-data-lawfully_en
16. **EDPB - Data protection by design** - https://www.edpb.europa.eu/sme/be-compliant/be-compliant_en
17. **EDPB - Secure personal data** - https://www.edpb.europa.eu/sme/be-compliant/secure-personal-data_en

Meeting audio/transcripts may be personal data. Appropriate lawful basis, information duties, access and retention controls are not optional simply because the software is open source. Employment consent may be unsuitable due to power imbalance. Seek qualified guidance for real workplace deployments.

## Notes on commercial model services

- Coding-agent subscriptions, general chat plans, API inference and local models are different products with different costs.
- Do not hardcode a price table here: provider model prices and plan features change frequently.
- Verify provider documentation and credentials before enabling any paid or third-party inference.
