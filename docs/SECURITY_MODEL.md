# Security model

Each session event is canonical JSON, SHA-256 chained, and checkpoint-signed with Ed25519 on session end. Saved evidence hashes are committed in the chain. Reports verify ordering, signatures, and evidence digests. This is tamper-evident, not tamper-proof: a privileged operator controlling runtime storage and signing keys can delete or replace the complete system state.
