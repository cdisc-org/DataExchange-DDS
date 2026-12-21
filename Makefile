# DDS Validation and Documentation Makefile

.PHONY: help install setup test validate lint linkml-lint check-syntax generate-json-schema generate-pydantic profiles validate-instances traceability traceability-demo clean docs docs-serve docs-build docs-deploy

help:
	@echo "DDS Testing, Validation and Conversion"
	@echo "=============================================="
	@echo ""
	@echo "Testing & Validation:"
	@echo "  install                    - Install all dependencies"
	@echo "  setup                      - Set up development environment"
	@echo "  validate                   - Validate YAML schema structure"
	@echo "  lint                       - Lint YAML file for style issues"
	@echo "  linkml-lint                - Run LinkML schema linter"
	@echo "  check-syntax               - Check YAML syntax"
	@echo "  test                       - Validate examples and resolve profiles (pytest)"
	@echo "  validate-instances         - Run the traceability validator (dds validate) on the examples"
	@echo "  traceability               - Check the traceability demonstrator (examples/traceability)"
	@echo "  traceability-demo          - Rebuild the demonstrator (needs DDE_REPO=path/to/data-definition-engine)"
	@echo ""
	@echo "Generators:"
	@echo "  generate-json-schema       - Generate JSON Schema from LinkML"
	@echo "  generate-pydantic          - Generate Pydantic models from LinkML"
	@echo "  profiles                   - Regenerate every profile snapshot and JSON Schema"
	@echo "  clean                      - Clean up generated files"
	@echo ""
	@echo "Documentation:"
	@echo "  docs                       - Generate LinkML documentation"
	@echo "  docs-serve                 - Serve documentation with MkDocs"
	@echo "  docs-build                 - Build static documentation site"

install:
	@echo "Installing dependencies ..."
	python -m pip install -r requirements.txt
	@echo "Dependencies installed successfully"

check-syntax:
	@echo "Checking YAML syntax..."
	python -c "import yaml; yaml.safe_load(open('model/dds.yaml'))"
	@echo "YAML syntax is valid"

validate:
	@echo "Validating LinkML schema structure..."
	python -c "from linkml_runtime import SchemaView; sv = SchemaView('model/dds.yaml'); print('Schema loaded successfully')"
	@echo "LinkML schema validation passed"

test:
	@echo "Running tests..."
	python -m pytest tests -q

