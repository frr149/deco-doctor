# opengrep rules

Project-specific policy-as-code. Run with:

```bash
opengrep scan --config .opengrep/rules --error .
```

`--error` makes the exit code non-zero on any finding at severity >= WARNING, so
it fails CI. Invoked from the `justfile` as `just sec`.

## Rules

| Rule                       | Forbids                                                   | Severity |
| -------------------------- | --------------------------------------------------------- | -------- |
| `no-raw-sql`               | `execute("…")`, `text("…")` and friends — use the ORM     | ERROR    |
| `no-stringly-typed-column` | `Mapped[str]` / `Column(String)` for finite-domain fields | ERROR    |

Both enforce the author's global rules (ORM only, no raw SQL; ENUM for finite
sets, never a bare string). `no-raw-sql` is copied from the shared rule set;
`no-stringly-typed-column` was written for this project to the same doctrine.
