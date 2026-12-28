# ActionOS migration to Arduino UNO Q

Updated 28 December 2026. Replace the example hostname and IP address with your board's values.

**Phase 3 voice and display test passed.** Resume with repeated wake tests, remaining feature checks and longer power monitoring. Keep Windows available for rollback.

## Prompt for the next session

> Both USB devices are connected. Check repeated wakes, Tamil follow-ups, remaining Phase 3 features, phone pairing and sustained power stability. Preserve the board environment, Windows setup and local changes. Keep secrets out of chat and Git. Avoid launching duplicate processes.

## Current operation

On Windows, open a management shell with the following PowerShell commands. Keep the private key on this laptop. To reopen the panel tunnel, add `-N -L 127.0.0.1:18766:127.0.0.1:8765` before the hostname when the port is free. Browse to http://127.0.0.1:18766/panel/.

```powershell
$key = "$HOME\.ssh\actionos_unoq"
ssh -i $key -o "UserKnownHostsFile=$key.hosts" -o StrictHostKeyChecking=yes arduino@unoq.local
```

If hostname resolution fails, check wlan0 over USB. Use the current address with the existing host key pin. The address below is an example.

```powershell
ssh -i $key -o "UserKnownHostsFile=$key.hosts" -o HostKeyAlias=unoq.local -o StrictHostKeyChecking=yes arduino@192.0.2.10
```

Run these checks on the board after reboot. Compare the boot ID with the previous one.

```bash
cat /proc/sys/kernel/random/boot_id
systemctl --user is-active actionos-{connect,panel,respeaker}
curl -fsS http://127.0.0.1:8765/health
~/actionos/.venv/bin/python -m serial.tools.list_ports -v
```

The P4 bridge checks the SHA-256 fingerprint of the uppercase USB serial number in auto mode. For another P4, update P4_SERIAL_SHA256 using the verified device serial.

The two bridge units in ~/.config/systemd/user start with Connect and wait for its health endpoint. They use the auto port argument and rescan for the paired serial numbers. ReSpeaker also checks VID 303A and runs with --commands --playback. Active services can be waiting for USB devices. Confirm hardware separately.

On the UNO Q, check `systemctl --user status actionos-connect`. View `~/actionos/backend/.connect/pair.txt` privately for the current URL, code and certificate fingerprint. These rotate at restart. Stop the service for rollback with `systemctl --user disable --now actionos-connect`.

## Last verified setup

| Item | Observation |
|---|---|
| Board | Arduino UNO Q, ARM64 Linux, user `arduino`, Python 3.13.5 |
| Network | `unoq.local` resolved to `192.0.2.10`. Laptop was `192.0.2.11`. Both addresses can change. |
| Access | USB ADB and authenticated SSH verified. Dedicated laptop key and USB-verified host key pin. |
| Resources | 3.6 GiB RAM reported, 1.2 GiB available. 32 GB nominal storage. Separate writable `/home/arduino` had 7.8 GB free. Root had only 428 MB free. |
| Python | `/home/arduino/actionos/.venv/bin/python` 3.13.5 and pip 26.3.1 verified |
| Laptop USB 1 | ESP32-P4 display on COM7, serial `<paired-serial>` |
| Laptop USB 2 | UNO Q on COM8, USB ID `2341:0078`, ADB serial `<adb-serial>` |
| ReSpeaker Lite | Unplugged to free COM8. Its bridge exited on identity mismatch. Serial `<paired-serial>`. Never send speaker commands to the UNO Q. |

The laptop has only two USB ports. Keep the UNO Q connected by USB while validating Wi-Fi login. The first backend tests can run without a hub. The final layout uses the UNO Q's USB-C port with a powered hub, connecting both the P4 and ReSpeaker. Confirm the power budget and data support for both devices before disconnecting the laptop. See the [Arduino UNO Q setup guide](https://docs.arduino.cc/tutorials/uno-q/single-board-computer).

## Source of truth

- Main working branch is `voice/alexa-s3`. Check `git status --short --branch` before deploying.
- The P4 runs display branch `display/madurai-p4` commit `f1636f8`, built via GitHub Actions. Keep its matching bridge for Kitchen cards, Maps editing, loading and background map updates. The display worktree is `.sf/p4-align`. No ESP firmware changes are planned for this migration.
- Windows baseline was 57 passing backend tests. Recheck with isolated test storage. See [README.md](README.md) for the existing Windows workflow.

## Phase 1 — Confirm access and prepare Python

1. Recheck App Lab and board identity from PowerShell. These commands are read-only on the board.

   ```powershell
   $adb = "$env:LOCALAPPDATA\Arduino15\packages\arduino\tools\adb\32.0.0\adb.exe"
   & $adb devices -l
   & $adb -s "<adb-serial>" shell 'hostname; ip -4 -brief address show wlan0; df -h / /home/arduino; free -h; python3 --version'
   Test-NetConnection unoq.local -Port 22
   ```

