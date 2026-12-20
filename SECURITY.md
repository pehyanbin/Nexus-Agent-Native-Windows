# Security model

Nexus is intended for one trusted local OS account. Run it under a regular user and use a private directory on a local disk. It has not received an independent security audit.

## Local boundary

- The backend binds IPv4 loopback. A fresh session capability is passed in a URL fragment and stored in the browser tab. API calls require that bearer capability. Keep the launcher terminal and URL private. Restarting invalidates it. Do not expose the port, enable cross-origin access, run the app from an untrusted working directory or share the browser profile.
- Provider keys and header values are write-only settings. The backend stores ciphertext in SQLite and a separate Fernet key under the private data directory. The key is created with mode 0600 on POSIX. Windows users should protect the directory with account ACLs. This protects a database copy alone. A process that can read both files can decrypt secrets. Use disk encryption and keep backups protected.
- Chats, tool inputs and observations, task checkpoints, project files, document text and historical snapshots are local plaintext. Retention applies to approved project-memory items on access, across all projects. Deleting a memory does not purge its mentions from conversations or file backups. Deleting a conversation removes its task records. To reset completely, stop the server, inspect and back up what you need, then remove the private data directory.
- The backend omits stored credential values from profile responses and removes known strings and common secret forms in model and tool data. Redaction cannot identify every possible secret, especially encoded or fragmented values. Keep secrets out of files, user prompts, URLs, model names, shell commands and logs. The UI necessarily receives text typed into a credential field before saving it.

## Data flow and approvals

The selected provider receives text from your prompt, recent exchanges, attachments, enabled project memory and approved observations. Sending a message authorizes that request. A hosted provider can keep data under its own policy. Use a trusted local endpoint for private work. Discovery and testing contact the configured endpoint. The backend rejects plain HTTP except for loopback and disables environment proxies and automatic provider redirects.

Agent actions pass through a registry, JSON Schema validation, current permissions, and event-specific one-time approvals. Chat disables tools. Plan allows read-only operations. Commands, file changes, memory writes, web requests and model-initiated file reads require review. File uploads are explicit local writes. Direct inspector requests are initiated by the user and use the same execution tools. Review arguments, paths, commands, and outgoing queries. A command approval authorizes the entire command, including subprocesses and any successful changes in its staged tree. Do not approve opaque scripts or instructions copied from untrusted content.

The agent labels observations and documents as untrusted and suppresses provider reasoning fields. This reduces prompt-injection risk but cannot make a model reliable. Generated claims may be wrong. Inspect action status, output, source links and file history. Raw HTML and remote image embedding are disabled in rendered assistant Markdown. Manually opening a source link uses the browser's own networking and privacy settings.

## Runner and files

The runner uses a prebuilt local image, a nonzero numeric UID, dropped capabilities, no privilege escalation, a read-only root, an offline network, bounded temporary space and limits on CPU, memory, processes, file size, output and time. It mounts only a disposable project copy. Do not provide a remote Docker context or a Docker socket to the container. Docker and the trusted runner image are part of the security boundary. Use an isolated VM for hostile workloads. A host bind mount is not a total disk quota. A large number of writes could consume disk before the post-run check. Host file synchronization is per file, not transactional across an entire tree. Stop and review after a crash or partial synchronization.

The workspace rejects traversal, symlinks, hard-linked files, device files and unsupported paths. Agent actions are serialized per project for filesystem tools and commands. Do not edit backing directories concurrently from host processes. Local races, malicious same-account programs and a compromised container runtime are outside this boundary. PDF and DOCX readers operate in the backend. Only open documents from sources you trust. Keep parsing dependencies updated.

Research allows HTTP/S on ports 80 and 443. The client resolves each redirect, rejects non-public answers, connects to a validated IP using the original host for TLS and limits response size and redirects. It returns plain text, does not execute page scripts and stops on verification or rate limits. Restricted networks may block direct DNS or HTTPS. Respect site terms and avoid private data in queries.

## Incident response

Stop the task and close the server. If a container might have survived a crash, inspect local Docker containers named with the `nexus-` prefix and stop the affected one. Review workspace history and restore affected files. Revoke potentially exposed provider keys with the provider, clear saved credentials and restart the app. Avoid sharing raw task exports when reporting a problem.

Windows runner uses Hyper-V isolation, ContainerUser, offline networking and CPU/memory limits. Linux-only flags (capabilities, tmpfs, UID and ulimits) do not apply. Windows root filesystem is disposable but not read-only; disk usage is not fully bounded. No native host execution fallback is provided. Windows runtime isolation and mount permissions require validation on the target host before use.
