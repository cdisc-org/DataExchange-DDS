"""Traceability tools for DDS instances: the lineage graph, linked instances, the validator
rules (LN, LK, MP, CF), and the ``dds`` command line.

Library use::

    from dds import validate
    report = validate("profiles/define-xml-adam/examples/example-adsl-minimal.json")
    for finding in report.findings:
        print(finding.rule, finding.location, finding.message)
"""

__version__ = "0.1.0"

from .canonical import canonicalize, checksum  # noqa: E402
from .instance import Instance, load_instance  # noqa: E402
from .links import LinkSet  # noqa: E402
from .validate import validate  # noqa: E402

__all__ = ["__version__", "canonicalize", "checksum", "Instance", "load_instance", "LinkSet", "validate"]
