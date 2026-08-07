# C13 C6 Root-Only Environment Migration Sequence

**Lifecycle:** Complete and accepted

```mermaid
sequenceDiagram
    participant Operator
    participant Migrator as C6 Migrator
    participant Secret as Protected Environment
    participant Installer as Host Installer
    participant Launcher as NetBox Launcher
    participant Validators

    Operator->>Migrator: Run check
    Migrator->>Secret: Validate root service-group mode 0640
    Migrator->>Validators: Prove C6-only ownership and zero sessions
    Migrator->>Installer: Confirm launcher-only replacement plan
    Migrator-->>Operator: No-change plan

    Operator->>Migrator: Separately approved apply
    Migrator->>Migrator: Create marker and back up old launcher
    Migrator->>Secret: Remove group read and set root-only mode 0600
    Note over Secret,Launcher: New sessions fail closed during the handoff
    Migrator->>Installer: Atomically install root-only launcher
    Migrator->>Secret: Compare bytes in memory and verify denials
    Migrator->>Launcher: Run local lifecycle and product checks
    Migrator->>Validators: Run smoke, policy, ownership, and residue checks

    alt All validation passes
        Migrator->>Migrator: Remove marker and retain launcher backup
        Migrator-->>Operator: C6 migrated; remote closeout pending
    else Handled failure
        Migrator->>Launcher: Restore old launcher
        Migrator->>Secret: Restore service-group mode 0640
        Migrator-->>Operator: Transitional state restored
    else Restoration cannot be proven
        Migrator->>Migrator: Retain root-only transaction marker
        Migrator-->>Operator: Stop for explicit recovery review
    end
```

Secret bytes are never copied to the recovery backup, hashed, emitted, or
placed in a command argument or process environment. Existing containers do not
depend on subsequent host-file reads and continue until their normal shutdown.