2. Verify the SSH host key against the board over USB and test `ssh arduino@unoq.local`. Use the board's own login or an authorized SSH key. Keep passwords private. Retain ADB access if network login is unavailable.
3. Check for existing Python environment tools and ARM64 wheel support. Create the project under `/home/arduino/actionos` and an isolated virtual environment there. Prefer a user-local installer under the home partition if `ensurepip` is still missing. Check root space before system packages. Keep caches and temporary builds under home. Avoid modifying App Lab's runtime.

**Checkpoint:** verify the environment's Python executable and package installer, then record remaining disk space.

## Phase 2 — Stage and test the backend

1. Transfer the current backend source, dependencies, tests and required browser assets. Use an explicit file list. Exclude Windows virtual environments, Git metadata, build products, private recordings, logs, `backend/.env`, `backend/.connect/`, `backend/data/` and generated `display/setup.js`.
2. Install `backend/requirements.txt` into the Linux environment. Verify imports and run `python -m unittest discover -s backend` from the project root with a temporary `APARNA_MEMORY_PATH`. Identify any Linux or ARM64 incompatibilities.
3. Provision provider settings privately using `backend/.env.example` as the checklist. Include Google Maps starting coordinates. Generate a persistent Linux Fernet key for `ACTIONOS_VAULT_KEY` and protect the service environment with owner-only permissions. Windows DPAPI vault entries cannot be reused directly. Re-pair connectors through ActionOS Connect.
4. Set `APARNA_MEMORY_PATH=/home/arduino/.local/share/aparna/memory.db`. Keep it outside deployment files. Preserve the Windows database. Decide separately whether to migrate existing private history using a consistent SQLite backup.
5. From the project root, launch one instance of `python -m backend.src.connect <current-board-Wi-Fi-IPv4>`. Verify `http://127.0.0.1:8765/health` and `/panel/` on the board. Use an SSH tunnel for laptop access to the loopback panel. Connect uses HTTPS on the LAN at port 8443. Verify phone pairing and current setup address. Keep the backend single-worker because display state is in memory.

**Checkpoint:** browser controls, Kitchen, Maps, favourite places and conversation memory work on Linux before moving peripherals.

## Phase 3 — Move USB peripherals and verify

1. Confirm wireless access survives a reboot, then power down safely before changing the USB arrangement. Connect the P4 and ReSpeaker through a compatible externally powered USB-C hub on the UNO Q.
2. Run `python -m serial.tools.list_ports -v` and inspect `/dev/serial/by-id/`. Verify both serial numbers and grant the service user serial access. Both bridges currently compare the supplied port with pyserial's device name. Resolve stable symlinks to actual device paths at connection time or match serial numbers directly, including after reconnects. Preserve the identity checks.
3. Start `backend/panel_bridge.py <P4-port>` and `backend/respeaker_bridge.py <speaker-port> --commands --playback` with the same environment and local backend. Keep the speaker token consistent with Connect.
4. Test wake, recording, English and Tamil follow-ups, playback, a full news response, Kitchen scrolling, Maps editing and Home during loading, attraction ratings, Zomato lookup, and LinkedIn draft review and discard. Do not order or publish during testing.

## Phase 4 — Standalone operation and rollback

- Configure systemd services for Connect and both bridges with the correct working directory, virtual environment, network readiness, restart policy and USB reconnect handling. Handle IP changes before starting Connect.
- Reboot and check memory persistence, phone pairing, both USB devices, network recovery and operation without the laptop. Online providers still need internet access.
- If a blocker appears, keep the Windows project and credentials intact. Stop the UNO Q services before moving the peripherals back. Recheck USB identities and the laptop Wi-Fi address, then resume the original Windows backend and bridges using the README.

## Progress log

