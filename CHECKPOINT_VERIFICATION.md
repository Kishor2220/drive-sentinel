# Retain and verify a checkpoint offline

End the examination and check the local report. On an examiner-controlled Windows account, use a new manifest filename at an independently protected destination. The exporter signs a consistent snapshot of every finalized session, checks the local signatures and evidence, and refuses to overwrite an existing manifest. It exports session IDs and cryptographic metadata. Additional sessions may be recorded after export.

```powershell
.\.venv\Scripts\python.exe -m tools.checkpoints export .runtime D:\ExaminerArchive\exam-001.json
Get-FileHash -Algorithm SHA256 D:\ExaminerArchive\exam-001.json
```

Retain the printed Ed25519 public-key fingerprint, manifest file hash and export date in a separate trusted record. Establish the fingerprint while the examiner trusts the machine. A second directory on the same writable account provides independent protection only if another custody mechanism prevents replacement. A printed digest, separately controlled account or offline medium can anchor the record without a subscription.

To verify a restored runtime, first compare the selected manifest's SHA-256 to that trusted record. Substitute the recorded **public-key** fingerprint in the following command. The verifier opens SQLite read-only. It uses the retained public key and checks every anchored session, canonical event chain, final checkpoint and evidence image. It does not require the local private key or template decryption.

```powershell
.\.venv\Scripts\python.exe -m tools.checkpoints verify .runtime D:\ExaminerArchive\exam-001.json --fingerprint YOUR_RECORDED_PUBLIC_KEY_SHA256
```

Exit 0 identifies the number of matching externally anchored sessions. Exit 1 indicates an invalid input, signature failure, missing record or integrity mismatch. Preserve the suspect runtime for review. A green dashboard report verifies local integrity only. The manifest covers its listed finalized sessions; an earlier valid manifest cannot attest later sessions. Protection from coherent rollback depends on retaining the intended manifest and fingerprint independently.
