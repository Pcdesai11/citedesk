# Engineering On-Call Runbook

Document ID: ENG-ONCALL-2026
Owner: Platform Engineering
Classification: Internal

## Rotation

On-call is a weekly rotation starting Monday at 10:00 Pacific. Primary and secondary engineers are scheduled in PagerDuty. A person may not be primary for two consecutive weeks unless the engineering manager approves a swap.

The primary engineer must acknowledge a page within 15 minutes. If the primary does not acknowledge, PagerDuty escalates to secondary after 15 minutes and to the engineering manager after 30 minutes.

## Severity levels

| Severity | Definition | Acknowledge | Status updates |
| --- | --- | --- | --- |
| SEV-1 | Customer-facing outage or data loss | 15 minutes | every 30 minutes |
| SEV-2 | Degraded feature, workaround exists | 30 minutes | every 2 hours |
| SEV-3 | Minor bug, no customer impact | next business day | as needed |

SEV-1 incidents require an incident commander. The commander is usually the on-call primary until a manager joins.

## First response checklist

1. Acknowledge the page in PagerDuty.
2. Open the incident channel `#inc-YYYYMMDD-<short-name>`.
3. Check the service dashboard in Grafana for error rate, latency, and saturation.
4. Determine blast radius: which customers, regions, and APIs are affected.
5. If customer impact is confirmed, declare SEV-1 or SEV-2 and page the incident commander if you are not already filling that role.

## Rollback

Production deploys use blue/green on Kubernetes. The fastest safe rollback is:

```
kubectl rollout undo deployment/<service> -n production
```

Database migrations are not rolled back automatically. If a migration caused the incident, freeze writes and page the data platform on-call.

## Handoff

Outgoing primary writes a handoff note covering open incidents, noisy alerts, and risky deploys. Handoff happens Monday 10:00 Pacific in `#eng-oncall`.
