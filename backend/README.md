# API and integration

**Planned for Phases 08–09.** FastAPI will authenticate callers, validate transaction envelopes, coordinate scoring and serve authorized case views. Assign stable request and event identifiers so a retry can return the original outcome.

The backend owns external contracts and WebSocket subscriptions. Model features belong to the ML and data modules. Investigation work should consume durable case events without delaying a transaction response.
