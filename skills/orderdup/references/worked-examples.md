# Worked Examples — Order Doppelgänger (`/orderdup`)

## Example 1: Primary synthetic workflow (`duplicate_feed.json`)

```bash
python skills/orderdup/scripts/orderdup.py audit --fixture fixtures/duplicate_feed.json --verbose
```

- Verifies tenant isolation and SHA-256 source record provenance.
- Builds typed KG nodes and role-labelled `QualifiedRelation` hyperedges.
- Returns explicit gate status (`draft` or `review`) with owner accountability.

## Example 2: JSON-LD dry-run export

```bash
python skills/orderdup/scripts/orderdup.py export --fixture fixtures/duplicate_feed.json --format jsonld --dry-run
```

- Emits local-context JSON-LD 1.1 (`@context` + `@graph`) validated against `ontology/shapes.ttl`.
