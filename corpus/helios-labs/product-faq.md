# Helios Control Plane Product FAQ

Document ID: PROD-FAQ-2026
Owner: Product
Classification: Internal

## What is Helios Control Plane?

Helios Control Plane is the internal name for the customer-facing platform that schedules batch jobs, stores artifacts, and exposes the Helios API. The public product name is Helios Cloud.

## Rate limits

The default API rate limit for a Growth plan tenant is 120 requests per minute, with a burst of 30. Enterprise tenants receive custom limits defined in the contract. Rate-limited requests return HTTP 429 with a `Retry-After` header.

Internal load tests against production require SRE approval. Staging has a hard cap of 300 requests per minute per tenant so a test cannot leak into shared capacity.

## Data retention

Customer job logs are retained for 30 days on Growth and 180 days on Enterprise. Deleted artifacts are recoverable for 7 days, then permanently removed. Backups of the control-plane database are kept for 35 days.

## Regions

Helios Cloud currently serves `us-east-1` and `eu-west-1` for customers. `us-west-2` is used for disaster recovery and is not a customer-facing write region. A customer tenant is pinned to one write region.

## Support SLAs

Enterprise support: first response within 1 hour for SEV-1, 4 hours for SEV-2. Growth support: first response within 8 business hours. Support hours are 08:00 to 20:00 Pacific, excluding US federal holidays.

## Feature flags

New product features ship behind flags in LaunchDarkly. A flag may not stay at 100% dark launch for more than 30 days without a product review. Flags that change billing behavior require Finance sign-off.
