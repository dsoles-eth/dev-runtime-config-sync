# Dev Runtime Config Sync

[![Python Version](https://img.shields.io/pypi/pyversions/dev-runtime-config-sync)](https://pypi.org/project/dev-runtime-config-sync/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![PyPI Version](https://img.shields.io/pypi/v/dev-runtime-config-sync)](https://pypi.org/project/dev-runtime-config-sync/)
[![Stars](https://img.shields.io/github/stars/devops-examples/dev-runtime-config-sync?style=social)](https://github.com/devops-examples/dev-runtime-config-sync)

**Dev Runtime Config Sync** is a robust CLI utility designed to synchronize and validate local development configuration against production environment settings. Built for DevOps engineers and backend developers working on microservices, this tool prevents deployment failures by ensuring configuration parity between environments before artifacts are released.

## Features

- **Configuration Synchronization**: Seamlessly syncs local `.env` files and YAML config templates to match production standards.
- **Drift Detection**: Automatically identifies configuration differences between local and production environments to catch misconfigurations early.
- **Health Validation**: Verifies that all required production services and dependencies are available locally before deployment.
- **Secret Injection**: Securely manages secrets injection with environment-specific masking and validation.
- **Reporting**: Generates detailed configuration parity reports for team visibility and audit trails.
- **Rollback Support**: Provides safe rollback options if a synchronization causes service conflicts or instability.

## Installation

The project requires Python 3.8 or higher. Install the package via PyPI:

```bash
pip install dev-runtime-config-sync
```

Alternatively, install from source:

```bash
git clone https://github.com/devops-examples/dev-runtime-config-sync.git
cd dev-runtime-config-sync
pip install -e .
```

## Quick Start

To sync your local configuration files with the production template in a single command, run:

```bash
$ dev-runtime-config-sync sync --target production --env local

[INFO] Starting configuration sync...
[INFO] Connecting to production remote config...
[INFO] Pulling template 'prod-app-config.yaml'...
[INFO] Merging local overrides...
[INFO] Secret injection complete. Masking sensitive keys...
[SUCCESS] Configuration synced successfully. 3 drift items resolved.
```

## Usage

The CLI provides several subcommands to manage configuration lifecycle and validation.

### Sync Configuration
Synchronizes local environment files with production templates.
```bash
dev-runtime-config-sync sync --target production --dry-run
```

### Detect Drift
Identifies differences between local and production configurations without applying changes.
```bash
dev-runtime-config-sync drift detect --env staging --prod target-api
```

### Validate Health
Checks local service availability required for production parity.
```bash
dev-runtime-config-sync health validate --services db,cache,message-queue
```

### Manage Secrets
Handles secret injection with masking for