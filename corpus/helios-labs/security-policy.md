# Information Security Policy

Document ID: SEC-POL-2026
Owner: Security
Classification: Internal

## Access control

Production access is granted through role-based access control in Okta. Standing production admin access is prohibited. Engineers request just-in-time access through the access portal; grants expire after 8 hours.

New employees receive least-privilege access on day one. Access reviews run quarterly. Managers who do not complete an access review within 10 business days have their team's unused admin roles suspended.

## Secrets

Policy ID: SEC-SEC-2026

Secrets must be stored in HashiCorp Vault. Secrets in source control, tickets, or chat are treated as compromised and must be rotated immediately.

Production credentials rotate every 90 days. Service-to-service tokens rotate every 30 days. Shared personal passwords are forbidden.

## Data handling

Customer production data may only reside in approved AWS accounts in `us-east-1` and `us-west-2`. Copying production data to a laptop, personal cloud storage, or a non-production analytics tool is prohibited unless Security issues a written exception.

PII fields (email, phone, government ID) are encrypted at rest with AES-256. Application logs must not contain raw PII. If PII is logged accidentally, the owning team files a security incident within 4 hours.

## Laptops and endpoints

Company laptops use full-disk encryption and must lock after 5 minutes of inactivity. Lost devices are reported to IT Security within 4 hours, matching the employee handbook.

USB mass storage is blocked by device policy. Exceptions require Security approval.

## Vulnerability management

Critical vulnerabilities in internet-facing services must be patched within 7 days. High severity issues have a 30-day SLA. Security scans run nightly. Findings are tracked in the security backlog, not in email.

## Vendor access

Vendors with access to customer data complete a security review before onboarding. Vendor access is time-boxed and logged. A vendor breach affecting Helios data is handled as a Helios security incident.
