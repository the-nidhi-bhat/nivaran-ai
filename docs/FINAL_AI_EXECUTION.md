# Final AI execution ledger

Base 42d2b15a8eaeac4e1f78bfbdcab45ade3526ac93 on integration/v4-release-candidate. Git confirmed both 4d20eba95b043921473a343c5cf99d363d11e163 and a79534dced05c6a76c27a9ab2e029bf601a36339 are ancestors. Work is isolated on feature/v4-final-ai.

## Intake and model preparation

The Q4_K_M file completed its range-resumed transfer at 1,117,320,736 bytes. SHA-256 matched 6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e. Both model metadata and LICENSE at Qwen/Qwen2.5-1.5B-Instruct-GGUF revision 91cad51170dc346986eccefdc2dd33a9da36ead9 specify Apache License 2.0. The existing pinned llama.cpp Vulkan b13024 archive and executable are recorded in V4_LLM_SECURITY_HANDOVER.md. No legacy Python GPU packages are needed by the native transport.

The first integrated-checkpoint hardware check returned 624,952 KiB available RAM, 5,757 MiB free VRAM and 0% GPU utilization. The operator requires confirmed exclusive access and at least 4 GiB available RAM immediately before loading. CPU-only tests do not demonstrate Qwen invocation.

The old Marathi-English control stated only that garbage was present. The Category Master distinguishes missed collection from open dumping. Before editing, one of two fresh missed-collection controls was misclassified, both dumping controls were correct, an ambiguous waste control received an unsupported dumping suggestion, and a mixed electrical-hazard control retained protection. The amended intake path uses collection/dumping evidence, otherwise asks for clarification in the supplied language. The original benchmark labels are preserved. Six fresh development regressions passed, including the protected case. Indic BM25 tokens now retain combining marks. Together with two existing RootCause Radar gating tests, the focused run passed 9 tests in 3.43 seconds. Incident gating tests used controlled scores, not live multilingual embeddings.

## Old provisioner account rotation

The old distributed provisioner used one published password for four roles. In a disposable synthetic database all four roles were exercised with a generated stand-in for that password. For each role, two bearer sessions were opened, an authenticated POST /api/auth/password changed the credential, GET /api/auth/me returned 401 for both old sessions, the old password returned 401 at login and the replacement returned 200. No existing operator account was changed.

For affected real demo instances, the authorized operator should restrict access to the local instance, identify the four accounts, and use each account's authenticated password-change flow with its current password and a distinct private replacement of 12–128 characters. The rotation transaction revokes all sessions, removes its recovery code and records PASSWORD_CHANGED. Verify the old session and login failures for each account. Independently verify the account owner before restoring access if a credential has already been changed. Enroll new recovery codes privately after rotation and update the corresponding NIVARAN_DEMO_*_PASSWORD values outside Git. Re-running provisioning alone does not rotate an existing credential.
