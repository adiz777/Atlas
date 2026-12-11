"""Versioned HTTP API for the ATLAS core engine.

This package holds the transport layer:

* :mod:`atlas.core.api.versioning` — the contract standards every versioned
  endpoint must obey (error envelope, pagination envelope, sorting).
* :mod:`atlas.core.api.errors` — the ATLAS error envelope and the exception
  handlers that translate domain errors into HTTP responses.
* :mod:`atlas.core.api.content` — the shared content CRUD implementation,
  built into a router per API version so the versions cannot drift apart.

Business rules live in :mod:`atlas.core.services`; this package only
translates between HTTP and those services.
"""

__all__: list[str] = []
