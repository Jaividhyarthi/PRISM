# Implementation architecture

```mermaid
flowchart LR
 A[Surveyor browser] --> B[Local HTTP API]
 C[Reviewer or admin browser] --> B
 B --> D[Session and role checks]
 D --> E[SQLite records + audit]
 D --> F[Private evidence files + hashes]
 D --> G[Rule and uncertainty screening]
 G --> H[Retrofit options]
 H --> I[Graph route simulation]
 G --> J[Report and human review]
 K[Optional local AI tools] --> L[Candidate masks or depth maps]
 L --> A
```

## Information model
Users and sessions control access. Buildings hold owner, category, location, status and measurement records. Evidence rows store source filenames, randomized storage filenames, MIME type and SHA-256 digest. Review decisions record who, when and why. Audit rows record noteworthy changes.

## Runtime data path
1. User authenticates → server stores session-token digest and CSRF nonce.
2. Surveyor captures or imports a photo; local browser computes image-quality heuristics; user consents before upload. Server validates type and size, stores bytes privately and hashes.
3. Verified measurement entries contain value, uncertainty, source reference and verification flag.
4. Screening applies a bounded threshold; missing or ambiguous inputs become Unknown.
5. Route solver filters edges with unsatisfied conditions, then uses Dijkstra's algorithm; options simulate removal of selected constraints. Display uses static conceptual geometry, not measured building geometry.
6. Review locks submitted inputs, specialist records approval or changes; report includes current findings and audit context.
7. Administrator assigns ownership and manages users.

## Future roadmap
Retrieve calibrated rule clauses from versioned official standards; integrate validated SAM 3 and metric/multiview depth; build site-specific geometry and clearance model; replace heuristic room graph with survey-derived geometry; implement engineering cost models with local rate schedules; conduct independent validation involving people with disabilities. Deploy behind proper application infrastructure. No claims of achieved pilot metrics.
