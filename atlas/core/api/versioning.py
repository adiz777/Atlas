"""
API Versioning and Contract Design for Project ATLAS Core Engine.

This module defines the API versioning strategy, contract policies,
and provides the infrastructure for managing multiple API versions.

Versioning Strategy: URL-based versioning
-----------------------------------------
- Format: /api/{version}/... where version is semver (v1, v2, etc.)
- Default version: v1 (backward compatible)
- Discovery: /api-versions endpoint lists available versions

Version Boundary Policies
------------------------
- MAJOR version bump (v1 → v2): Breaking changes only
  - New endpoints can be added
  - Existing endpoints cannot be modified or removed
  - Deprecation period: 2 release cycles before removal
- MINOR version bump (v1.0 → v1.1): Non-breaking additions
  - New endpoints, fields, query parameters
  - Existing behavior must remain unchanged
- PATCH: Bug fixes, performance improvements without behavior change

Version Deprecation Policy
--------------------------
- Deprecation header: `X-API-Deprecated: true`
- Deprecation date header: `X-API-Deletion-Date: YYYY-MM-DD`
- Sunset date: Minimum 90 days notice before endpoint removal
- Removal notification: `X-API-Removal-Notice` header

API Contract Standards
-----------------------
- All responses must include consistent field ordering
- Error format: `{"error": {"code": "ERR_xxx", "message": "..."}}`
- Pagination: `{"page": 1, "per_page": 20, "total": 100, "items": [...]}`
- Filtering: Consistent query parameter names across versions
- Sorting: `sort=field&order=asc|desc` format
- Field selection: `?fields=id,title,body` parameter

Version Compatibility Matrix
-----------------------------
v1: Stable, production-featured. All new development targets v2.
v2: Current active version. Introduces enhanced features and
     improved design. v1 remains operational for backward compatibility.

Migration Guide
----------------
1. Clients should transition from v1 to v2 over 2 release cycles
2. v1 endpoints remain functional during migration period
3. Deprecation headers sent on all v1 responses after v2 GA
4. Final v1 removal after 90-day notice post-v2 GA

Current Version: v1.0.0
Next Version: v2.0.0 (planned)
Deprecation Start: v1.1.0 (planned)
Sunset Date: v1.2.0 (planned)
"""