# The traceability tools (tools/dds). `pip install -e .` installs them as the `dds` command.
DDS = PYTHONPATH=tools python -m dds
VALID_EXAMPLES = $(foreach f,$(wildcard profiles/*/examples/*.json),$(if $(findstring /invalid-,$(f)),,$(f)))

validate-instances:
	@echo "Validating example instances (lineage, links, provenance, conformance)..."
	$(DDS) validate $(VALID_EXAMPLES)

# The v1.0 traceability demonstrator (examples/traceability): check it, or rebuild it from a
# data-definition-engine checkout (make traceability-demo DDE_REPO=../data-definition-engine).
TRACE_DEMO = examples/traceability
DDE_FIXTURE_REV = 7559127
DDE_USDM_REV = f7b597c

traceability:
	@echo "Checking the traceability demonstrator..."
	$(DDS) validate $(TRACE_DEMO)/crf.json $(TRACE_DEMO)/sdtm.json
	$(DDS) trace $(TRACE_DEMO)/sdtm.json --all
	python -m pytest tests/test_traceability_demo.py -q

traceability-demo:
	@test -n "$(DDE_REPO)" || { echo "set DDE_REPO to a data-definition-engine checkout"; exit 2; }
	mkdir -p build/dde
	git -C $(DDE_REPO) show $(DDE_FIXTURE_REV):src/generators/crf/tests/fixtures/dds-360i-crf.json > build/dde/dds-360i-crf.json
	git -C $(DDE_REPO) show $(DDE_USDM_REV):data/protocols/NCT01797120/NCT01797120-latest.json > build/dde/usdm.json
	python tools/build_traceability_demo.py --fixture build/dde/dds-360i-crf.json --usdm build/dde/usdm.json

lint:
	@echo "Linting YAML file..."
	yamllint model/dds.yaml || echo "YAML linting issues found (yamllint)"

linkml-lint:
	@echo "Running LinkML schema linter..."
	linkml-lint model/dds.yaml || echo "LinkML linting issues found (non-blocking)"
	@echo "LinkML linting complete"

generate-json-schema:
	@echo "Generating JSON Schema from LinkML..."
	linkml generate json-schema model/dds.yaml > generated/dds-json-schema.json
	@echo "JSON Schema generated: generated/dds-json-schema.json"

generate-pydantic:
	@echo "Generating Pydantic models from LinkML..."
	linkml generate pydantic --meta auto model/dds.yaml > generated/dds.py
	@echo "Pydantic models generated: generated/dds.py"

# Profile snapshots and JSON Schemas. A child profile resolves against its parent's snapshot.
# The model declares no version yet, so profiles on the model need --allow-unversioned-base.
RESOLVE = python tools/dds_profile_snapshot.py

profiles:
	@echo "Resolving profiles..."
	$(RESOLVE) --base model/dds.yaml -d profiles/define-xml/profile.yaml \
		-o profiles/define-xml/snapshot.yaml --json-schema profiles/define-xml/define-xml.schema.json \
		--allow-unversioned-base
	$(RESOLVE) --base profiles/define-xml/snapshot.yaml -d profiles/define-xml-sdtm/profile.yaml \
		-o profiles/define-xml-sdtm/snapshot.yaml --json-schema profiles/define-xml-sdtm/define-xml-sdtm.schema.json
	$(RESOLVE) --base profiles/define-xml/snapshot.yaml -d profiles/define-xml-adam/profile.yaml \
		-o profiles/define-xml-adam/snapshot.yaml --json-schema profiles/define-xml-adam/define-xml-adam.schema.json
	$(RESOLVE) --base model/dds.yaml -d profiles/crf/profile.yaml \
		-o profiles/crf/snapshot.yaml --json-schema profiles/crf/crf.schema.json \
		--allow-unversioned-base

# Documentation generation (suppress gen-doc warnings)
docs:
	@echo "Generating LinkML documentation..."
	mkdir -p docs/js docs/classes docs/enums docs/slots docs/types docs/schemas;
	# docs/Versioning.md and docs/js/enable_zoom.js are maintained by hand in docs/
	cp README.md docs/About.md;
	cp CONTRIBUTING.md docs/CONTRIBUTING.md;
	cp CODE_OF_CONDUCT.md docs/CODE_OF_CONDUCT.md;
	cp LICENSE.md docs/LICENSE.md;
	gen-doc model/dds.yaml --directory docs/ --subfolder-type-separation --hierarchical-class-view --diagram-type er_diagram \
	--sort-by rank --include-top-level-diagram --truncate-descriptions false

docs-serve:
	@echo "Serving documentation with MkDocs..."
	mkdocs serve

docs-build:
	@echo "Building static documentation site with MkDocs..."
	mkdocs build

clean:
	@echo "Cleaning up generated files..."
	# Only remove generated docs; docs/Versioning.md and docs/js/ are hand-maintained
	rm -rf docs/classes docs/enums docs/slots docs/types docs/schemas docs/index.md
	rm -f docs/About.md docs/CONTRIBUTING.md docs/CODE_OF_CONDUCT.md docs/LICENSE.md
	rm -rf generated/*
	rm -rf __pycache__/
	rm -rf .pytest_cache/
	find . -name "*.pyc" -delete
	find . -name ".DS_Store" -delete
	@echo "Cleanup complete"

setup: install
	@echo "Setting up development environment..."
	@mkdir -p generated
	@echo "Development environment ready"
