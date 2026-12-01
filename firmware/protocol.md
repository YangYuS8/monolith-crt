# Monolith CRT USB CDC · v1

A USB-C data cable connects the ESP32-S3 native CDC port to one host. Select **115200, 8N1** on the host. Send one compact UTF-8 JSON object per line, terminated by LF. Each line including its terminator fits in **256 bytes**. Receivers also accept CRLF within the same limit. The host targets 8 samples/s (supported range 5–10 Hz).

## Host → device

```json
{"v":1,"type":"telemetry","seq":42,"cpu":24.5,"gpu":18.0,"ram":52.1,"net_rx":1240,"net_tx":310,"ai_state":"busy","ai_label":"CODEX x4","mute_req":null}
```

| Required field | Meaning |
| --- | --- |
| `v`, `type` | Integer version 1 and string `telemetry`. |
| `seq` | Sample counter, 0–2147483647, wrapping to zero. The receiver accepts a restarted host immediately. |
| `cpu`, `gpu`, `ram` | Percent utilization, clamped to 0–100 and rounded to one decimal. A null GPU leaves a gap in its trace. |
| `net_rx`, `net_tx` | Aggregate receive/send rates in KiB/s (1024 bytes/s per unit), truncated to integers and clamped to 0–9999999. |
| `ai_state`, `ai_label` | State is `idle`, `busy` or `rendering`. Readers accept `active` as an alias for `busy`. Labels keep the first ten characters, replacing characters outside printable ASCII with `?`. |
| `mute_req` | Boolean sets the software lock. Null preserves it within the current connection. Grounding GPIO7 always engages the physical lock. |

Receivers require finite numeric values and all listed fields. They ignore extra fields. Partial lines carry over to the next read. Malformed JSON, missing fields, unknown versions/types and invalid event values are discarded. An overlong line is discarded through its next LF. The device refreshes its watchdog only after a valid telemetry frame.

## Device → host

```json
{"v":1,"type":"event","name":"toggle_mute","value":1}
```

| Name | Integer value | Action |
| --- | --- | --- |
| `toggle_mute` | 0 or 1 | Absolute maintained switch position (1 = locked). Sent on changes, first host frame and every 1.5 s while streaming, so a restarted companion can recover the lock state. |
| `key1_short` / `key1_long` | 1 | Freeze/resume scope history / reset gain to 50 and clear observed CPU extrema. |
| `key2_short` / `key2_long` | 1 | Cycle timebase / cycle screen brightness. |
| `wheel_delta` | -1 or 1 | One quadrature detent, two gain units. |
| `wheel_press` | 1 | Advance one page (scope, system, AI). |

The device debounces switches for 22 ms and classifies key durations at release, with 650 ms or more counting as long. While locked, it suppresses control actions and continues to accept telemetry. Key and wheel events apply once, in order, and are not replayed after a disconnect. The host keeps only its latest outgoing sample during reconnect.

## Loss and recovery

After **more than 3000 ms** of silence the board clears the software lock, retains the GPIO7 switch position and user settings, and feeds its rolling history with local demo samples. An explicit hold still freezes the traces. The next valid telemetry frame resumes live data at once. The host shows `WAIT` while connecting, and `USB` after a valid input/heartbeat. It retries with a delay starting at 250 ms and capped at 8 s. Standalone desktop sampling shows `HOST` or `DEMO`.
