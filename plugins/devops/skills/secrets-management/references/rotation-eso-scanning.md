# Rotation, External Secrets Operator and secret scanning

## Secret Rotation

### Automated Rotation with AWS

AWS Secrets Manager invokes the rotation Lambda once per step with `event['Step']` and `event['ClientRequestToken']`. Skeleton (illustrative; the helpers are yours to implement):

```python
import boto3

sm = boto3.client("secretsmanager")

def lambda_handler(event, context):
    arn, token, step = event["SecretId"], event["ClientRequestToken"], event["Step"]
    if step == "createSecret":    # generate a new value, store it as AWSPENDING
        sm.put_secret_value(SecretId=arn, ClientRequestToken=token,
                            SecretString=new_secret_json(), VersionStages=["AWSPENDING"])
    elif step == "setSecret":     # apply the AWSPENDING value to the database/service
        set_credentials_in_service(arn, token)
    elif step == "testSecret":    # log in with the AWSPENDING value
        test_credentials(arn, token)
    elif step == "finishSecret":  # promote AWSPENDING to AWSCURRENT
        current = next(v for v, st in sm.describe_secret(SecretId=arn)["VersionIdsToStages"].items()
                       if "AWSCURRENT" in st)
        sm.update_secret_version_stage(SecretId=arn, VersionStage="AWSCURRENT",
                                       MoveToVersionId=token, RemoveFromVersionId=current)
```

Each step must be idempotent (Secrets Manager retries). Prefer the AWS-provided rotation templates for supported databases.

### Manual Rotation Process

1. Generate new secret
2. Update secret in secret store
3. Update applications to use new secret
4. Verify functionality
5. Revoke old secret

## External Secrets Operator

### Kubernetes Integration

```yaml
apiVersion: external-secrets.io/v1
kind: SecretStore
metadata:
  name: vault-backend
  namespace: production
spec:
  provider:
    vault:
      server: "https://vault.example.com:8200"
      path: "secret"
      version: "v2"
      auth:
        kubernetes:
          mountPath: "kubernetes"
          role: "production"

---
apiVersion: external-secrets.io/v1
kind: ExternalSecret
metadata:
  name: database-credentials
  namespace: production
spec:
  refreshInterval: 1h
  secretStoreRef:
    name: vault-backend
    kind: SecretStore
  target:
    name: database-credentials
    creationPolicy: Owner
  data:
    - secretKey: username
      remoteRef:
        key: database/config
        property: username
    - secretKey: password
      remoteRef:
        key: database/config
        property: password
```

## Secret Scanning

### Pre-commit Hook

```bash
#!/bin/bash
# .git/hooks/pre-commit

# Check for secrets with TruffleHog
docker run --rm -v "$(pwd):/repo" \
  trufflesecurity/trufflehog:latest \
  filesystem --directory=/repo

if [ $? -ne 0 ]; then
  echo "❌ Secret detected! Commit blocked."
  exit 1
fi
```

### CI/CD Secret Scanning

```yaml
secret-scan:
  stage: security
  image: trufflesecurity/trufflehog:latest
  script:
    - trufflehog filesystem .
  allow_failure: false
```

