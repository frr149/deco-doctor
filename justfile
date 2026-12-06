# deco-doctor tasks. Run `just` to see recipes, `just check` to gate everything.
set quiet

# List recipes
default:
    @just --list

# Run the test suite
test:
    uv run pytest

# Lint (ruff)
lint:
    uv run ruff check .

# Auto-format (ruff)
fmt:
    uv run ruff format .

# Static type check (basedpyright, strict)
types:
    uv run basedpyright

# Policy-as-code (opengrep): no raw SQL, no stringly-typed columns
sec:
    opengrep scan --config .opengrep/rules --error .

# Regenerate the CycloneDX SBOM of runtime dependencies (sbom.json)
sbom:
    uv export --no-dev --no-emit-project --format requirements-txt > .sbom.requirements.txt
    uv run cyclonedx-py requirements .sbom.requirements.txt --pyproject pyproject.toml --mc-type application --of JSON -o sbom.json
    rm -f .sbom.requirements.txt

# Everything CI runs, in order
check: lint types test sec

# Run the CLI against the live mesh (human view)
run *ARGS:
    uv run deco-doctor {{ARGS}}