- 2026-12-28 — Verified USB shell, Wi-Fi hostname, SSH reachability, storage and Python prerequisites. Next action is Phase 1. No deployment changes made.
- 2026-12-28 — Phase 1 complete via USB ADB <adb-serial>. Wi-Fi 192.0.2.10 matched unoq.local. SSH verified against the ED25519 host key read over USB. Batch login failed. Keep USB connected until authenticated login works.
- Created ~/actionos/.venv with --without-pip and bootstrapped pip from bootstrap.pypa.io inside it. Use TMPDIR=$HOME/actionos/.tmp and umask 077. Installed requirements from wheels only. Imports and pip check passed. Remaining space was 7.6 GB on home and 428 MB on root.
- Staged current backend sources, tests, requirements, example settings and browser assets. No Windows secrets, history or firmware transferred. First Linux run failed only in connector storage. Added an ephemeral Fernet key to backend/test_connect.py and reran before provisioning. All 57 tests passed on Linux and Windows with temporary memory paths. The sandboxed Windows run stalled and was stopped. The Windows rerun outside the sandbox passed.
- Created board-only backend/.env (0600) with a persistent Fernet key and APARNA_MEMORY_PATH=/home/arduino/.local/share/aparna/memory.db. Vault round trip passed. Preserve this file. Provider values and Maps coordinates remain unset.
- Ran one Connect instance from ~/actionos. Board-local GETs returned 200 for /health, /panel/ and https://192.0.2.10:8443/ with self-signed certificate verification skipped. Verified generated setup URL. Stopped Connect and confirmed ports closed. Restart with umask 077 and .venv/bin/python -m backend.src.connect <current-Wi-Fi-IPv4>. Use fresh pairing details. Phone pairing, interactive features, persistent history across restarts and USB peripherals remain unverified.
- 2026-12-28 — Phase 2 continued. Transferred all ten populated example settings via verified SSH after USB transfer failed. Removed the temporary file. Swiggy was unset. Preserved the Linux vault key, initialized persistent memory and verified 0600 permissions. No Windows history or DPAPI vault copied. Added ActionOS_Display.html on board.
- Enabled user lingering and ~/.config/systemd/user/actionos-connect.service on board. ~/actionos/run-connect.sh waits for wlan0 and exits on address changes for systemd restart. Verified active with no restarts. Boot recovery and IP change testing pending. Laptop tunnel is optional for management. No bridge services yet.
- Verified panel rendering in Edge over SSH, all browser assets, live lemon rice recipe and steps, Madurai Junction map image, 10 rated nearby places, destination selection and Home. Laptop HTTPS test pinned the certificate from USB, paired, accessed entries, locked and confirmed access denied. Physical phone test still pending. Other providers have not been live-tested.
- Mi 10000 mAh power bank reported. Confirm output ratings and powered USB-C data hub before changing wiring. Arduino specifies 5 V at 3 A for the board. See https://docs.arduino.cc/tutorials/uno-q/power-specification.
- 2026-12-28 — Phase 3 software installed. 59 tests passed on Windows and UNO Q, including mocked port reassignment, duplicate serials and vendor mismatch. Connect recovered on 192.0.2.10 after Wi-Fi changed. Pinned SSH by IP worked. Verified both bridges restarted with Connect and health returned. No external USB serial devices attached. ADB reboot returned closed and Linux requires interactive authentication for reboot. Use sudo systemctl reboot in a private SSH terminal and verify the boot ID changes.
- Hardware reported as Zebronics TA700 and Mi power bank rated 5 V / 3 A. Combined power budget and hub passthrough remain unverified. Keep USB wiring intact until SSH recovery and safe shutdown. Test hardware incrementally with adequate power.
- 2026-12-28 — Verified user-initiated reboot by changed boot ID, pinned Wi-Fi SSH at 192.0.2.10, lingering enabled and all three user services active with zero restarts. Health reported running. Local panel and LAN HTTPS returned 200. Only internal ttyS0–3 were enumerated. Phone pairing and physical peripherals still pending.
- 2026-12-28 — Standalone hub boot verified. No laptop ADB. Pinned SSH worked at 192.0.2.10. Linux enumerated the USB hub and card reader. All three services became active with zero restarts, health running, panel and LAN HTTP 200. No external serial devices or power telemetry yet. Next test is P4 only.
- 2026-12-28 — P4 detected on /dev/ttyACM0, serial <paired-serial>. New boot observed since hub-only test. Cause unknown. All services recovered. Live lemon rice Kitchen test received two P4 acknowledgements and returned to Home. Check whether restart was intentional before increasing USB load.
- 2026-12-28 — Both paired devices verified on UNO Q. P4 on ttyACM0, ReSpeaker on ttyACM1. First wake acknowledgement expired. Second wake captured 192000 PCM bytes, opened Kitchen, received two P4 confirmations, reported PLAYED and returned to READY. User confirmed success. All services showed zero restarts during this test. Boot ID changed since the display-only session. Long-term power stability remains unverified.
- Windows-only knowledge routing fix pending SSH deployment. Transfer backend/src/speaker.py, backend/src/research.py, backend/src/voice.py and backend/test_research.py together. Preserve board settings and memory. Windows passed 62 tests and a live public officeholder question returned a direct answer with the panel still on Home. After deployment run isolated tests and restart actionos-connect, then verify both bridges and spoken answers. No new packages.
- Knowledge fix deployed via pinned SSH. Four file hashes match Windows. Rollback archive ~/actionos/.tmp/knowledge.h7eKqxSP/before.tar. All 62 tests passed in isolated board staging. Connect and both bridges restarted, ReSpeaker READY. On-board text smoke test routed the prime minister question to knowledge, generated a direct answer and synthesized audio with the live panel on Home. The user confirmed the physical spoken retest passed.
