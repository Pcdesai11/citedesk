# Incident Response Policy

Document ID: SEC-IR-2026
Owner: Security and SRE
Classification: Internal

## Scope

This policy covers production incidents, security incidents, and privacy incidents. On-call operational response lives in ENG-ONCALL-2026. This document defines declaration, communication, and post-incident requirements.

## Declaration

Any engineer may declare an incident. Customer-facing unavailability lasting more than 5 minutes is automatically a SEV-1. Confirmed unauthorized access to customer data is a security SEV-1 even if the product is still serving traffic.

The incident commander owns:

- severity
- customer communication timing
- the decision to invoke disaster recovery

## Communication

For SEV-1, Customer Success must be notified within 20 minutes of declaration. External status page updates are published by the incident commander or a designated communications lead. Engineers must not post incident details on social media or personal blogs.

Security incidents involving personal data require Legal to be notified within 1 hour. If the incident may trigger a regulatory notice, Legal owns the external timeline.

## Evidence

Preserve logs, traces, and chat transcripts. Do not wipe a compromised host before Security snapshots it. Incident channels are retained for 2 years.

## Post-incident review

A blameless post-incident review is required for every SEV-1 and for any SEV-2 lasting longer than 4 hours. The review document is due within 5 business days. Action items have an owner and a due date. Repeat incidents with no closed action items are escalated to the VP of Engineering.

## After-hours compensation

Engineers who work more than 2 hours on a SEV-1 outside business hours receive a compensatory half day, scheduled with their manager within 14 days.
